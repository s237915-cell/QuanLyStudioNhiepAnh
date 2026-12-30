IF OBJECT_ID(N'dbo.HOP_DONG', N'U') IS NULL
    THROW 50001, N'Hãy chọn cơ sở dữ liệu của ứng dụng trước khi chạy.', 1;

IF COL_LENGTH(N'dbo.HOP_DONG', N'ChiTietHopDong') IS NULL
    ALTER TABLE dbo.HOP_DONG ADD ChiTietHopDong nvarchar(MAX) NULL;
