"""Guess a subtitle file's character set from a BOM or from valid UTF-8.

Automatic detection of other encodings is left for later. This only answers
whether the file is already Unicode, so a dropped UTF-8 file can be shown
without anyone picking an encoding by hand. Anything else falls back to the
encoding the user chose.
"""

from __future__ import annotations

from pathlib import Path

# enough for a BOM and a short sample of the file; a whole film's worth of
# subtitles is no use here and would only slow a drop
_SAMPLE_BYTES = 4096

_BOM_ENCODINGS = (
    (b"\xef\xbb\xbf", "UTF-8"),
    (b"\xff\xfe", "UTF-16LE"),
    (b"\xfe\xff", "UTF-16BE"),
    (b"\xff\xfe\x00\x00", "UTF-32LE"),
    (b"\x00\x00\xfe\xff", "UTF-32BE"),
)


def detect_subtitle_encoding(path: Path, fallback: str) -> str:
    """UTF-8 or a Unicode BOM's set, otherwise the caller's fallback.

    A file that is valid UTF-8, with or without a BOM, is read as UTF-8 even
    when the fallback is something else. A UTF-16 or UTF-32 BOM is honoured.
    The file is not rewritten, and a file that cannot be read is left to the
    fallback.
    """

    try:
        sample = path.read_bytes()[:_SAMPLE_BYTES]
    except OSError:
        return fallback

    if not sample:
        return fallback

    # longer BOMs first, so UTF-32 LE is not read as UTF-16 LE
    for bom, encoding in sorted(_BOM_ENCODINGS, key=lambda item: -len(item[0])):
        if sample.startswith(bom):
            return encoding

    if _is_valid_utf8(sample):
        return "UTF-8"

    return fallback


def _is_valid_utf8(sample: bytes) -> bool:
    """Whether this sample is UTF-8, allowing a truncation at the end.

    A cut mid-character at the end of the sample is fine; a cut in the
    middle of the sample is not UTF-8.
    """

    if not sample:
        return True

    # drop a trailing incomplete sequence, which a 4 KiB cut will often be
    trimmed = _without_trailing_incomplete_utf8(sample)

    if not trimmed:
        # the whole sample was one unfinished character; not enough to say
        return False

    try:
        trimmed.decode("utf-8")
    except UnicodeDecodeError:
        return False

    return True


def _without_trailing_incomplete_utf8(sample: bytes) -> bytes:
    i = len(sample)
    # a UTF-8 sequence is at most 4 bytes; walk back while the tail looks
    # like a lead cut short
    while i > 0 and (sample[i - 1] & 0xC0) == 0x80:
        i -= 1
    if i == 0:
        return sample
    lead = sample[i - 1]
    if lead < 0x80:
        return sample
    needed = (
        2
        if 0xC0 <= lead <= 0xDF
        else 3
        if 0xE0 <= lead <= 0xEF
        else 4
        if 0xF0 <= lead <= 0xF7
        else 0
    )
    if needed and (len(sample) - (i - 1)) < needed:
        return sample[: i - 1]
    return sample
