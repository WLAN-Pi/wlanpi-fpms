import os

import pytest
from PIL import Image

from fpms import boot_splash, failure_screen

FAILED_PNG = os.path.join(
    failure_screen.SCRIPT_PATH, failure_screen.IMAGE_DIR, "fpms-failed.png"
)


def lit_rows(image, top, bottom):
    return [
        y
        for y in range(top, bottom)
        if any(sum(image.getpixel((x, y))) > 60 for x in range(image.width))
    ]


@pytest.fixture
def paths(tmp_path, monkeypatch):
    monkeypatch.setattr(boot_splash, "FAILED_FILE", str(tmp_path / "failed-splash"))
    monkeypatch.setattr(failure_screen, "FRAME_FILE", str(tmp_path / "frame"))
    monkeypatch.setattr(failure_screen, "FPMS_CONF_FILE", str(tmp_path / "conf"))
    boot_splash.save("st7735", "/dev/gpiochip4", b"\0" * 4, boot_splash.FAILED_FILE)
    return tmp_path


def test_render_keeps_the_connect_line():
    image = failure_screen.render("First-boot check failed", "ufw")
    base = Image.open(FAILED_PNG).convert("RGB")
    top, bottom = failure_screen.CONNECT_ROWS
    box = (0, top, failure_screen.SIZE, bottom)

    assert image.size == (128, 128)
    assert image.crop(box).tobytes() == base.crop(box).tobytes()


def test_render_draws_title_and_reason():
    title_only = failure_screen.render("First-boot check failed")
    both = failure_screen.render("First-boot check failed", "ssh-host-keys")
    reason_band = (failure_screen.REASON_TOP, failure_screen.CONNECT_ROWS[0])

    assert lit_rows(title_only, failure_screen.TITLE_TOP, failure_screen.REASON_TOP)
    assert not lit_rows(title_only, *reason_band)
    assert lit_rows(both, *reason_band)


def test_fit_shrinks_then_cuts_long_text():
    font, text = failure_screen._fit("First-boot check failed", True, (11, 10, 9, 8))
    assert text == "First-boot check failed"
    assert font.getlength(text) <= failure_screen.TEXT_WIDTH

    font, text = failure_screen._fit("x" * 60, False, (10, 9, 8))
    assert text.endswith("...")
    assert font.getlength(text) <= failure_screen.TEXT_WIDTH


def test_save_uses_the_panel_fpms_saved(paths):
    image = failure_screen.render("First-boot check failed", "ufw")

    failure_screen.save(image)

    assert boot_splash.load(failure_screen.FRAME_FILE) == (
        "st7735",
        "/dev/gpiochip4",
        boot_splash.rgb565(image),
    )


def test_save_flips_like_the_menu(paths):
    (paths / "conf").write_text("[display]\norientation = flipped\n")
    image = failure_screen.render("First-boot check failed", "ufw")

    failure_screen.save(image)

    flipped = image.transpose(Image.Transpose.ROTATE_180)
    assert boot_splash.load(failure_screen.FRAME_FILE)[2] == boot_splash.rgb565(flipped)


def test_main_draws_the_frame(paths, monkeypatch):
    calls = []
    monkeypatch.setattr(failure_screen.os, "execv", lambda *a: calls.append(a))
    png = paths / "screen.png"

    failure_screen.main(["First-boot check failed", "ufw", "--save-png", str(png)])

    frame = failure_screen.FRAME_FILE
    assert calls == [(failure_screen.SPLASH_BIN, [failure_screen.SPLASH_BIN, frame])]
    assert Image.open(png).size == (128, 128)


def test_main_fails_without_a_saved_panel(paths, monkeypatch):
    os.remove(boot_splash.FAILED_FILE)
    monkeypatch.setattr(failure_screen.os, "execv", pytest.fail)

    assert failure_screen.main(["First-boot check failed"]) == 1
