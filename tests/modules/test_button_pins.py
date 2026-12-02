import errno
import importlib
import os
import sys
import types

import pytest

PINS = {"up": 6, "right": 26}


class FakeGpiod:
    def __init__(self, held, unbind_files=()):
        self.held = dict(held)
        self.unbind_files = unbind_files
        self.requests = []

    def _release_unbound(self):
        for path in self.unbind_files:
            if os.path.getsize(path):
                with open(path) as f:
                    holder = f.read()
                self.held = {p: c for p, c in self.held.items() if c != holder}

    def request_lines(self, path, config, consumer):
        self._release_unbound()
        if any(pin in self.held for pin in config):
            raise OSError(errno.EBUSY, "Device or resource busy")
        self.requests.append((sorted(config), consumer))
        return "request"

    def Chip(self, path):
        fake = self

        class Chip:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def get_line_info(self, pin):
                consumer = fake.held.get(pin, "")
                return types.SimpleNamespace(used=bool(consumer), consumer=consumer)

        return Chip()


@pytest.fixture
def button_pins(monkeypatch):
    monkeypatch.setitem(sys.modules, "gpiod", types.ModuleType("gpiod"))
    monkeypatch.delitem(sys.modules, "fpms.modules.button_pins", raising=False)
    return importlib.import_module("fpms.modules.button_pins")


@pytest.fixture
def devices(tmp_path):
    for device, driver in (("gpio-fan@0", "gpio-fan"), ("spi0", "spi-bcm2835")):
        (tmp_path / "drivers" / driver).mkdir(parents=True)
        (tmp_path / "drivers" / driver / "unbind").touch()
        (tmp_path / "devices" / device).mkdir(parents=True)
        os.symlink(
            tmp_path / "drivers" / driver, tmp_path / "devices" / device / "driver"
        )
    return tmp_path


def run(button_pins, monkeypatch, devices, held, platform):
    fake = FakeGpiod(held, [devices / "drivers" / "gpio-fan" / "unbind"])
    monkeypatch.setattr(button_pins, "gpiod", fake)
    logged = []
    result = button_pins.request_button_lines(
        "/dev/gpiochip0",
        PINS,
        "settings",
        platform,
        logged.append,
        str(devices / "devices"),
    )
    return result, fake, logged


def unbound(devices, driver):
    return (devices / "drivers" / driver / "unbind").read_text()


def test_free_pins_are_requested_as_fpms(button_pins, monkeypatch, devices):
    result, fake, logged = run(button_pins, monkeypatch, devices, {}, "WLAN Pi M4")
    assert result == "request"
    assert fake.requests == [([6, 26], "wlanpi-fpms")]
    assert logged == []


def test_pro_fan_on_m4_is_unbound_and_all_buttons_requested(
    button_pins, monkeypatch, devices
):
    result, fake, logged = run(
        button_pins, monkeypatch, devices, {26: "gpio-fan@0"}, "WLAN Pi M4"
    )
    assert result == "request"
    assert unbound(devices, "gpio-fan") == "gpio-fan@0"
    assert fake.requests == [([6, 26], "wlanpi-fpms")]
    assert "GPIO26 (right button) is held by gpio-fan@0" in logged[0]


def test_fan_is_never_unbound_on_a_pro(button_pins, monkeypatch, devices):
    with pytest.raises(
        button_pins.ButtonPinsBusy,
        match=r"GPIO26 \(right button\) is in use by gpio-fan@0",
    ):
        run(button_pins, monkeypatch, devices, {26: "gpio-fan@0"}, "WLAN Pi Pro")
    assert unbound(devices, "gpio-fan") == ""


def test_other_driver_is_reported_not_unbound(button_pins, monkeypatch, devices):
    with pytest.raises(
        button_pins.ButtonPinsBusy, match=r"GPIO6 \(up button\) is in use by spi0"
    ):
        run(button_pins, monkeypatch, devices, {6: "spi0"}, "WLAN Pi M4")
    assert unbound(devices, "spi-bcm2835") == ""


def test_path_in_holder_is_not_followed(button_pins, monkeypatch, devices):
    with pytest.raises(
        button_pins.ButtonPinsBusy, match=r"in use by \.\./devices/gpio-fan@0"
    ):
        run(
            button_pins,
            monkeypatch,
            devices,
            {26: "../devices/gpio-fan@0"},
            "WLAN Pi M4",
        )
    assert unbound(devices, "gpio-fan") == ""


def test_another_fpms_instance(button_pins, monkeypatch, devices):
    with pytest.raises(button_pins.ButtonPinsBusy, match="another fpms instance"):
        run(
            button_pins,
            monkeypatch,
            devices,
            {6: "wlanpi-fpms", 26: "wlanpi-fpms"},
            "WLAN Pi M4",
        )


def test_errors_other_than_busy_are_raised(button_pins, monkeypatch, devices):
    fake = FakeGpiod({})

    def request_lines(path, config, consumer):
        raise OSError(errno.ENOENT, "No such file")

    fake.request_lines = request_lines
    monkeypatch.setattr(button_pins, "gpiod", fake)
    with pytest.raises(FileNotFoundError):
        button_pins.request_button_lines(
            "/dev/gpiochip0", PINS, "settings", "WLAN Pi M4", print
        )
