@echo off
title Video AI - Otomatik Kurulum Sihirbazi
color 0B

echo.
echo ========================================================
echo   VIDEO AI OTO-PILOT - KURULUM SIHIRBAZI
echo ========================================================
echo.
echo  Bu islem gerekli tum kutuphaneleri indirecek ve
echo  programi calismaya hazir hale getirecektir.
echo.
echo  Baslamak icin bir tusa basin...
pause >nul

echo.
echo  [1/4] Python kontrol ediliyor...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  [HATA] Python bu bilgisayarda yuklu degil veya bulunamadi!
    echo  Lutfen Python'u indirip kurun (kurarken "Add to PATH" secenegini isaretleyin).
    echo.
    echo  Python indirme sayfasi aciliyor...
    timeout /t 3 >nul
    start https://www.python.org/downloads/
    pause
    exit
)
echo  [OK] Python bulundu.

echo.
echo  [2/4] Gerekli kutuphaneler yukleniyor...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo  [HATA] Kutuphaneler yuklenirken hata olustu.
    pause
    exit
)
echo  [OK] Kutuphaneler hazir.

echo.
echo  [3/4] Klasorler hazirlaniyor...
if not exist "output" mkdir output
if not exist "temp" mkdir temp
echo  [OK] Klasorler kontrol edildi.

echo.
echo  [4/4] Ayar dosyalari kontrol ediliyor...
if not exist ".env" (
    echo  [UYARI] .env dosyasi bulunamadi. Yeni olusturuluyor...
    (
    echo OPENROUTER_API_KEY=buraya_yazilacak
    echo OPENAI_API_KEY=buraya_yazilacak
    echo PEXELS_API_KEY=buraya_yazilacak
    ) > .env
    echo  [OK] .env dosyasi olusturuldu. Lutfen icine API keylerinizi girin!
    notepad .env
) else (
    echo  [OK] .env dosyasi zaten var.
)

echo.
echo ========================================================
echo   KURULUM BASARIYLA TAMAMLANDI!
echo ========================================================
echo.
echo  Artik "VideoAI_Baslat.bat" dosyasina tiklayarak
echo  programi kullanabilirsiniz.
echo.
pause
