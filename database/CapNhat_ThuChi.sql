/* Chạy trên database PhotographyStudioDB của TriQuang Studio.
   Chỉ tạo bảng chi phí nếu chưa có; không sửa/xóa dữ liệu THANH_TOAN hiện tại. */
IF DB_NAME() <> N'PhotographyStudioDB'
    PRINT N'CẢNH BÁO: Database hiện tại không phải PhotographyStudioDB. Hãy xác nhận trước khi chạy.';
GO
IF OBJECT_ID(N'dbo.CHI_PHI', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.CHI_PHI (
        MaChiPhi INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_CHI_PHI PRIMARY KEY,
        NgayChi DATE NOT NULL CONSTRAINT DF_CHI_PHI_NgayChi DEFAULT (CONVERT(date, GETDATE())),
        DanhMuc NVARCHAR(80) NOT NULL,
        NoiDung NVARCHAR(500) NULL,
        SoTien DECIMAL(18,2) NOT NULL,
        PhuongThuc NVARCHAR(50) NULL,
        MaNV INT NULL,
        NgayTao DATETIME2 NOT NULL CONSTRAINT DF_CHI_PHI_NgayTao DEFAULT (SYSDATETIME()),
        CONSTRAINT CK_CHI_PHI_SoTien CHECK (SoTien > 0),
        CONSTRAINT FK_CHI_PHI_NHAN_VIEN FOREIGN KEY (MaNV) REFERENCES dbo.NHAN_VIEN(MaNV)
    );
    CREATE INDEX IX_CHI_PHI_NgayChi ON dbo.CHI_PHI(NgayChi);
END;
GO
