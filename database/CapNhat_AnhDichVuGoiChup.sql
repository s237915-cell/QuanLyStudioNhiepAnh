-- Chay mot lan tren database studio hien tai. Khong xoa du lieu.
SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.DICH_VU',N'U') IS NULL OR OBJECT_ID(N'dbo.GOI_CHUP',N'U') IS NULL
    THROW 51000,N'Chua tim thay bang DICH_VU hoac GOI_CHUP.',1;
IF COL_LENGTH('dbo.DICH_VU','AnhBia') IS NULL
    ALTER TABLE dbo.DICH_VU ADD AnhBia varbinary(max) NULL;
IF COL_LENGTH('dbo.GOI_CHUP','AnhBia') IS NULL
    ALTER TABLE dbo.GOI_CHUP ADD AnhBia varbinary(max) NULL;
COMMIT;
