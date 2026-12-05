import io

import pytest
from PIL import Image

from app.utils.errors import AppError
from app.utils.images import MAX_SIDE, prepare_image


def open_result(data):
    return Image.open(io.BytesIO(data))


def test_large_image_is_downscaled_keeping_aspect_ratio(make_image):
    result = open_result(prepare_image(make_image(size=(4000, 2000))))
    assert result.size == (MAX_SIDE, MAX_SIDE // 2)
    assert result.format == "JPEG"


def test_small_image_is_not_enlarged(make_image):
    assert open_result(prepare_image(make_image(size=(40, 20)))).size == (40, 20)


def test_transparency_becomes_white(make_image):
    result = open_result(prepare_image(make_image(color=(0, 0, 0, 0))))
    assert all(channel > 250 for channel in result.getpixel((10, 10)))


def test_rejects_a_file_that_is_not_an_image():
    with pytest.raises(AppError, match="not a readable image"):
        prepare_image(b"definitely not an image")
