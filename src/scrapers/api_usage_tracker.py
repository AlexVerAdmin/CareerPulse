import json
import os
from datetime import datetime

class ApiUsageTracker:
    def __init__(self, file_path="data/api_usage.json", service="adzuna"):
        self.file_path = file_path
        self.service = service
        self._ensure_file_exists()

    def _ensure_file_exists(self):
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        if not os.path.exists(self.file_path):
            self._save_data({})

    def _load_data(self):
        try:
            with open(self.file_path, "r") as f:
                return json.load(f)
        except:
            return {}

    def _save_data(self, data):
        with open(self.file_path, "w") as f:
            json.dump(data, f, indent=4)

    def _get_service_data(self, all_data):
        default = {
            "minute_hits": 0, "daily_hits": 0, "weekly_hits": 0, "monthly_hits": 0,
            "last_minute": "", "last_day": "", "last_week": "", "last_month": ""
        }
        return all_data.get(self.service, default)

    def track_hit(self, count=1):
        all_data = self._load_data()
        data = self._get_service_data(all_data)
        now = datetime.now()
        
        current_minute = now.strftime("%Y-%m-%d %H:%M")
        today = now.strftime("%Y-%m-%d")
        current_week = now.strftime("%Y-%W") 
        current_month = now.strftime("%Y-%m")

        # Сбросы по интервалам
        if data.get("last_minute") != current_minute:
            data["minute_hits"] = 0
            data["last_minute"] = current_minute
            
        if data.get("last_day") != today:
            data["daily_hits"] = 0
            data["last_day"] = today

        if data.get("last_week") != current_week:
            data["weekly_hits"] = 0
            data["last_week"] = current_week

        if data.get("last_month") != current_month:
            data["monthly_hits"] = 0
            data["last_month"] = current_month

        data["minute_hits"] += count
        data["daily_hits"] += count
        data["weekly_hits"] += count
        data["monthly_hits"] += count
        
        all_data[self.service] = data
        self._save_data(all_data)
        return data

    def get_status(self):
        all_data = self._load_data()
        data = self._get_service_data(all_data)
        now = datetime.now()
        
        current_minute = now.strftime("%Y-%m-%d %H:%M")
        today = now.strftime("%Y-%m-%d")
        current_week = now.strftime("%Y-%W")
        current_month = now.strftime("%Y-%m")

        # Проверяем актуальность каждого счетчика
        res = {
            "minute": data["minute_hits"] if data.get("last_minute") == current_minute else 0,
            "daily": data["daily_hits"] if data.get("last_day") == today else 0,
            "weekly": data["weekly_hits"] if data.get("last_week") == current_week else 0,
            "monthly": data["monthly_hits"] if data.get("last_month") == current_month else 0
        }
        return res
