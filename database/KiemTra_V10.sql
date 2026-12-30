-- Chi doc thong tin, khong thay doi du lieu.
SELECT DB_NAME() AS DatabaseDangChon,
       CASE WHEN OBJECT_ID(N'dbo.YEU_CAU_DAT_LICH',N'U') IS NULL
            THEN N'Chưa cài bảng yêu cầu - chạy CapNhat_V10.sql'
            ELSE N'Đã có bảng yêu cầu' END AS TinhTrang;
IF OBJECT_ID(N'dbo.YEU_CAU_DAT_LICH',N'U') IS NOT NULL
    EXEC sp_executesql N'SELECT TrangThai, COUNT(*) AS SoYeuCau
                         FROM dbo.YEU_CAU_DAT_LICH GROUP BY TrangThai;';
