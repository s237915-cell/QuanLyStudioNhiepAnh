-- Chọn database mà TriQuang kết nối trước khi chạy đoạn lệnh này.
IF COL_LENGTH('dbo.ALBUM', 'MaAnhBia') IS NULL
    ALTER TABLE dbo.ALBUM ADD MaAnhBia INT NULL;
GO
