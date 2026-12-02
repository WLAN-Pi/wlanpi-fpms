import errno
import os

import gpiod

from fpms.modules.platform import PLATFORM_PRO

CONSUMER = "wlanpi-fpms"
ANOTHER_INSTANCE = (
    "another fpms instance is using the display/buttons. "
    "Stop it first (e.g. 'sudo systemctl stop wlanpi-fpms')."
)
# Pro fan overlay holds GPIO 26 on M4s until wlanpi-config-at-startup reboots them.
PRO_ONLY_DRIVERS = ("gpio-fan",)
PLATFORM_DEVICES = "/sys/bus/platform/devices"


class ButtonPinsBusy(Exception):
    pass


def _pro_only_driver(holder, devices_dir):
    if not holder or "/" in holder or holder in (".", ".."):
        return None
    driver = os.path.realpath(os.path.join(devices_dir, holder, "driver"))
    if os.path.basename(driver) in PRO_ONLY_DRIVERS:
        return driver
    return None


def request_button_lines(
    chip_path, pins, settings, platform, log, devices_dir=PLATFORM_DEVICES
):
    """
    Request every button in PINS ({name: offset}). A pin held by a Pro-only
    driver on another platform is freed by unbinding that driver; any other
    holder raises ButtonPinsBusy.
    """
    config = dict.fromkeys(pins.values(), settings)
    try:
        return gpiod.request_lines(chip_path, config=config, consumer=CONSUMER)
    except OSError as exc:
        if exc.errno != errno.EBUSY:
            raise

    with gpiod.Chip(chip_path) as chip:
        infos = {name: chip.get_line_info(pin) for name, pin in pins.items()}

    busy = []
    unbound = set()
    for name, info in infos.items():
        if not info.used or info.consumer in unbound:
            continue
        if info.consumer == CONSUMER:
            raise ButtonPinsBusy(ANOTHER_INSTANCE)
        driver = None
        if platform != PLATFORM_PRO:
            driver = _pro_only_driver(info.consumer, devices_dir)
        pin = f"GPIO{pins[name]} ({name} button)"
        if driver is None:
            busy.append(f"{pin} is in use by {info.consumer}")
            continue
        log(f"{pin} is held by {info.consumer}, which is Pro-only; unbinding it")
        with open(os.path.join(driver, "unbind"), "w") as f:
            f.write(info.consumer)
        unbound.add(info.consumer)

    if busy:
        raise ButtonPinsBusy("; ".join(busy))
    return gpiod.request_lines(chip_path, config=config, consumer=CONSUMER)
