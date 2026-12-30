IF OBJECT_ID(N'dbo.LICH_CHUP', N'U') IS NULL
    THROW 50001, N'Hãy chọn cơ sở dữ liệu TriQuang Studio trước khi chạy.', 1;

IF OBJECT_ID(N'dbo.GHI_CHU_LICH_TUAN', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.GHI_CHU_LICH_TUAN (
        Ngay date NOT NULL PRIMARY KEY,
        NoiDung nvarchar(2000) NOT NULL
    );
END;
