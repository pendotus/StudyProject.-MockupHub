@echo off
chcp 65001 > nul
title MockupHub - Cloudflare Secure Internet Hosting
cls
echo ======================================================================
echo   MOCKUPHUB: Zapusk internet-hostinga (Cloudflare Secure Tunnel)
echo ======================================================================
echo.

python scripts\host_manager.py start

pause
