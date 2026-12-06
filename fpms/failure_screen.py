"""Show a failure screen with a caller's title and reason, for when fpms is not
running (for example after wlanpi-common's first-boot check fails).

Usage: fpms-failure-screen TITLE [REASON]

The caller stops wlanpi-fpms.service first, since fpms holds the display. The
screen keeps the WLAN Pi logo and the "Connect via SSH or web" line of the
menu failure screen, and is drawn by fpms-splash using the panel fpms last
saved in the menu failure frame.
"""

import argparse
import configparser
import os
import sys

from PIL import Image, ImageDraw, ImageFont

from fpms import boot_splash
from fpms.modules.constants import (
    DISPLAY_ORIENTATION_FLIPPED,
    DISPLAY_ORIENTATION_NORMAL,
    FPMS_CONF_FILE,
    IMAGE_DIR,
    SCRIPT_PATH,
)

FRAME_FILE = "/run/wlanpi-fpms/failure-screen"
SPLASH_BIN = "/usr/lib/wlanpi-fpms/fpms-splash"
FONT_DIR = os.path.join(SCRIPT_PATH, "fonts")
SIZE = 128
TEXT_WIDTH = SIZE - 4

# Rows of fpms-failed.png: the logo, and the "Connect via SSH or web" line.
LOGO_ROWS = (28, 78)
CONNECT_ROWS = (98, 113)
LOGO_TOP = 2
TITLE_TOP = 60
REASON_TOP = 78


def _font(bold, size):
    name = "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"
    return ImageFont.truetype(os.path.join(FONT_DIR, name), size)


def _fit(text, bold, sizes):
    """The largest font in sizes that fits text on one line, and the text,
    cut short with "..." when even the smallest does not fit."""
    for size in sizes:
        font = _font(bold, size)
        if font.getlength(text) <= TEXT_WIDTH:
            return font, text
    while text and font.getlength(text + "...") > TEXT_WIDTH:
        text = text[:-1]
    return font, text + "..."


def _centered(draw, top, text, bold, sizes, fill):
    font, text = _fit(text, bold, sizes)
    x = (SIZE - font.getlength(text)) // 2
    draw.text((x, top), text, font=font, fill=fill)


def render(title, reason=""):
    """A 128x128 failure screen naming title and, if given, reason."""
    path = os.path.join(SCRIPT_PATH, IMAGE_DIR, "fpms-failed.png")
    base = Image.open(path).convert("RGB")
    image = Image.new("RGB", (SIZE, SIZE), "black")
    image.paste(base.crop((0, LOGO_ROWS[0], SIZE, LOGO_ROWS[1])), (0, LOGO_TOP))
    image.paste(
        base.crop((0, CONNECT_ROWS[0], SIZE, CONNECT_ROWS[1])), (0, CONNECT_ROWS[0])
    )
    draw = ImageDraw.Draw(image)
    _centered(draw, TITLE_TOP, title, True, (11, 10, 9, 8), "white")
    if reason:
        _centered(draw, REASON_TOP, reason, False, (10, 9, 8), (235, 235, 235))
    return image


def orientation():
    config = configparser.ConfigParser()
    config.read(FPMS_CONF_FILE)
    return config.get("display", "orientation", fallback=DISPLAY_ORIENTATION_NORMAL)


def save(image):
    """Save image as a frame for the panel and orientation fpms last used."""
    panel, gpiochip, _ = boot_splash.load(boot_splash.FAILED_FILE)
    if orientation() == DISPLAY_ORIENTATION_FLIPPED:
        image = image.transpose(Image.Transpose.ROTATE_180)
    boot_splash.save(panel, gpiochip, boot_splash.rgb565(image), FRAME_FILE)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="fpms-failure-screen",
        description="Show a failure screen while wlanpi-fpms is stopped.",
    )
    parser.add_argument("title", help='first line, e.g. "First-boot check failed"')
    parser.add_argument("reason", nargs="?", default="", help="second line")
    parser.add_argument(
        "--save-png", metavar="PATH", help="also save the screen as a PNG"
    )
    args = parser.parse_args(argv)

    image = render(args.title, args.reason)
    if args.save_png:
        image.save(args.save_png)
    try:
        save(image)
    except (OSError, ValueError) as exc:
        print(f"fpms-failure-screen: no display frame saved: {exc}", file=sys.stderr)
        return 1
    os.execv(SPLASH_BIN, [SPLASH_BIN, FRAME_FILE])


if __name__ == "__main__":
    sys.exit(main())
