SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.LICH_CHUP', N'U') IS NULL
    OR OBJECT_ID(N'dbo.NHAN_VIEN', N'U') IS NULL
    OR OBJECT_ID(N'dbo.TAI_KHOAN', N'U') IS NULL
    THROW 51000, N'Hãy chọn đúng database TriQuang Studio.', 1;

IF OBJECT_ID(N'dbo.THIET_BI', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.THIET_BI (
        MaTB int IDENTITY PRIMARY KEY,
        MaTaiSan nvarchar(40) NOT NULL UNIQUE,
        Ten nvarchar(150) NOT NULL,
        Nhom nvarchar(40) NOT NULL,
        TinhTrang nvarchar(30) NOT NULL,
        GhiChu nvarchar(500) NULL
    );
END;

IF OBJECT_ID(N'dbo.MUON_THIET_BI', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.MUON_THIET_BI (
        MaMuon int IDENTITY PRIMARY KEY,
        MaTB int NOT NULL REFERENCES dbo.THIET_BI(MaTB),
        MaNV int NOT NULL REFERENCES dbo.NHAN_VIEN(MaNV),
        MaLich int NULL REFERENCES dbo.LICH_CHUP(MaLich),
        NgayMuon date NOT NULL,
        HenTra date NOT NULL,
        NgayTra date NULL,
        TinhTrangKhiTra nvarchar(30) NULL,
        CONSTRAINT CK_MUON_THIET_BI_Ngay CHECK (HenTra >= NgayMuon AND (NgayTra IS NULL OR NgayTra >= NgayMuon))
    );
    CREATE UNIQUE INDEX UX_MUON_THIET_BI_DangMuon ON dbo.MUON_THIET_BI(MaTB) WHERE NgayTra IS NULL;
END;
COMMIT TRANSACTION;
