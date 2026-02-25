import json
import os

class ConfigManager:
    def __init__(self, config_dir="data"):
        self.config_dir = config_dir
        self.config_path = os.path.join(config_dir, "scraping_settings.json")
        if not os.path.exists(self.config_dir):
            os.makedirs(self.config_dir)

    def save_settings(self, profile_name, settings):
        """Saves current settings for a specific profile (by name for backwards compatibility in JSON)."""
        all_configs = self.load_all()
        all_configs[profile_name] = settings
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(all_configs, f, indent=4, ensure_ascii=False)

    def save_app_settings(self, settings):
        """Saves global application settings."""
        all_configs = self.load_all()
        app_settings = all_configs.get("app_settings", {})
        app_settings.update(settings)
        all_configs["app_settings"] = app_settings
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(all_configs, f, indent=4, ensure_ascii=False)

    def get_app_settings(self):
        """Returns global application settings."""
        return self.load_all().get("app_settings", {})

    def load_all(self):
        """Loads all saved configurations from JSON."""
        if not os.path.exists(self.config_path):
            return {}
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}

    def get_settings(self, profile_name):
        """Gets settings for profile name or None if not found."""
        return self.load_all().get(profile_name)

    def get_active_profile_id(self):
        return self.get_app_settings().get("active_profile_id", 1)

    def set_active_profile_id(self, profile_id):
        self.save_app_settings({"active_profile_id": profile_id})
