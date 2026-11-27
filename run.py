import uvicorn
import webbrowser
import threading
import time

def open_browser():
    time.sleep(1.2)
    webbrowser.open("http://127.0.0.1:8000")

if __name__ == "__main__":
    print("\n=======================================================")
    print("  🚀 Запуск MockupHub (Учебный проект для Волкова А.И.)")
    print("  📍 Локальный адрес: http://127.0.0.1:8000")
    print("  📚 Студент: Яцив Марк (группа 1-МГ-2)")
    print("=======================================================\n")
    
    # Auto-open browser
    threading.Thread(target=open_browser, daemon=True).start()
    
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
