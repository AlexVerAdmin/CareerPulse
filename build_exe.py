import os
import sys
import subprocess

def build():
    print("--- CareerPulse Build System ---")
    
    # 1. Проверка/Установка PyInstaller
    try:
        import PyInstaller
    except ImportError:
        print("Installing PyInstaller...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])

    # 2. Формирование команды
    # --noconsole: не открывать терминал при запуске
    # --onefile: собрать всё в один .exe (удобно для передачи)
    # --add-data: копируем папку src и assets внутрь exe
    
    separator = ";" if sys.platform == "win32" else ":"
    
    cmd = [
        "pyinstaller",
        "--noconsole",
        "--onefile",
        f"--add-data=src{separator}src",
        f"--add-data=assets{separator}assets",
        f"--icon=assets/icon.ico",
        "--name=CareerPulse",
        "main.py"
    ]

    print(f"Running: {' '.join(cmd)}")
    subprocess.check_call(cmd)
    
    print("\n--- DONE! ---")
    print("Your .exe file is in the 'dist' folder.")

if __name__ == "__main__":
    build()
