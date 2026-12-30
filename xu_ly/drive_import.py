from concurrent.futures import ThreadPoolExecutor, FIRST_COMPLETED, wait
from http.client import IncompleteRead
import time
from threading import Lock
import json
import os
import re
import socket
import ssl
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, HTTPSHandler, build_opener

from dotenv import dotenv_values
from ai.anh_raw import RAW_EXTENSIONS

from xu_ly.ho_so_studio import google_drive_url
from xu_ly.ten_anh import available_name, filename_key
from xu_ly.drive_oauth import OAuthDriveAuth, load_if_available

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.googleapis.com/drive/v3/files"
FORMATS = {
    "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp",
    "image/bmp": "bmp", "image/tiff": "tif", "image/gif": "gif",
}
FIELDS = "id,name,mimeType,resourceKey,capabilities(canDownload)"
LIMIT = 60 * 1024 * 1024
DOWNLOAD_WORKERS = 4


class RetryableDriveError(ValueError):
    pass


API_HOSTS = {"www.googleapis.com", "content.googleapis.com", "drive.googleapis.com"}


class SafeGoogleRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        host = parts.hostname or ""
        if (parts.scheme != "https" or parts.username or parts.password or
            parts.port not in (None, 443) or not (host in API_HOSTS or
            host in {"drive.google.com", "drive.usercontent.google.com", "googleusercontent.com"} or
            host.endswith(".googleusercontent.com"))):
            raise ValueError("Google Drive trả chuyển hướng không an toàn.") from None
        if host not in API_HOSTS and "key" in parse_qs(parts.query):
            raise ValueError("Google Drive trả chuyển hướng chứa khóa API ngoài API.") from None
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and host not in API_HOSTS:
            for name in list(new.headers):
                if name.lower() in {"authorization", "x-goog-api-key", "x-goog-drive-resource-keys"}:
                    new.remove_header(name)
        return new


def urlopen(target, timeout, context=None):
    return build_opener(HTTPSHandler(context=context), SafeGoogleRedirect()).open(target, timeout=timeout)


class DriveHttpFailure(ValueError):
    def __init__(self, message, code, opaque_api=False):
        super().__init__(message)
        self.code = code
        self.opaque_api = opaque_api


def drive_id(value):
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]+", value):
        return value
    raise ValueError("Mã tệp hoặc thư mục Google Drive không hợp lệ.")


def drive_http_details(exc, key, downloading):
    """Read safe structured diagnostics, never expose URLs, IDs, keys, or raw response bodies."""
    stage = "tải nội dung ảnh" if downloading else "đọc danh sách/thông tin"
    codes = set()
    status = ""
    try:
        raw = exc.read(65536)
        payload = json.loads(raw).get("error", {})
        if isinstance(payload, dict):
            def safe_label(value):
                return (value if isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}", value)
                        and (not key or key not in value) else "")
            status = safe_label(payload.get("status"))
            for field in ("errors", "details"):
                entries = payload.get(field)
                if isinstance(entries, list):
                    for item in entries:
                        if isinstance(item, dict):
                            reason = safe_label(item.get("reason"))
                            if reason:
                                codes.add(reason)
    except (ValueError, OSError, AttributeError, TypeError):
        pass
    finally:
        exc.close()
    host = urlsplit(exc.geturl() or "").hostname or ""
    # Only identify the kind of Google endpoint; don't print a full redirect URL.
    endpoint = ("Google API" if host in ("www.googleapis.com", "content.googleapis.com", "drive.googleapis.com")
                else "Google tải tệp" if host == "googleusercontent.com" or host.endswith(".googleusercontent.com")
                else "Google Drive" if host in ("drive.google.com", "drive.usercontent.google.com")
                else "điểm cuối khác/không rõ")
    labels = [f"HTTP {exc.code}", stage, endpoint,
              "reason=" + (",".join(sorted(codes)) if codes else "không có")]
    if status:
        labels.append("status=" + status)
    return codes, " [" + " · ".join(labels) + "]", not codes and not status and host in API_HOSTS


def drive_error_message(code, codes):
    if codes & {"accessNotConfigured", "SERVICE_DISABLED"}:
        return "Google Drive API chưa được bật trong project của API key."
    if codes & {"API_KEY_INVALID", "keyInvalid"}:
        return "Google từ chối API key. Kiểm tra GOOGLE_DRIVE_API_KEY trong .env."
    if any(c.startswith("API_KEY_") for c in codes):
        return "API key bị Google từ chối. Kiểm tra giới hạn ứng dụng và API trong Google Cloud Credentials."
    if codes & {"dailyLimitExceeded", "quotaExceeded", "RESOURCE_EXHAUSTED"}:
        return "Google Cloud báo vượt hạn mức API. Kiểm tra Quotas của project."
    if codes & {"downloadQuotaExceeded"}:
        return "Google Drive báo vượt hạn mức tải của tệp. Thử lại sau hoặc nhập ảnh gốc từ máy."
    if codes & {"appNotAuthorizedToFile", "insufficientFilePermissions", "authError", "ACCESS_TOKEN_SCOPE_INSUFFICIENT", "CREDENTIALS_MISSING"}:
        return "Google báo thiếu quyền/xác thực để tải. Kiểm tra quyền tải; nếu cần, dùng đăng nhập Google OAuth."
    if codes & {"domainPolicy"}:
        return "Chính sách Google Workspace chặn ứng dụng truy cập. Liên hệ quản trị viên Workspace."
    if codes & {"fileNotDownloadable", "downloadRestrictedForRevision", "download_restricted_for_revision", "cannotDownloadFile"}:
        return "Google không cho tải nội dung tệp bằng yêu cầu này. Kiểm tra loại tệp và quyền tải."
    if code in (401, 403, 404):
        return "Google Drive từ chối yêu cầu. Xem reason/status để xác định nguyên nhân."
    return f"Google Drive trả lỗi HTTP {code}."



def request(key, suffix, parameters, resource_keys):
    try:
        return _request_once(key, suffix, parameters, resource_keys)
    except DriveHttpFailure as exc:
        if (not isinstance(key, OAuthDriveAuth) and parameters.get("alt") == "media"
                and exc.code == 403 and exc.opaque_api):
            # Alternate officially supported key transport; don't override explicit denials.
            return _request_once(key, suffix, parameters, resource_keys, query_key=True)
        raise


def _request_once(key, suffix, parameters, resource_keys, *, query_key=False):
    params = dict(parameters)
    if isinstance(key, OAuthDriveAuth):
        credential = key.access_token()
        headers = {"Authorization": "Bearer " + credential}
    else:
        credential = key
        headers = {} if query_key else {"X-Goog-Api-Key": key}
        if query_key:
            params["key"] = key
    if resource_keys:
        headers["X-Goog-Drive-Resource-Keys"] = ",".join(resource_keys)
    target = Request(f"{BASE}{suffix}?{urlencode(params)}", headers=headers)
    try:
        try:
            return urlopen(target, timeout=25)
        except URLError as exc:
            if not isinstance(exc.reason, ssl.SSLCertVerificationError):
                raise
            try:
                import certifi
            except ImportError:
                raise ValueError("Python chưa xác minh được chứng chỉ HTTPS. Trong Terminal của PyCharm, chạy python -m pip install certifi rồi thử lại.") from None
            return urlopen(target, timeout=25, context=ssl.create_default_context(cafile=certifi.where()))
    except HTTPError as exc:
        codes, diagnostic, opaque = drive_http_details(exc, credential, parameters.get("alt") == "media")
        if exc.code in (429, 500, 502, 503, 504) or codes & {"rateLimitExceeded", "userRateLimitExceeded"}:
            raise RetryableDriveError("Google Drive đang bận hoặc giới hạn lượt gọi. Thử lại sau." + diagnostic) from None
        message = drive_error_message(exc.code, codes) + diagnostic
        if (query_key or isinstance(key, OAuthDriveAuth)) and exc.code == 403:
            message += (" · Đã dùng OAuth" if isinstance(key, OAuthDriveAuth) else " · Đã thử hai cách gửi API key; có thể dùng OAuth.")
        raise DriveHttpFailure(message, exc.code, opaque) from None
    except (URLError, TimeoutError) as exc:
        reason = exc.reason if isinstance(exc, URLError) else exc
        if isinstance(reason, ssl.SSLCertVerificationError):
            message = "Python chưa xác minh được chứng chỉ HTTPS, kể cả bằng certifi. Kiểm tra chứng chỉ của mạng hoặc proxy đang dùng."
        elif isinstance(reason, socket.gaierror):
            message = "Máy không phân giải được địa chỉ Google Drive (DNS). Kiểm tra kết nối mạng."
        elif isinstance(reason, TimeoutError):
            message = "Kết nối Google Drive hết thời gian chờ. Hãy thử lại trên mạng khác."
        else:
            message = "Python không mở được kết nối HTTPS tới Google Drive. Kiểm tra mạng hoặc proxy của máy."
        raise (RetryableDriveError if isinstance(reason, TimeoutError) else ValueError)(message) from None


def metadata(key, suffix, params, resources):
    with request(key, suffix, params, resources) as response:
        return json.load(response)


def photos(key, link):
    valid = google_drive_url(link)
    if valid is None:
        raise ValueError("Album chưa có link Google Drive hợp lệ.")
    parts = urlsplit(valid)
    query = parse_qs(parts.query)
    if parts.path == "/open":
        file_id = query.get("id", [""])[0]
    else:
        file_id = next(reversed([part for part in parts.path.split("/") if part and part not in {"view", "preview"}]))
    file_id = drive_id(file_id)
    resource_key = query.get("resourcekey", query.get("resourceKey", [""]))[0]
    resources = [f"{file_id}/{drive_id(resource_key)}"] if resource_key else []
    item = metadata(key, f"/{file_id}", {"fields": FIELDS, "supportsAllDrives": "true"}, resources)
    if item.get("mimeType") != "application/vnd.google-apps.folder":
        yield item, resources
        return
    params = {
        "q": f"'{file_id}' in parents and trashed = false",
        "fields": f"nextPageToken,files({FIELDS})",
        "pageSize": 100,
        "orderBy": "name",
        "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
    }
    while True:
        page = metadata(key, "", params, resources)
        yield from ((child, resources) for child in page.get("files", []))
        token = page.get("nextPageToken")
        if not token:
            break
        params["pageToken"] = token


def storage_target(destination, identifier, original, extension):
    """Reserve a stable original filename per Drive ID. Reuse V14 legacy paths
    so an existing album is not duplicated or broken by the update."""
    identifier = drive_id(identifier)
    with closing(sqlite3.connect(destination / ".drive_names.sqlite3", timeout=30)) as conn:
        with conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS names (
                drive_id TEXT PRIMARY KEY, filename TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE)""")
            conn.execute("BEGIN IMMEDIATE")
            saved = conn.execute("SELECT filename FROM names WHERE drive_id=?", (identifier,)).fetchone()
            if saved:
                name = saved[0]
                if not name or name in (".", "..") or Path(name).name != name or "/" in name or chr(92) in name:
                    raise ValueError("Tên tệp trong bộ nhớ nhập ảnh không hợp lệ.")
                return destination / name
            legacy = destination / f"{identifier}.{extension}"
            owner = conn.execute("SELECT drive_id FROM names WHERE name_key=?", (filename_key(legacy.name),)).fetchone()
            if legacy.is_file() and owner is None:
                name = legacy.name
            else:
                reserved = [r[0] for r in conn.execute("SELECT filename FROM names")]
                name = available_name(destination, original, extension, reserved)
            conn.execute("INSERT INTO names VALUES (?, ?, ?)", (identifier, name, filename_key(name)))
            return destination / name


def download_photos(album, link, progress, *, on_file=None, on_error=None, on_activity=None, on_idle=None):
    key = load_if_available()
    if key is None:
        key = (os.getenv("GOOGLE_DRIVE_API_KEY") or dotenv_values(ROOT / ".env").get("GOOGLE_DRIVE_API_KEY") or "").strip()
    if not key:
        raise ValueError("Thêm GOOGLE_DRIVE_API_KEY vào tệp .env rồi nhập lại.")
    destination = ROOT / "luu_tru" / "album_drive" / str(int(album))
    destination.mkdir(parents=True, exist_ok=True)
    records, skipped, pending, seen = {}, 0, {}, set()
    first_error = None
    activity_lock = Lock()
    last_activity = 0.0
    def activity(name, received, total):
        nonlocal last_activity
        if on_activity is None:
            return
        with activity_lock:
            now = time.monotonic()
            if now - last_activity >= 0.6:
                last_activity = now
                on_activity(name, received, total)

    def fail(exc):
        nonlocal skipped, first_error
        skipped += 1
        first_error = first_error or exc
        if on_error:
            on_error(str(exc))

    def drain(block=True):
        if not pending:
            return
        while True:
            done, _ = wait(pending, timeout=(0.75 if on_idle else None) if block else 0,
                           return_when=FIRST_COMPLETED)
            if done or not block:
                break
            if on_idle:
                on_idle()
        for future in sorted(done, key=pending.get):
            index = pending.pop(future)
            try:
                record = future.result()
            except (OSError, ValueError) as exc:
                fail(exc)
                continue
            records[index] = record
            # Called by the coordinator, not a download thread. A database
            # failure must stop the import, not be mistaken for a bad image.
            if on_file:
                on_file(record)
            progress(len(records))
        if on_idle:
            on_idle()

    # Keep only a small queue: save completed files while further files download.
    # Reserve names in listing order, retaining V14.1 filename compatibility.
    with ThreadPoolExecutor(max_workers=DOWNLOAD_WORKERS) as pool:
        for index, (item, resources) in enumerate(photos(key, link)):
            suffix = Path(item.get("name") or "").suffix.lower()
            extension = suffix[1:] if suffix in RAW_EXTENSIONS else FORMATS.get(item.get("mimeType"))
            if not extension:
                continue
            if item.get("capabilities", {}).get("canDownload") is False:
                fail(ValueError("Drive không cho phép tải một số ảnh."))
                continue
            identifier = drive_id(item.get("id"))
            if identifier in seen:
                continue
            seen.add(identifier)
            name = item.get("name") or f"Anh.{extension}"
            try:
                target = storage_target(destination, identifier, name, extension)
            except (OSError, ValueError, sqlite3.Error) as exc:
                fail(ValueError(f"Không đặt được tên ảnh: {exc}"))
                continue
            keys = [*resources]
            child_resource = item.get("resourceKey")
            if child_resource:
                link_key = f"{identifier}/{drive_id(child_resource)}"
                if link_key not in keys:
                    keys.append(link_key)
            future = pool.submit(receive_photo, key, identifier, keys, target, name, extension,
                                 activity if on_activity else None)
            pending[future] = index
            drain(block=len(pending) >= DOWNLOAD_WORKERS)
        while pending:
            drain()
    if not records and first_error is not None:
        raise first_error
    return [records[i] for i in sorted(records)], skipped


class ProgressiveImport:
    """Validate and commit the first usable image immediately, then small batches."""
    def __init__(self, validate, save, committed, clock=time.monotonic):
        self.validate, self.save, self.committed, self.clock = validate, save, committed, clock
        self.pending = []
        self.added = self.existing = self.invalid = 0
        self.first_issue = ""
        self.last_commit = clock()

    def issue(self, message):
        if not self.first_issue:
            self.first_issue = str(message)

    def accept(self, record):
        try:
            if not self.validate(record):
                raise ValueError(f"Không đọc được định dạng ảnh: {record[0]}")
        except (OSError, ValueError) as exc:
            self.invalid += 1
            self.issue(exc)
            return
        self.pending.append(record)
        if not (self.added + self.existing) or len(self.pending) >= 6 or self.clock() - self.last_commit >= 1.5:
            self.flush()

    def flush_due(self):
        if self.pending and self.clock() - self.last_commit >= 1.5:
            self.flush()

    def flush(self):
        if not self.pending:
            return
        batch, self.pending = self.pending, []
        count = self.save(batch)
        self.added += count
        self.existing += len(batch) - count
        self.last_commit = self.clock()
        self.committed(self.added, self.existing)


def receive_photo(key, identifier, resources, target, name, extension, activity=None):
    if not target.is_file():
        for attempt in range(3):
            try:
                if activity:
                    download(key, identifier, resources, target,
                             on_bytes=lambda received, total: activity(name, received, total))
                else:
                    download(key, identifier, resources, target)
                break
            except (RetryableDriveError, TimeoutError, ConnectionError, IncompleteRead) as exc:
                if attempt == 2:
                    detail = f" {exc}" if isinstance(exc, RetryableDriveError) else ""
                    raise ValueError(f"Không tải được ảnh {name} sau 3 lần thử." + detail) from None
                time.sleep(2 ** attempt)
    return name[:255], str(target), extension, target.stat().st_size


def download(key, identifier, resources, target, *, on_bytes=None):
    temporary = None
    try:
        with request(key, f"/{identifier}", {"alt": "media", "supportsAllDrives": "true"}, resources) as response:
            with NamedTemporaryFile(dir=target.parent, delete=False) as handle:
                temporary = Path(handle.name)
                length = 0
                expected = response.headers.get("Content-Length")
                total = int(expected) if expected and expected.isdigit() else None
                if on_bytes:
                    on_bytes(0, total)
                limit = 200 * 1024 * 1024 if target.suffix.lower() in RAW_EXTENSIONS else LIMIT
                if expected and expected.isdigit() and int(expected) > limit:
                    raise ValueError(f"Ảnh vượt quá {limit // (1024*1024)} MiB.")
                while chunk := response.read(262144):
                    length += len(chunk)
                    if length > limit:
                        raise ValueError(f"Ảnh vượt quá {limit // (1024*1024)} MiB.")
                    handle.write(chunk)
                    if on_bytes:
                        on_bytes(length, total)
                if expected and expected.isdigit() and length != int(expected):
                    raise RetryableDriveError("Tệp Drive tải chưa đủ dữ liệu.")
                if not length:
                    raise ValueError("Google Drive trả về tệp trống.")
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
