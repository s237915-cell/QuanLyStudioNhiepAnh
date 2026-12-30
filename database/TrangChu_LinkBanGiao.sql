-- Chạy trong cơ sở dữ liệu của ứng dụng nếu dùng nút Nhận ảnh.
IF OBJECT_ID(N'dbo.ALBUM', N'U') IS NULL
    THROW 50001, N'Hãy chọn cơ sở dữ liệu TriQuang trước khi chạy.', 1;

IF COL_LENGTH(N'dbo.ALBUM', N'LinkBanGiao') IS NULL
    ALTER TABLE dbo.ALBUM ADD LinkBanGiao nvarchar(2048) NULL;

-- Điền riêng link Drive dành cho khách ở cột LinkBanGiao của album tương ứng.
-- Bỏ trống nếu chưa cấp link. Giữ quyền truy cập Drive theo khách nhận ảnh.
