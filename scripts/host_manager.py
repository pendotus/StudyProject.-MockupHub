"""
Оркестратор автоматического интернет-хостинга MockupHub через Cloudflare Tunnel
Использование:
  python scripts/host_manager.py start  (Запуск)
  python scripts/host_manager.py stop   (Остановка)
"""
import os
import sys
import re
import json
import time
import socket
import threading
import subprocess
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BIN_DIR = BASE_DIR / "scripts" / "bin"
CLOUDFLARED_EXE = BIN_DIR / "cloudflared.exe"
PID_FILE = BASE_DIR / "scripts" / ".running_pids.json"
URL_FILE = BASE_DIR / "PUBLIC_URL.txt"
LOG_FILE = BASE_DIR / "scripts" / "cloudflared.log"

CLOUDFLARED_DOWNLOAD_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"

def get_local_ip():
    """Получить локальный IP-адрес машины в домашней Wi-Fi/LAN сети."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def check_vpn_clash_conflict():
    """Проверяет, запущен ли Clash/Mihomo с TUN-режимом (198.18.x.x)."""
    try:
        if sys.platform == "win32":
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Process -Name 'mihomo', 'clash*', 'Koala Clash' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty ProcessName"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if res.stdout.strip():
                return True
    except Exception:
        pass
    return False

def ensure_cloudflared():
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    if not CLOUDFLARED_EXE.exists():
        print("⬇️  Скачивание официальной утилиты Cloudflare Tunnel (cloudflared.exe)...")
        try:
            urllib.request.urlretrieve(CLOUDFLARED_DOWNLOAD_URL, CLOUDFLARED_EXE)
            print("✅ cloudflared.exe успешно загружен!")
        except Exception as e:
            print(f"❌ Ошибка скачивания cloudflared: {e}")
            sys.exit(1)

def stop_services():
    print("\n🛑 Остановка интернет-хостинга MockupHub...")
    killed_any = False
    if PID_FILE.exists():
        try:
            with open(PID_FILE, "r") as f:
                pids = json.load(f)
            for name, pid in pids.items():
                print(f"  Завершение процесса {name} (PID: {pid})...")
                if sys.platform == "win32":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
                else:
                    try:
                        os.kill(pid, 9)
                    except OSError:
                        pass
            PID_FILE.unlink(missing_ok=True)
            killed_any = True
        except Exception as e:
            print(f"⚠️  Ошибка при остановке сохраненных PID: {e}")

    # Дополнительная зачистка на Windows по имени процессов
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/IM", "cloudflared.exe"], capture_output=True)
        # Убиваем только uvicorn/python, запущенный на порту 8000
        try:
            ps_kill = (
                "Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | "
                "Select-Object -ExpandProperty OwningProcess -Unique | "
                "ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_kill], capture_output=True)
        except Exception:
            pass

    print("✅ Все службы (Uvicorn и Cloudflare Tunnel) полностью остановлены, порт 8000 свободен!\n")

def start_services():
    stop_services() # Очищаем любые повисшие процессы
    ensure_cloudflared()

    print("\n" + "="*70)
    print("  🚀 ЗАПУСК ИНТЕРНЕТ-ХОСТИНГА MOCKUPHUB")
    print("="*70 + "\n")

    has_clash = check_vpn_clash_conflict()
    if has_clash:
        print("⚠️  [ВНИМАНИЕ] Обнаружен работающий прокси/VPN (Koala Clash / Mihomo).")
        print("   Если в нем включен 'TUN Mode', Cloudflare Tunnel может выдать Error 1033.")
        print("   Рекомендация: в трее Windows переключите Koala Clash в режим 'Direct' (Прямое) или выключите 'TUN Mode'.\n")

    # 1. Запуск FastAPI бэкенда на 0.0.0.0:8000
    local_lan_ip = get_local_ip()
    print(f"1️⃣  Запуск бэкенда FastAPI (0.0.0.0:8000)...")
    server_cmd = [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
    server_proc = subprocess.Popen(
        server_cmd,
        cwd=str(BASE_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    # Даем серверу 2 секунды на привязку сокета
    time.sleep(2)

    # 2. Запуск Cloudflare Tunnel с протоколом http2
    # --protocol http2 стабильнее в РФ, так как QUIC (UDP) часто режется провайдерами
    print("2️⃣  Поднятие защищенного HTTPS-туннеля Cloudflare...")
    tunnel_cmd = [
        str(CLOUDFLARED_EXE),
        "tunnel",
        "--protocol", "http2",
        "--url", "http://127.0.0.1:8000"
    ]

    tunnel_proc = subprocess.Popen(
        tunnel_cmd,
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        encoding="utf-8",
        errors="replace"
    )

    # Сохраняем PIDs
    with open(PID_FILE, "w") as f:
        json.dump({"uvicorn": server_proc.pid, "cloudflared": tunnel_proc.pid}, f)

    # 3. Фоновый поток для постоянного вычитывания логов (защита от переполнения буфера pipe в Windows!)
    public_url = None
    url_pattern = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
    url_event = threading.Event()

    def stream_reader():
        nonlocal public_url
        with open(LOG_FILE, "w", encoding="utf-8") as log_f:
            for line in iter(tunnel_proc.stdout.readline, ''):
                log_f.write(line)
                log_f.flush()
                if not public_url:
                    match = url_pattern.search(line)
                    if match:
                        public_url = match.group(0)
                        url_event.set()

    reader_thread = threading.Thread(target=stream_reader, daemon=True)
    reader_thread.start()

    # Ждем появление URL до 30 секунд
    got_url = url_event.wait(timeout=30)

    if got_url and public_url:
        with open(URL_FILE, "w", encoding="utf-8") as f:
            f.write(public_url + "\n")

        print("\n" + "★"*72)
        print("  🎉 САЙТ УСПЕШНО ОПУБЛИКОВАН В СЕТИ!")
        print("★"*72)
        print(f"\n  🌐 ГЛОБАЛЬНЫЙ ИНТЕРНЕТ-АДРЕС (HTTPS):")
        print(f"     👉 {public_url}")
        print(f"\n  🏠 ЛОКАЛЬНЫЙ АДРЕС В ВАШЕЙ ДОМАШНЕЙ WI-FI СЕТИ:")
        print(f"     👉 http://{local_lan_ip}:8000 (открывается с любого смартфона/ПК в том же Wi-Fi)")
        print(f"     👉 http://localhost:8000 (на этом компьютере)")
        print("\n" + "—"*72)
        print(f"📄 Адрес также сохранен в файл: PUBLIC_URL.txt")
        print("💡 Если по глобальной ссылке отображается 'Error 1033':")
        print("   1. Выключите 'TUN Mode' в Koala Clash или переключите в 'Direct'.")
        print("   2. Либо откройте сайт прямо в локальной сети: http://" + local_lan_ip + ":8000")
        print("\n⚠️  Чтобы остановить сайт, запустите STOP_HOSTING.bat или нажмите Ctrl+C.\n")

        try:
            while True:
                time.sleep(1)
                # Проверяем, не умер ли внезапно процесс
                if server_proc.poll() is not None or tunnel_proc.poll() is not None:
                    print("⚠️  Один из процессов завершил работу.")
                    break
        except KeyboardInterrupt:
            pass
        finally:
            stop_services()
    else:
        print("❌ Не удалось получить публичный URL за 30 секунд.")
        print("   Подробный лог сохранен в: scripts/cloudflared.log")
        stop_services()

if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "start"
    if action == "stop":
        stop_services()
    else:
        start_services()
