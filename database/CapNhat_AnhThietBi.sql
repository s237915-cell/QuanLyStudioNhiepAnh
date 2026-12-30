-- Chạy một lần trong database studio hiện tại nếu cần lưu ảnh riêng.
SET XACT_ABORT ON;
IF OBJECT_ID(N'dbo.THIET_BI', N'U') IS NULL
    THROW 51000, N'Chưa tìm thấy bảng THIET_BI. Kiểm tra database.', 1;
IF COL_LENGTH('dbo.THIET_BI','AnhThuNho') IS NULL
    ALTER TABLE dbo.THIET_BI ADD AnhThuNho varbinary(max) NULL;
