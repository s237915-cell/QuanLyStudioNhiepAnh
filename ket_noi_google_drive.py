"""Run only when the studio operator explicitly wants Google OAuth."""
import argparse
from pathlib import Path
from xu_ly.drive_oauth import SCOPE, TOKEN_PATH, save_token


def main():
    parser = argparse.ArgumentParser(description="Kết nối tài khoản Google riêng của studio (quyền đọc Drive).")
    parser.add_argument("client_json", nargs="?", type=Path)
    parser.add_argument("--logout", action="store_true", help="Xóa token cục bộ; không thu hồi quyền trên Google.")
    args = parser.parse_args()
    if args.logout:
        TOKEN_PATH.unlink(missing_ok=True)
        print("Đã ngắt kết nối trên máy này. Muốn thu hồi quyền, vào tài khoản Google > Kết nối bên thứ ba.")
        return
    if not args.client_json or not args.client_json.is_file():
        parser.error("Chỉ định đường dẫn tệp OAuth Client JSON loại Desktop app.")
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        flow = InstalledAppFlow.from_client_secrets_file(str(args.client_json), [SCOPE])
        creds = flow.run_local_server(host="localhost", port=0, open_browser=True,
                                      authorization_prompt_message="Đăng nhập và xác nhận trên trình duyệt.",
                                      success_message="Đã kết nối. Bạn có thể quay lại PyCharm.",
                                      access_type="offline", prompt="consent")
        if not creds.refresh_token or not creds.has_scopes([SCOPE]) or (creds.granted_scopes is not None and SCOPE not in creds.granted_scopes):
            raise ValueError("Thiếu quyền đọc hoặc token làm mới.")
        save_token(creds)
        print("Kết nối thành công. Run lại app và dùng Nhập Drive.")
    except Exception as exc:
        print("Không kết nối được Google (" + type(exc).__name__ + "). Kiểm tra Desktop client, test user và quyền đọc.")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
