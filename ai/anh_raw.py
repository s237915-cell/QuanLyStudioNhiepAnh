"""RAW previews are derived data; never modify original files."""
from pathlib import Path
import hashlib
import os
from tempfile import NamedTemporaryFile

RAW_EXTENSIONS = frozenset(".cr2 .cr3 .crw .arw .srf .sr2 .nef .nrw .raf .dng .orf .rw2 .pef .srw".split())
CACHE = Path.home() / ".triquang" / "raw_previews_v14"


def preview_path(path):
    p = Path(path)
    if p.suffix.lower() not in RAW_EXTENSIONS:
        return str(p)
    stat = p.stat()
    key = hashlib.sha256(repr((str(p.resolve()), stat.st_size, stat.st_mtime_ns)).encode()).hexdigest()
    target = CACHE / (key + ".jpg")
    if target.is_file():
        return str(target)
    try:
        import rawpy
        from PIL import Image
    except ImportError as exc:
        raise ValueError("Chưa cài rawpy/Pillow để đọc RAW. Xem hướng dẫn V14.") from exc
    try:
        with rawpy.imread(str(p)) as raw:
            rgb = raw.postprocess(half_size=True, use_camera_wb=True, no_auto_bright=True, output_bps=8)
        image = Image.fromarray(rgb)
        image.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
        CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
        with NamedTemporaryFile(dir=CACHE, suffix=".jpg", delete=False) as handle:
            temp = Path(handle.name)
        try:
            image.save(temp, format="JPEG", quality=95, subsampling=0)
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
    except Exception as exc:
        raise ValueError(f"Không đọc được RAW {p.name}: {exc}") from exc
    return str(target)


def open_rgb(path, bound=(1200, 1200)):
    from PIL import Image, ImageOps
    with Image.open(preview_path(path)) as source:
        picture = ImageOps.exif_transpose(source)
        picture.thumbnail(bound, Image.Resampling.LANCZOS)
        return picture.convert("RGB")
