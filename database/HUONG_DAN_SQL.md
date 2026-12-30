# Chuẩn bị SQL Server cho cài đặt mới

Giữ nguyên toàn bộ SQL đang có trong project. Các bản bổ sung V7, V10, ảnh nhân viên và ảnh thiết bị đi kèm bộ chuẩn bị GitHub; không cần chạy lại trên database đang dùng nếu schema đã đầy đủ.

Chỉ trên database demo mới/rỗng: tạo database có tên PhotographyStudioDB, chọn đúng database. File CSDL.sql gốc khai báo tên database PhotographyStudioDB; nếu đổi tên phải xử lý nhất quán các tham chiếu trong file.

Chạy lần lượt các file sau (kiểm tra lỗi sau mỗi script):
1. CSDL.sql
2. Album_Anh_Bia.sql
3. TrangChu_LinkBanGiao.sql
4. CapNhat_ChamSoc.sql
5. CapNhat_CongViec.sql
6. CapNhat_GhiChuLichTuan.sql
7. CapNhat_HopDong_ChiTiet.sql
8. CapNhat_ThietBi.sql
9. CapNhat_ThuChi.sql
10. CapNhat_AnhDichVuGoiChup.sql
11. CapNhat_AnhNhanVien.sql
12. CapNhat_AnhThietBi.sql
13. CapNhat_V7.sql
14. CapNhat_V10.sql

KiemTra_V10.sql là script đọc để kiểm tra bảng yêu cầu đặt lịch, không dùng để tạo bảng.

Thứ tự dựa trên các bản SQL được cung cấp trước đây. Chưa được chạy thử trên SQL Server sạch trong môi trường này; nếu có lỗi DDL cần dừng và rà soát schema, không bỏ qua lỗi. Các tệp SQL ở máy của bạn cần kiểm tra không chứa dữ liệu khách hàng hoặc thông tin đăng nhập trước khi commit. Không xuất database thật lên GitHub.
