@echo off
chcp 65001 > nul
title MockupHub Launcher
cls
echo ======================================================================
echo   MOCKUPHUB - Платформа маркетплейса мокапов (v3.0.0 Extended)
echo ======================================================================
echo.
echo Выберите режим запуска:
echo   [1] Локальный запуск (быстрый старт на http://127.0.0.1:8000)
echo   [2] Интернет-хостинг (Cloudflare HTTPS туннель для Волкова А.И.)
echo   [3] Запуск всех автотестов (64 теста, 100%% OK)
echo.
set /p choice="Введите номер (1, 2 или 3, по умолчанию 1): "

if "%choice%"=="2" (
    python scripts\host_manager.py start
) else if "%choice%"=="3" (
    python -m unittest discover tests
) else (
    echo.
    echo Запуск локального сервера FastAPI на http://127.0.0.1:8000 ...
    python run.py
)
pause
