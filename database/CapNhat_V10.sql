-- Chay tren database TriQuang hien tai, mot lan. Khong thay doi bang cu.
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.GOI_CHUP',N'U') IS NULL OR OBJECT_ID(N'dbo.LICH_CHUP',N'U') IS NULL
   OR OBJECT_ID(N'dbo.KHACH_HANG',N'U') IS NULL
    THROW 51000,N'Chua tim thay database studio. Kiem tra database.',1;
IF OBJECT_ID(N'dbo.YEU_CAU_DAT_LICH',N'U') IS NULL
BEGIN
    CREATE TABLE dbo.YEU_CAU_DAT_LICH (
        MaYeuCau int IDENTITY(1,1) NOT NULL PRIMARY KEY,
        MaGui uniqueidentifier NOT NULL UNIQUE,
        HoTen nvarchar(100) NOT NULL,
        SDT varchar(15) NOT NULL,
        MaGoi int NOT NULL,
        TenGoi nvarchar(100) NOT NULL,
        NgayChup date NOT NULL,
        GioBatDau time(0) NOT NULL,
        DiaDiem nvarchar(255) NOT NULL,
        GhiChu nvarchar(500) NOT NULL,
        TrangThai nvarchar(30) NOT NULL DEFAULT N'Chờ xử lý',
        NgayGui datetime2(0) NOT NULL DEFAULT DATEADD(hour,7,SYSUTCDATETIME()),
        MaLich int NULL,
        MaNguoiXuLy int NULL,
        LyDo nvarchar(500) NULL,
        CONSTRAINT CK_YCDL_TrangThai CHECK(TrangThai IN(N'Chờ xử lý',N'Đã liên hệ',N'Đã tạo lịch',N'Đã từ chối')),
        CONSTRAINT CK_YCDL_MaLich CHECK((TrangThai=N'Đã tạo lịch' AND MaLich IS NOT NULL) OR (TrangThai<>N'Đã tạo lịch' AND MaLich IS NULL))
    );
    CREATE INDEX IX_YCDL_TrangThai ON dbo.YEU_CAU_DAT_LICH(TrangThai,NgayGui);
END;
COMMIT;
