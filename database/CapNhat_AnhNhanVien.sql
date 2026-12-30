-- Chạy trên cơ sở dữ liệu studio nếu cần lưu ảnh đại diện.
SET XACT_ABORT ON;
IF OBJECT_ID(N'dbo.NHAN_VIEN', N'U') IS NULL
    THROW 51000, N'Không tìm thấy bảng NHAN_VIEN. Hãy chọn đúng cơ sở dữ liệu.', 1;
IF COL_LENGTH('dbo.NHAN_VIEN','AnhDaiDien') IS NULL
    ALTER TABLE dbo.NHAN_VIEN ADD AnhDaiDien varbinary(max) NULL;
