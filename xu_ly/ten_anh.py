"""Keep original filenames safely when storing or exporting photos."""
import re
import unicodedata
from pathlib import Path

ALIASES = (frozenset((".jpg", ".jpeg")), frozenset((".tif", ".tiff")))
WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def filename_key(name):
    # Default macOS volumes are case-insensitive and may normalize Unicode.
    return unicodedata.normalize("NFC", name).casefold()


def safe_photo_name(name, extension, number=1):
    extension = "." + extension.lstrip(".")
    raw = str(name or "").strip()
    clean = re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', "_", raw).strip(" .")
    suffix = Path(clean).suffix
    same_format = suffix.lower() == extension.lower() or any(
        {suffix.lower(), extension.lower()} <= group for group in ALIASES)
    if same_format:
        stem, suffix = clean[:-len(suffix)], suffix
    else:
        # Do not give actual JPEG/RAW bytes a misleading extension.
        stem = clean[:-len(suffix)] if suffix else clean
        suffix = extension
    stem = stem.strip(" .") or "Anh"
    if stem.split(".")[0].upper() in WINDOWS_RESERVED:
        stem = "_" + stem
    extra = "" if number == 1 else f"_{number}"
    allowed = 230 - len((extra + suffix).encode("utf-8"))
    while len(stem.encode("utf-8", errors="replace")) > allowed:
        stem = stem[:-1]
    return (stem or "Anh") + extra + suffix


def available_name(directory, original, extension, reserved=()):
    used = {filename_key(p.name) for p in directory.iterdir()}
    used.update(filename_key(name) for name in reserved)
    number = 1
    while True:
        name = safe_photo_name(original, extension, number)
        if filename_key(name) not in used:
            return name
        number += 1
