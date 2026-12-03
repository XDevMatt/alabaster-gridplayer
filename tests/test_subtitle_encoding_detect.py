"""BOM and UTF-8 checks for a dropped or opened subtitle file."""

from pathlib import Path

from gridplayer.utils.subtitle_encoding_detect import detect_subtitle_encoding


def _write(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


def test_utf8_without_bom_is_utf8(tmp_path):
    path = _write(tmp_path / "a.srt", "1\n00:00:00,000 --> 00:00:01,000\nHello café\n".encode("utf-8"))

    assert detect_subtitle_encoding(path, "Windows-1252") == "UTF-8"


def test_utf8_bom_is_utf8(tmp_path):
    path = _write(tmp_path / "a.srt", b"\xef\xbb\xbf" + "Hello\n".encode("utf-8"))

    assert detect_subtitle_encoding(path, "Windows-1252") == "UTF-8"


def test_utf16_le_bom_is_utf16_le(tmp_path):
    path = _write(tmp_path / "a.srt", "Hello\n".encode("utf-16"))  # adds LE BOM

    assert detect_subtitle_encoding(path, "UTF-8") == "UTF-16LE"


def test_invalid_utf8_uses_the_fallback(tmp_path):
    # 0xff is never valid UTF-8
    path = _write(tmp_path / "a.srt", b"Hello \xff world")

    assert detect_subtitle_encoding(path, "Windows-1252") == "Windows-1252"


def test_missing_file_uses_the_fallback(tmp_path):
    assert detect_subtitle_encoding(tmp_path / "gone.srt", "UTF-8") == "UTF-8"


def test_utf8_is_not_overridden_by_the_fallback(tmp_path):
    path = _write(tmp_path / "a.srt", "字幕\n".encode("utf-8"))

    assert detect_subtitle_encoding(path, "Shift_JIS") == "UTF-8"
