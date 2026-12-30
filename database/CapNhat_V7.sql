-- Chon dung database TriQuang Studio hien tai. Khong thay doi cac dong du lieu.
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.DICH_VU',N'U') IS NULL OR OBJECT_ID(N'dbo.GOI_CHUP',N'U') IS NULL
   OR OBJECT_ID(N'dbo.HOP_DONG',N'U') IS NULL
    THROW 51000,N'Chua tim thay cac bang studio. Kiem tra database.',1;
IF COL_LENGTH('dbo.DICH_VU','AnhBia') IS NULL
    ALTER TABLE dbo.DICH_VU ADD AnhBia varbinary(max) NULL;
IF COL_LENGTH('dbo.GOI_CHUP','AnhBia') IS NULL
    ALTER TABLE dbo.GOI_CHUP ADD AnhBia varbinary(max) NULL;
IF COL_LENGTH('dbo.GOI_CHUP','BanGiao') IS NULL
    ALTER TABLE dbo.GOI_CHUP ADD BanGiao nvarchar(max) NULL;
IF COL_LENGTH('dbo.HOP_DONG','ChiTietHopDong') IS NULL
    ALTER TABLE dbo.HOP_DONG ADD ChiTietHopDong nvarchar(max) NULL;
IF OBJECT_ID(N'dbo.CAU_HINH_HOP_DONG',N'U') IS NULL
    CREATE TABLE dbo.CAU_HINH_HOP_DONG (
        Ma int NOT NULL PRIMARY KEY CHECK (Ma=1),
        NoiDung nvarchar(max) NOT NULL
    );
COMMIT;
