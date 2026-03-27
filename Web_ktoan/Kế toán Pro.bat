@echo off
title Kế toán Pro - Ứng dụng quản lý tài chính
echo ========================================
echo    ĐANG KHỞI ĐỘNG KẾ TOÁN PRO
echo ========================================
echo.
echo Ứng dụng sẽ tự động mở trong trình duyệt...
echo Đợi một chút nhé!
echo.
echo Để dừng ứng dụng, đóng cửa sổ này
echo ========================================

cd /d "%~dp0"
python run_app.py

pause