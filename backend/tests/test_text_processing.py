import pytest

from app.services.chunking_service import chunk_text
from app.services.extraction_service import extract_text
from app.utils.errors import AppError
from app.utils.text_cleaner import clean_text


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("a\x00b", "ab"),
        ("a\r\nb\rc", "a\nb\nc"),
        ("a\n\n\n\n\nb", "a\n\nb"),
        ("a  \t  b", "a b"),
        ("   padded   ", "padded"),
        ("", ""),
    ],
)
def test_clean_text(raw, expected):
    assert clean_text(raw) == expected


def test_short_text_is_a_single_chunk():
    assert chunk_text("hello world") == ["hello world"]


def test_empty_text_has_no_chunks():
    assert chunk_text("") == []


def test_long_text_is_split_within_the_size_limit():
    chunks = chunk_text("word " * 1000)
    assert len(chunks) > 1
    assert all(len(chunk) <= 1000 for chunk in chunks)


def test_extracts_plain_text_regardless_of_extension_case():
    assert extract_text("notes.TXT", b"first line\r\nsecond") == "first line\nsecond"


def test_extracts_csv_values():
    text = extract_text("data.csv", b"name,qty\napple,3\n")
    assert "apple" in text and "3" in text


def test_rejects_unsupported_file_type():
    with pytest.raises(AppError, match="Unsupported file format"):
        extract_text("virus.exe", b"x")


def test_rejects_file_without_text():
    with pytest.raises(AppError, match="no extractable text"):
        extract_text("blank.txt", b"   \n\n ")
