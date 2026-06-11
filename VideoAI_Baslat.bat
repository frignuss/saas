@echo off
title Video AI Sunucusu
color 0A

echo.
echo ========================================================
echo   VIDEO OTO-PILOT SISTEMI BASLATILIYOR...
echo ========================================================
echo.
echo  1. Calisma dizinine gidiliyor...
cd /d "%~dp0"
echo.

echo  2. Python sunucusu baslatiliyor...
echo  [BILGI] Tarayici otomatik olarak acilacak.
echo  [BILGI] Programi kapatmak icin bu pencereyi kapatabilirsiniz.
echo.
echo ========================================================
echo.

python app.py

echo.
echo ========================================================
echo  BIR HATA OLUSTU VE PROGRAM KAPANDI!
echo  Lutfen hata mesajini kontrol edin.
echo ========================================================
echo.
pause
