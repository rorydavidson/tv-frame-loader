"""Image preparation pipeline for Samsung Frame TV uploads."""

import io
import logging
from PIL import Image

logger = logging.getLogger(__name__)

TV_WIDTH = 3840
TV_HEIGHT = 2160
JPEG_QUALITY = 92


def prepare_image(file_bytes: bytes) -> bytes:
    """
    Resize and convert an image for the Samsung Frame TV.

    - Converts any format to RGB JPEG
    - Letterboxes/pillarboxes to fit 3840x2160 (black padding)
    - Returns JPEG bytes at quality=92
    """
    img = Image.open(io.BytesIO(file_bytes))

    # Normalize to RGB (handles RGBA, palette, grayscale, etc.)
    if img.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", img.size, (0, 0, 0))
        if img.mode == "P":
            img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
        img = background
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # Scale to fit within TV canvas, preserving aspect ratio
    img.thumbnail((TV_WIDTH, TV_HEIGHT), Image.LANCZOS)

    # Pad to exact TV resolution with black bars
    canvas = Image.new("RGB", (TV_WIDTH, TV_HEIGHT), (0, 0, 0))
    offset_x = (TV_WIDTH - img.width) // 2
    offset_y = (TV_HEIGHT - img.height) // 2
    canvas.paste(img, (offset_x, offset_y))

    logger.debug(
        "Prepared image: original %dx%d → canvas %dx%d (offset %d,%d)",
        img.width, img.height, TV_WIDTH, TV_HEIGHT, offset_x, offset_y,
    )

    out = io.BytesIO()
    canvas.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return out.getvalue()
