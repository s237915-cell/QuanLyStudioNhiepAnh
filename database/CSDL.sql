-- PhotographyStudioDB.dbo.DICH_VU definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.DICH_VU;

CREATE TABLE PhotographyStudioDB.dbo.DICH_VU (
	MaDV int IDENTITY(1,1) NOT NULL,
	TenDV nvarchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	MoTa nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	GiaCoBan decimal(18,2) DEFAULT 0 NULL,
	TrangThai bit DEFAULT 1 NULL,
	CONSTRAINT PK__DICH_VU__27258657E4DF57C4 PRIMARY KEY (MaDV)
);


-- PhotographyStudioDB.dbo.EKIP definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.EKIP;

CREATE TABLE PhotographyStudioDB.dbo.EKIP (
	MaEkip int IDENTITY(1,1) NOT NULL,
	TenEkip nvarchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	MoTa nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	TrangThai bit DEFAULT 1 NULL,
	CONSTRAINT PK__EKIP__CAA9CB4BDF41D913 PRIMARY KEY (MaEkip)
);


-- PhotographyStudioDB.dbo.KHACH_HANG definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.KHACH_HANG;

CREATE TABLE PhotographyStudioDB.dbo.KHACH_HANG (
	MaKH int IDENTITY(1,1) NOT NULL,
	HoTen nvarchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	SDT varchar(15) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	Email varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	DiaChi nvarchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	GhiChu nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	NgayTao datetime2 DEFAULT sysdatetime() NULL,
	CONSTRAINT PK__KHACH_HA__2725CF1E83891492 PRIMARY KEY (MaKH)
);


-- PhotographyStudioDB.dbo.NHAN_VIEN definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.NHAN_VIEN;

CREATE TABLE PhotographyStudioDB.dbo.NHAN_VIEN (
	MaNV int IDENTITY(1,1) NOT NULL,
	HoTen nvarchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	GioiTinh nvarchar(10) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	NgaySinh date NULL,
	SDT varchar(15) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	Email varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	DiaChi nvarchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	ChucVu nvarchar(50) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	NgayVaoLam date NULL,
	TrangThai nvarchar(20) COLLATE SQL_Latin1_General_CP1_CI_AS DEFAULT N'Đang làm' NULL,
	CONSTRAINT PK__NHAN_VIE__2725D70AC7CBC609 PRIMARY KEY (MaNV)
);


-- PhotographyStudioDB.dbo.GOI_CHUP definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.GOI_CHUP;

CREATE TABLE PhotographyStudioDB.dbo.GOI_CHUP (
	MaGoi int IDENTITY(1,1) NOT NULL,
	MaDV int NOT NULL,
	TenGoi nvarchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	MoTa nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	GiaGoi decimal(18,2) NOT NULL,
	ThoiLuong int NULL,
	TrangThai bit DEFAULT 1 NULL,
	CONSTRAINT PK__GOI_CHUP__3CD30F6951B13989 PRIMARY KEY (MaGoi),
	CONSTRAINT FK_GOICHUP_DICHVU FOREIGN KEY (MaDV) REFERENCES PhotographyStudioDB.dbo.DICH_VU(MaDV)
);
ALTER TABLE PhotographyStudioDB.dbo.GOI_CHUP WITH NOCHECK ADD CONSTRAINT CK_GOICHUP_GIA CHECK (([GiaGoi]>=(0)));


-- PhotographyStudioDB.dbo.LICH_CHUP definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.LICH_CHUP;

CREATE TABLE PhotographyStudioDB.dbo.LICH_CHUP (
	MaLich int IDENTITY(1,1) NOT NULL,
	MaKH int NOT NULL,
	MaGoi int NOT NULL,
	NgayChup date NOT NULL,
	GioBatDau time NOT NULL,
	GioKetThuc time NULL,
	DiaDiem nvarchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	GhiChu nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	TrangThai nvarchar(30) COLLATE SQL_Latin1_General_CP1_CI_AS DEFAULT N'Chờ xác nhận' NULL,
	NgayTao datetime2 DEFAULT sysdatetime() NULL,
	CONSTRAINT PK__LICH_CHU__728A9AE9D32BDBFE PRIMARY KEY (MaLich),
	CONSTRAINT FK_LICHCHUP_GOICHUP FOREIGN KEY (MaGoi) REFERENCES PhotographyStudioDB.dbo.GOI_CHUP(MaGoi),
	CONSTRAINT FK_LICHCHUP_KHACHHANG FOREIGN KEY (MaKH) REFERENCES PhotographyStudioDB.dbo.KHACH_HANG(MaKH)
);
 CREATE NONCLUSTERED INDEX IX_LICHCHUP_KH ON PhotographyStudioDB.dbo.LICH_CHUP (  MaKH ASC  )  
	 WITH (  PAD_INDEX = OFF ,FILLFACTOR = 100  ,SORT_IN_TEMPDB = OFF , IGNORE_DUP_KEY = OFF , STATISTICS_NORECOMPUTE = OFF , ONLINE = OFF , ALLOW_ROW_LOCKS = ON , ALLOW_PAGE_LOCKS = ON  )
	 ON [PRIMARY ] ;
 CREATE NONCLUSTERED INDEX IX_LICHCHUP_NGAY ON PhotographyStudioDB.dbo.LICH_CHUP (  NgayChup ASC  )  
	 WITH (  PAD_INDEX = OFF ,FILLFACTOR = 100  ,SORT_IN_TEMPDB = OFF , IGNORE_DUP_KEY = OFF , STATISTICS_NORECOMPUTE = OFF , ONLINE = OFF , ALLOW_ROW_LOCKS = ON , ALLOW_PAGE_LOCKS = ON  )
	 ON [PRIMARY ] ;
ALTER TABLE PhotographyStudioDB.dbo.LICH_CHUP WITH NOCHECK ADD CONSTRAINT CK_LICHCHUP_THOIGIAN CHECK (([GioKetThuc] IS NULL OR [GioKetThuc]>[GioBatDau]));


-- PhotographyStudioDB.dbo.PHAN_CONG definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.PHAN_CONG;

CREATE TABLE PhotographyStudioDB.dbo.PHAN_CONG (
	MaPC int IDENTITY(1,1) NOT NULL,
	MaLich int NOT NULL,
	MaNV int NOT NULL,
	MaEkip int NULL,
	VaiTro nvarchar(50) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	GhiChu nvarchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	CONSTRAINT PK__PHAN_CON__2725E7E58A39F0B9 PRIMARY KEY (MaPC),
	CONSTRAINT UQ_PHANCONG UNIQUE (MaLich,MaNV),
	CONSTRAINT FK_PHANCONG_EKIP FOREIGN KEY (MaEkip) REFERENCES PhotographyStudioDB.dbo.EKIP(MaEkip),
	CONSTRAINT FK_PHANCONG_LICH FOREIGN KEY (MaLich) REFERENCES PhotographyStudioDB.dbo.LICH_CHUP(MaLich),
	CONSTRAINT FK_PHANCONG_NHANVIEN FOREIGN KEY (MaNV) REFERENCES PhotographyStudioDB.dbo.NHAN_VIEN(MaNV)
);


-- PhotographyStudioDB.dbo.TAI_KHOAN definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.TAI_KHOAN;

CREATE TABLE PhotographyStudioDB.dbo.TAI_KHOAN (
	MaTK int IDENTITY(1,1) NOT NULL,
	TenDangNhap varchar(50) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	MatKhauHash varchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	Quyen nvarchar(20) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	MaNV int NULL,
	TrangThai bit DEFAULT 1 NULL,
	CONSTRAINT PK__TAI_KHOA__27250070F24B080B PRIMARY KEY (MaTK),
	CONSTRAINT UQ__TAI_KHOA__55F68FC07BFD1F1E UNIQUE (TenDangNhap),
	CONSTRAINT FK_TAIKHOAN_NHANVIEN FOREIGN KEY (MaNV) REFERENCES PhotographyStudioDB.dbo.NHAN_VIEN(MaNV)
);
ALTER TABLE PhotographyStudioDB.dbo.TAI_KHOAN WITH NOCHECK ADD CONSTRAINT CK_TAIKHOAN_QUYEN CHECK (([Quyen]=N'NhanVien' OR [Quyen]=N'Admin'));


-- PhotographyStudioDB.dbo.ALBUM definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.ALBUM;

CREATE TABLE PhotographyStudioDB.dbo.ALBUM (
	MaAlbum int IDENTITY(1,1) NOT NULL,
	MaLich int NOT NULL,
	TenAlbum nvarchar(150) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	MoTa nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	NgayTao datetime2 DEFAULT sysdatetime() NULL,
	ThuMucLuuTru nvarchar(500) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	TrangThai nvarchar(30) COLLATE SQL_Latin1_General_CP1_CI_AS DEFAULT N'Đang xử lý' NULL,
	CONSTRAINT PK__ALBUM__0AE6D6CC860CC9D6 PRIMARY KEY (MaAlbum),
	CONSTRAINT FK_ALBUM_LICH FOREIGN KEY (MaLich) REFERENCES PhotographyStudioDB.dbo.LICH_CHUP(MaLich)
);


-- PhotographyStudioDB.dbo.HINH_ANH definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.HINH_ANH;

CREATE TABLE PhotographyStudioDB.dbo.HINH_ANH (
	MaAnh int IDENTITY(1,1) NOT NULL,
	MaAlbum int NOT NULL,
	TenAnh nvarchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	DuongDan nvarchar(1000) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	DinhDang varchar(20) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	KichThuoc bigint NULL,
	ChieuRong int NULL,
	ChieuCao int NULL,
	NgayThem datetime2 DEFAULT sysdatetime() NULL,
	TrangThai nvarchar(30) COLLATE SQL_Latin1_General_CP1_CI_AS DEFAULT N'Chưa phân tích' NULL,
	CONSTRAINT PK__HINH_ANH__356240DF4A664046 PRIMARY KEY (MaAnh),
	CONSTRAINT FK_HINHANH_ALBUM FOREIGN KEY (MaAlbum) REFERENCES PhotographyStudioDB.dbo.ALBUM(MaAlbum)
);
 CREATE NONCLUSTERED INDEX IX_HINHANH_ALBUM ON PhotographyStudioDB.dbo.HINH_ANH (  MaAlbum ASC  )  
	 WITH (  PAD_INDEX = OFF ,FILLFACTOR = 100  ,SORT_IN_TEMPDB = OFF , IGNORE_DUP_KEY = OFF , STATISTICS_NORECOMPUTE = OFF , ONLINE = OFF , ALLOW_ROW_LOCKS = ON , ALLOW_PAGE_LOCKS = ON  )
	 ON [PRIMARY ] ;


-- PhotographyStudioDB.dbo.HOP_DONG definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.HOP_DONG;

CREATE TABLE PhotographyStudioDB.dbo.HOP_DONG (
	MaHD int IDENTITY(1,1) NOT NULL,
	MaLich int NOT NULL,
	MaKH int NOT NULL,
	SoHopDong varchar(50) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	NgayKy date NULL,
	TongTien decimal(18,2) DEFAULT 0 NOT NULL,
	DieuKhoan nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	TrangThai nvarchar(30) COLLATE SQL_Latin1_General_CP1_CI_AS DEFAULT N'Chưa ký' NULL,
	CONSTRAINT PK__HOP_DONG__2725A6E0F7337F40 PRIMARY KEY (MaHD),
	CONSTRAINT UQ__HOP_DONG__71C5D5BBB88E969E UNIQUE (SoHopDong),
	CONSTRAINT UQ__HOP_DONG__728A9AE89E7B0F9E UNIQUE (MaLich),
	CONSTRAINT FK_HOPDONG_KHACHHANG FOREIGN KEY (MaKH) REFERENCES PhotographyStudioDB.dbo.KHACH_HANG(MaKH),
	CONSTRAINT FK_HOPDONG_LICH FOREIGN KEY (MaLich) REFERENCES PhotographyStudioDB.dbo.LICH_CHUP(MaLich)
);
ALTER TABLE PhotographyStudioDB.dbo.HOP_DONG WITH NOCHECK ADD CONSTRAINT CK_HOPDONG_TONGTIEN CHECK (([TongTien]>=(0)));


-- PhotographyStudioDB.dbo.NHAT_KY_HOAT_DONG definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.NHAT_KY_HOAT_DONG;

CREATE TABLE PhotographyStudioDB.dbo.NHAT_KY_HOAT_DONG (
	MaNK int IDENTITY(1,1) NOT NULL,
	MaTK int NULL,
	HanhDong nvarchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NOT NULL,
	BangDuLieu nvarchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	MaBanGhi int NULL,
	NoiDung nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	ThoiGian datetime2 DEFAULT sysdatetime() NULL,
	CONSTRAINT PK__NHAT_KY___2725D73F015D15CF PRIMARY KEY (MaNK),
	CONSTRAINT FK_NHATKY_TAIKHOAN FOREIGN KEY (MaTK) REFERENCES PhotographyStudioDB.dbo.TAI_KHOAN(MaTK)
);


-- PhotographyStudioDB.dbo.NHOM_ANH_TRUNG definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.NHOM_ANH_TRUNG;

CREATE TABLE PhotographyStudioDB.dbo.NHOM_ANH_TRUNG (
	MaNhom int IDENTITY(1,1) NOT NULL,
	MaAlbum int NOT NULL,
	MaBam varchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	NgayPhatHien datetime2 DEFAULT sysdatetime() NULL,
	GhiChu nvarchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	CONSTRAINT PK__NHOM_ANH__234F91CDADC367A3 PRIMARY KEY (MaNhom),
	CONSTRAINT FK_NHOMTRUNG_ALBUM FOREIGN KEY (MaAlbum) REFERENCES PhotographyStudioDB.dbo.ALBUM(MaAlbum)
);


-- PhotographyStudioDB.dbo.PHAN_TICH_AI definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.PHAN_TICH_AI;

CREATE TABLE PhotographyStudioDB.dbo.PHAN_TICH_AI (
	MaPhanTich int IDENTITY(1,1) NOT NULL,
	MaAnh int NOT NULL,
	DiemDoNet float NULL,
	DiemAnhSang float NULL,
	DiemChatLuong float NULL,
	KetQuaDoNet nvarchar(50) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	KetQuaAnhSang nvarchar(50) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	LaAnhTrung bit DEFAULT 0 NULL,
	PhuongPhap nvarchar(100) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	ThoiGianXuLy float NULL,
	NgayPhanTich datetime2 DEFAULT sysdatetime() NULL,
	GhiChu nvarchar(MAX) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	CONSTRAINT PK__PHAN_TIC__4180FCAEEDD5D82B PRIMARY KEY (MaPhanTich),
	CONSTRAINT FK_PHANTICH_HINHANH FOREIGN KEY (MaAnh) REFERENCES PhotographyStudioDB.dbo.HINH_ANH(MaAnh)
);
 CREATE NONCLUSTERED INDEX IX_PHANTICH_ANH ON PhotographyStudioDB.dbo.PHAN_TICH_AI (  MaAnh ASC  )  
	 WITH (  PAD_INDEX = OFF ,FILLFACTOR = 100  ,SORT_IN_TEMPDB = OFF , IGNORE_DUP_KEY = OFF , STATISTICS_NORECOMPUTE = OFF , ONLINE = OFF , ALLOW_ROW_LOCKS = ON , ALLOW_PAGE_LOCKS = ON  )
	 ON [PRIMARY ] ;


-- PhotographyStudioDB.dbo.THANH_TOAN definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.THANH_TOAN;

CREATE TABLE PhotographyStudioDB.dbo.THANH_TOAN (
	MaTT int IDENTITY(1,1) NOT NULL,
	MaHD int NOT NULL,
	MaNV int NULL,
	NgayThanhToan datetime2 DEFAULT sysdatetime() NULL,
	SoTien decimal(18,2) NOT NULL,
	PhuongThuc nvarchar(50) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	GhiChu nvarchar(255) COLLATE SQL_Latin1_General_CP1_CI_AS NULL,
	CONSTRAINT PK__THANH_TO__2725007970F36F65 PRIMARY KEY (MaTT),
	CONSTRAINT FK_THANHTOAN_HOPDONG FOREIGN KEY (MaHD) REFERENCES PhotographyStudioDB.dbo.HOP_DONG(MaHD),
	CONSTRAINT FK_THANHTOAN_NHANVIEN FOREIGN KEY (MaNV) REFERENCES PhotographyStudioDB.dbo.NHAN_VIEN(MaNV)
);
 CREATE NONCLUSTERED INDEX IX_THANHTOAN_HOPDONG ON PhotographyStudioDB.dbo.THANH_TOAN (  MaHD ASC  )  
	 WITH (  PAD_INDEX = OFF ,FILLFACTOR = 100  ,SORT_IN_TEMPDB = OFF , IGNORE_DUP_KEY = OFF , STATISTICS_NORECOMPUTE = OFF , ONLINE = OFF , ALLOW_ROW_LOCKS = ON , ALLOW_PAGE_LOCKS = ON  )
	 ON [PRIMARY ] ;
ALTER TABLE PhotographyStudioDB.dbo.THANH_TOAN WITH NOCHECK ADD CONSTRAINT CK_THANHTOAN_SOTIEN CHECK (([SoTien]>(0)));


-- PhotographyStudioDB.dbo.CHI_TIET_NHOM_ANH definition

-- Drop table

-- DROP TABLE PhotographyStudioDB.dbo.CHI_TIET_NHOM_ANH;

CREATE TABLE PhotographyStudioDB.dbo.CHI_TIET_NHOM_ANH (
	MaCT int IDENTITY(1,1) NOT NULL,
	MaNhom int NOT NULL,
	MaAnh int NOT NULL,
	DoTuongDong float NULL,
	CONSTRAINT PK__CHI_TIET__27258E74C95714D4 PRIMARY KEY (MaCT),
	CONSTRAINT UQ_NHOM_ANH UNIQUE (MaNhom,MaAnh),
	CONSTRAINT FK_CT_ANH FOREIGN KEY (MaAnh) REFERENCES PhotographyStudioDB.dbo.HINH_ANH(MaAnh),
	CONSTRAINT FK_CT_NHOM FOREIGN KEY (MaNhom) REFERENCES PhotographyStudioDB.dbo.NHOM_ANH_TRUNG(MaNhom)
);