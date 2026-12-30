"""Chạy một lần tại thư mục project để tải mô hình chính thức; không tải ảnh khách hàng."""
from pathlib import Path
import hashlib
import ssl
import os
from urllib.request import urlopen
from tempfile import NamedTemporaryFile

URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
TARGET = Path(__file__).resolve().parent / "tai_nguyen" / "models" / "face_landmarker.task"

def main():
    if TARGET.is_file() and hashlib.sha256(TARGET.read_bytes()).hexdigest() == SHA256:
        print("Mô hình đã sẵn sàng:", TARGET)
        return
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        ctx = ssl.create_default_context()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(URL, timeout=60, context=ctx) as response:
        data = response.read(20*1024*1024+1)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Tệp mô hình không khớp checksum. Không cài tệp này.")
    with NamedTemporaryFile(dir=TARGET.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        os.replace(tmp,TARGET)
    finally:
        tmp.unlink(missing_ok=True)
    print("Đã cài mô hình:", TARGET)

if __name__ == "__main__":
    main()
