"""Optional desktop OAuth; never store Google tokens inside the studio project."""
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
import os

SCOPE = "https://www.googleapis.com/auth/drive.readonly"
TOKEN_PATH = Path.home() / ".triquang" / "google_drive_token.json"


def save_token(credentials):
    TOKEN_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=TOKEN_PATH.parent, delete=False) as f:
            temporary = Path(f.name)
            os.chmod(temporary, 0o600)
            f.write(credentials.to_json())
        os.replace(temporary, TOKEN_PATH)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class OAuthDriveAuth:
    def __init__(self, credentials):
        self.credentials = credentials
        self.lock = Lock()

    def access_token(self):
        with self.lock:
            if not self.credentials.valid:
                try:
                    from google.auth.transport.requests import Request
                    self.credentials.refresh(Request())
                    save_token(self.credentials)
                except Exception:
                    raise ValueError("Không làm mới được đăng nhập Google. Chạy lại ket_noi_google_drive.py để kết nối.") from None
            if not self.credentials.token:
                raise ValueError("Chưa có mã truy cập Google hợp lệ.")
            return self.credentials.token


def load_if_available():
    if not TOKEN_PATH.is_file():
        return None
    try:
        from google.oauth2.credentials import Credentials
    except ImportError:
        raise ValueError("Thiếu thư viện Google OAuth. Xem hướng dẫn V14.6 để cài đặt.") from None
    try:
        credentials = Credentials.from_authorized_user_file(str(TOKEN_PATH), [SCOPE])
    except Exception:
        raise ValueError("Thông tin đăng nhập Google không đọc được. Hãy kết nối lại.") from None
    if not credentials.has_scopes([SCOPE]):
        raise ValueError("Đăng nhập Google thiếu quyền đọc Drive. Hãy kết nối lại.")
    return OAuthDriveAuth(credentials)
