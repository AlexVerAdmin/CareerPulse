import requests
import sys
import os
import json
import uuid
import platform
import tkinter.messagebox as messagebox
import webbrowser

CURRENT_VERSION = "1.0.0"
# Используй скрытую папку или имя, чтобы пользователь сразу не нашел
VERIFIED_FILE = os.path.join("data", ".app_license")
APP_STATE_FILE = os.path.join("data", "app_state.json")
DEBUG_VERIFIED_FILE = os.path.join("data", "debug_verified") # Для локального тестирования

CHECK_URL = "https://raw.githubusercontent.com/AlexVerAdmin/CareerPulse/main/app_status.json"
GITHUB_URL = "https://github.com/AlexVerAdmin/CareerPulse"

def get_machine_id():
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, platform.node() + platform.processor()))

def check_verification_status():
    """
    Возвращает: (is_verified, can_run, message, launches_left)
    """
    # Гарантируем наличие папки data
    if not os.path.exists("data"):
        os.makedirs("data")

    # 0. Проверка для режима разработчика (чтобы тестировать функции поиска без GitHub)
    if os.path.exists(DEBUG_VERIFIED_FILE):
        return True, True, "Debug Verified", 999

    # 1. Если файл лицензии уже есть - значит проверка была пройдена ранее
    if os.path.exists(VERIFIED_FILE):
        return True, True, "Verified", 999

    # 2. Если файла нет, проверяем онлайн (может это первый запуск после скачивания с GitHub?)
    try:
        headers = {'User-Agent': f'CareerPulse-{get_machine_id()}'}
        response = requests.get(CHECK_URL, headers=headers, timeout=3)
        
        if response.status_code == 200:
            # Если онлайн-проверка прошла (есть интернет и твой GitHub активен)
            # Создаем файл лицензии навсегда
            with open(VERIFIED_FILE, "w") as f:
                f.write(get_machine_id())
            return True, True, "Verified Online", 999
    except:
        pass # Нет интернета или GitHub недоступен

    # 3. Если всё еще не верифицированы, считаем запуски (Триал)
    state = {"unverified_launches": 0}
    if os.path.exists(APP_STATE_FILE):
        try:
            with open(APP_STATE_FILE, "r") as f:
                state = json.load(f)
        except: pass

    state["unverified_launches"] += 1
    
    with open(APP_STATE_FILE, "w") as f:
        json.dump(state, f)

    max_launches = 5
    launches_left = max_launches - state["unverified_launches"]

    if launches_left <= 0:
        return False, False, "Блокировка: Превышен лимит запусков без верификации.", 0
    
    return False, True, f"Неофициальная версия. Осталось запусков: {launches_left}", launches_left

def verify_authenticity():
    # Эта функция вызывается в main.py ПОД КОРНЕМ (перед загрузкой GUI)
    is_verified, can_run, msg, left = check_verification_status()
    
    if not can_run:
        messagebox.showerror("Ошибка доступа", 
            f"{msg}\n\nПожалуйста, скачайте официальную версию с GitHub:\n{GITHUB_URL}")
        # Принудительно открываем страницу GitHub перед закрытием
        webbrowser.open(GITHUB_URL)
        sys.exit()
    
    if not is_verified:
        messagebox.showwarning("Внимание", 
            f"{msg}\n\nВсе функции поиска и добавления вакансий будут заблокированы до верификации через интернет.")
    
    return is_verified
