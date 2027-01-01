# QuanLyStudioNhiepAnh

**Hệ thống quản lý studio nhiếp ảnh và tích hợp AI phân tích hình ảnh**

## Nguyễn Trí Quang - 237915 - DH23TIN09

## 1. Giới thiệu

QuanLyStudioNhiepAnh là ứng dụng desktop hỗ trợ quản lý nghiệp vụ của studio nhiếp ảnh: tiếp nhận yêu cầu đặt lịch, tổ chức lịch chụp, quản lý khách hàng, nhân viên, dịch vụ, hợp đồng, thiết bị, album và tài chính. Hệ thống tích hợp phân tích kỹ thuật ảnh nhằm hỗ trợ công việc hậu kỳ và sàng lọc ảnh.

Phần mềm được thiết kế với giao diện tiếng Việt, dành cho khách hàng tại studio và nhân sự được phân quyền.

## 2. Trải nghiệm phần mềm

Đây là ứng dụng desktop. Tải mã nguồn từ repository, thực hiện phần cài đặt bên dưới, sau đó chạy `main.py`.

Sử dụng cơ sở dữ liệu thử nghiệm riêng. Khởi tạo tài khoản Admin bằng công cụ `tao_admin.py` sau khi kiểm tra cấu hình và chọn mật khẩu riêng cho môi trường thử nghiệm. Admin có thể tạo tài khoản nhân viên trong phần quản lý nhân sự.

Không sử dụng tài khoản studio thật hoặc dữ liệu khách hàng thật để làm mẫu. Bản demo trực tuyến không thuộc phạm vi bản desktop này.

## 3. Công nghệ sử dụng

| Công nghệ | Vai trò |
|---|---|
| Python | Xử lý nghiệp vụ và tích hợp AI |
| PyQt6 | Giao diện ứng dụng desktop |
| Microsoft SQL Server | Lưu trữ dữ liệu nghiệp vụ |
| pyodbc và ODBC Driver 18 | Kết nối SQL Server |
| NumPy, Pillow | Xử lý và đo các đặc trưng ảnh |
| rawpy | Giải mã ảnh RAW |
| MediaPipe Face Landmarker | Ước lượng dấu hiệu nhắm mắt |
| CLIP, sentence-transformers (tùy cấu hình) | Tìm ảnh theo nội dung và gợi ý nhãn ảnh |
| Google Drive API, OAuth 2.0 | Nhập ảnh từ Drive có quyền truy cập |
| PyCharm | Môi trường phát triển |

## 4. Chức năng chính

### Tiếp nhận khách hàng
- Xem bộ ảnh công khai, dịch vụ, gói chụp và bảng giá.
- Gửi yêu cầu đặt lịch; nhân sự tiếp nhận và chuyển thành lịch chụp.

### Quản lý vận hành
- Quản lý lịch chụp, phân công công việc, nhân viên và thiết bị.
- Quản lý khách hàng, gói dịch vụ, hợp đồng và chăm sóc khách hàng.
- Phân quyền theo Admin, Thợ chụp, Thợ quay, Hậu kỳ và Chăm sóc khách hàng.

### Album và AI
- Nhập ảnh từ máy tính hoặc từ thư mục Google Drive được cấp quyền.
- Quản lý ảnh, ảnh bìa, album và trạng thái bàn giao.
- Đánh giá độ nét và ánh sáng; đánh dấu ảnh cần kiểm tra.
- Phát hiện ảnh trùng chính xác, gợi ý ảnh gần giống.
- Ước lượng dấu hiệu nhắm mắt.
- Hỗ trợ RAW của Canon, Sony, Nikon, Fujifilm và các định dạng tương thích khác (khả năng giải mã phụ thuộc model máy và phiên bản thư viện).

### Tài chính và báo cáo
- Quản lý thu chi, thanh toán và công nợ.
- Thống kê lịch chụp, gói dịch vụ, phân công, bàn giao và kết quả phân tích ảnh.
- Xuất báo cáo CSV.

## 5. Cấu trúc dự án

```text
QuanLyStudioNhiepAnh/
├── ai/                     # Giải mã, phân tích và sàng lọc ảnh
├── database/               # SQL, cập nhật schema, cấu hình mẫu
├── giao_dien/              # Giao diện PyQt6
├── xu_ly/                  # Nghiệp vụ, DAO, phân quyền, Google Drive
├── tai_nguyen/             # Tài nguyên giao diện
├── kiem_thu/               # Kiểm thử
├── main.py                 # Khởi chạy ứng dụng
├── tao_admin.py            # Công cụ khởi tạo quản trị viên
├── tai_model_mat.py        # Tải mô hình nhận diện mắt
├── ket_noi_google_drive.py # Kết nối OAuth Drive
├── requirements.txt        # Thư viện Python
├── studio_public.example.json
├── .env.example
├── .gitignore
└── README.md
```

Thư mục lưu ảnh, mô hình tải về và cấu hình cá nhân được giữ ngoài Git hoặc tạo khi cài đặt.

## 6. Hướng dẫn cài đặt

### Bước 1. Chuẩn bị môi trường

- Python có phiên bản phù hợp với các thư viện trong requirements.txt; nếu thiếu wheel cho Python mới, thử môi trường Python 3.12 riêng với phiên bản dependency tương thích.
- SQL Server thử nghiệm có thể truy cập được, Microsoft ODBC Driver 18 for SQL Server.
- Công cụ chạy SQL (ví dụ SSMS trên Windows) và PyCharm hoặc terminal.

Tải repository về máy bằng nút Code hoặc git clone, rồi mở terminal tại thư mục dự án.

### Bước 2. Cài thư viện Python

Windows (PowerShell):

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

macOS:

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

Nếu requirements được xuất từ môi trường khác hệ điều hành và có gói không tương thích, xử lý phiên bản tương thích trong môi trường ảo riêng. Không chỉnh sửa môi trường đang chạy ổn định.

### Bước 3. Khởi tạo cơ sở dữ liệu

Tạo database mới tên `PhotographyStudioDB`, sau đó thực hiện SQL theo thứ tự trong [database/HUONG_DAN_SQL.md](database/HUONG_DAN_SQL.md). Chọn đúng database trước khi chạy; dừng nếu có lỗi. Không chạy lại các script tạo bảng trên database thật đang hoạt động.

### Bước 4. Cấu hình ứng dụng

Chỉ trên bản cài mới, sao chép các file mẫu:

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
Copy-Item database/ket_noi.example.py database/ket_noi.py
Copy-Item studio_public.example.json studio_public.json
```

macOS:

```bash
cp .env.example .env
cp database/ket_noi.example.py database/ket_noi.py
cp studio_public.example.json studio_public.json
```

Điền thông tin kết nối máy SQL được cấp phép trong .env; không đưa mật khẩu thật lên GitHub. Mặc định template yêu cầu chứng chỉ TLS hợp lệ. Chỉ dùng DB_TRUST_SERVER_CERTIFICATE=1 với máy chủ thử nghiệm đã tin cậy dùng chứng chỉ tự ký.

Nếu bản cài yêu cầu module config.py không có trong Git, kiểm tra yêu cầu cấu hình của bản gốc trước khi chạy. Không sao chép cấu hình thật.

### Bước 5. Tải mô hình AI và tạo tài khoản Admin

Dùng Python của môi trường ảo (thay python bằng đường dẫn tương ứng nếu chưa kích hoạt):

```bash
python tai_model_mat.py
```

Script tải mô hình MediaPipe và xác minh checksum. Kiểm tra công cụ `tao_admin.py`, chọn thông tin riêng cho môi trường demo trước khi chạy tạo tài khoản. Tài khoản mẫu cố định không được dùng trên hệ thống thật.

Các mô hình tìm ảnh CLIP chỉ hoạt động khi đã cài các dependency và tải mô hình tương ứng vào cache local. AI là công cụ hỗ trợ, kết quả có thể sai hoặc không đánh giá được; không tự động xóa ảnh.

### Bước 6. Khởi chạy

Windows:

```powershell
.\.venv\Scripts\python.exe main.py
```

macOS:

```bash
./.venv/bin/python main.py
```

Đăng nhập bằng tài khoản đã tạo. Có thể thiết lập ảnh bìa, banner và bộ ảnh công khai bằng tài nguyên được phép chia sẻ.

## 7. Cấu hình nhập ảnh Google Drive (tùy chọn)

Bật Drive API trên Google Cloud, tạo OAuth client loại Desktop app, cấu hình người dùng thử nghiệm nếu cần, rồi tải JSON OAuth về máy riêng.

```bash
python ket_noi_google_drive.py "/duong/dan/client_secret.json"
```

Chọn tài khoản Google có quyền đọc và tải ảnh. Không chia sẻ client secret hoặc token; tài liệu doanh nghiệp/trường học có thể bị hạn chế bởi quản trị viên. API key có thể được cấu hình khi phù hợp, nhưng không thay thế quyền đọc dữ liệu riêng tư.

Ảnh khách hàng và dữ liệu thật không nằm trong repo. Nếu cần trình diễn, sử dụng thư mục ảnh thử nghiệm được cấp quyền.

## 8. Kiểm thử nghiệp vụ

1. Gửi yêu cầu đặt lịch từ trang khách hàng.
2. Đăng nhập Admin, tiếp nhận yêu cầu, tạo lịch, phân công nhân sự và lập hợp đồng.
3. Kiểm tra quyền Admin/nhân viên, ghi nhận thanh toán và theo dõi báo cáo.
4. Tạo album, nhập ảnh, kiểm tra AI, gỡ ảnh thử và cập nhật bàn giao.

Chạy trên cơ sở dữ liệu demo riêng. Hướng dẫn cài mới cần được kiểm thử lại trên máy chưa từng cài ứng dụng, bao gồm kết nối SQL và tương thích dependencies.

## 9. Thông tin đề tài

- Tên đề tài: Quản lý studio nhiếp ảnh và tích hợp AI phân tích hình ảnh.
- Tên ứng dụng: QuanLyStudioNhiepAnh.
- Loại ứng dụng: Desktop Application.
- Ngôn ngữ: Python.
- Cơ sở dữ liệu: Microsoft SQL Server.

## 10. Mục đích sử dụng

Phần mềm phục vụ học tập, nghiên cứu và thực hiện đồ án. Nội dung, ảnh khách hàng và dữ liệu hoạt động thực tế chỉ được sử dụng khi có quyền phù hợp.
