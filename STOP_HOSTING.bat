@echo off
chcp 65001 > nul
title MockupHub - Ostanovka internet-hostinga
cls
echo ======================================================================
echo   MOCKUPHUB: Ostanovka internet-hostinga i osvobozhdenie portov
echo ======================================================================
echo.

python scripts\host_manager.py stop

echo.
echo Nazhmite lyubuyu klavishu dlya zakrytiya...
pause > nul
