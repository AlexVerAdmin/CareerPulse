import customtkinter as ctk
import os
import webbrowser
from utils.translations import TRANSLATIONS
from gui.gui_utils import add_context_menu

class SettingsTab(ctk.CTkScrollableFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self._app = master  # Store reference to main app

        self.label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=24, weight="bold"))
        self.label.grid(row=0, column=0, padx=20, pady=20, sticky="w")

        self.api_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=14, weight="bold"))
        self.api_label.grid(row=1, column=0, padx=20, pady=(10, 5), sticky="w")

        # Adzuna App ID
        self.adzuna_id_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.adzuna_id_frame.grid(row=2, column=0, padx=20, pady=5, sticky="w")
        
        self.app_id_entry = ctk.CTkEntry(self.adzuna_id_frame, placeholder_text="ADZUNA_APP_ID", width=300)
        self.app_id_entry.pack(side="left")
        add_context_menu(self.app_id_entry)
        
        self.adz_reg_btn = ctk.CTkButton(self.adzuna_id_frame, text="Get Key", width=100, 
                                        fg_color="transparent", hover_color="#eeeeee", text_color="#1f6aa5",
                                        command=lambda: webbrowser.open("https://developer.adzuna.com/"))
        self.adz_reg_btn.pack(side="left", padx=10)

        # Adzuna App Key
        self.app_key_entry = ctk.CTkEntry(self, placeholder_text="ADZUNA_APP_KEY", width=300, show="*")
        self.app_key_entry.grid(row=3, column=0, padx=20, pady=5, sticky="w")
        add_context_menu(self.app_key_entry)

        self.lang_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=14))
        self.lang_label.grid(row=4, column=0, padx=20, pady=(10, 5), sticky="w")

        self.lang_menu = ctk.CTkOptionMenu(self, values=["UA", "DE", "EN", "RU"], command=self.on_change_lang)
        self.lang_menu.grid(row=5, column=0, padx=20, pady=5, sticky="w")
        self.lang_menu.set("UA") # Default UA

        self.limit_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=14))
        self.limit_label.grid(row=6, column=0, padx=20, pady=(10, 5), sticky="w")

        self.limit_entry = ctk.CTkEntry(self, placeholder_text="e.g. 50", width=100)
        self.limit_entry.grid(row=7, column=0, padx=20, pady=5, sticky="w")
        add_context_menu(self.limit_entry)

        self.save_btn = ctk.CTkButton(self, text="", command=self.on_save)
        self.save_btn.grid(row=20, column=0, padx=20, pady=20, sticky="w")

        # --- DeepL Settings ---
        self.deepl_label = ctk.CTkLabel(self, text="DeepL Settings", font=ctk.CTkFont(size=14, weight="bold"))
        self.deepl_label.grid(row=9, column=0, padx=20, pady=(20, 5), sticky="w")

        self.deepl_id_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.deepl_id_frame.grid(row=10, column=0, padx=20, pady=5, sticky="w")

        self.deepl_key_entry = ctk.CTkEntry(self.deepl_id_frame, placeholder_text="DEEPL_AUTH_KEY", width=300, show="*")
        self.deepl_key_entry.pack(side="left")
        add_context_menu(self.deepl_key_entry)
        
        self.deepl_reg_btn = ctk.CTkButton(self.deepl_id_frame, text="Get Key", width=100,
                                         fg_color="transparent", hover_color="#eeeeee", text_color="#1f6aa5",
                                         command=lambda: webbrowser.open("https://www.deepl.com/pro-api"))
        self.deepl_reg_btn.pack(side="left", padx=10)

        # Credits/Limits
        self.limits_label = ctk.CTkLabel(self, text="API Usage Limits", font=ctk.CTkFont(size=14, weight="bold"))
        self.limits_label.grid(row=11, column=0, padx=20, pady=(10, 5), sticky="w")

        # Adzuna row
        self.adz_lbl = ctk.CTkLabel(self, text="Adzuna (hits):")
        self.adz_lbl.grid(row=12, column=0, padx=20, pady=(10, 0), sticky="w")
        
        self.adz_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.adz_frame.grid(row=13, column=0, padx=20, pady=0, sticky="w")
        
        self.adz_day_desc = ctk.CTkLabel(self.adz_frame, text="Day:", font=ctk.CTkFont(size=10))
        self.adz_day_desc.pack(side="left")
        self.adzuna_daily_entry = ctk.CTkEntry(self.adz_frame, placeholder_text="Daily", width=80)
        self.adzuna_daily_entry.pack(side="left", padx=(5, 10))
        add_context_menu(self.adzuna_daily_entry)
        
        self.adz_month_desc = ctk.CTkLabel(self.adz_frame, text="Month:", font=ctk.CTkFont(size=10))
        self.adz_month_desc.pack(side="left")
        self.adzuna_monthly_entry = ctk.CTkEntry(self.adz_frame, placeholder_text="Monthly", width=80)
        self.adzuna_monthly_entry.pack(side="left", padx=(5, 0))
        add_context_menu(self.adzuna_monthly_entry)

        # DeepL row
        self.deep_lbl = ctk.CTkLabel(self, text="DeepL (chars):")
        self.deep_lbl.grid(row=14, column=0, padx=20, pady=(10, 0), sticky="w")
        
        self.deep_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.deep_frame.grid(row=15, column=0, padx=20, pady=0, sticky="w")
        
        self.deep_day_desc = ctk.CTkLabel(self.deep_frame, text="Day:", font=ctk.CTkFont(size=10))
        self.deep_day_desc.pack(side="left")
        self.deepl_daily_entry = ctk.CTkEntry(self.deep_frame, placeholder_text="Daily", width=80)
        self.deepl_daily_entry.pack(side="left", padx=(5, 10))
        add_context_menu(self.deepl_daily_entry)
        
        self.deep_month_desc = ctk.CTkLabel(self.deep_frame, text="Month:", font=ctk.CTkFont(size=10))
        self.deep_month_desc.pack(side="left")
        self.deepl_monthly_entry = ctk.CTkEntry(self.deep_frame, placeholder_text="Monthly", width=80)
        self.deepl_monthly_entry.pack(side="left", padx=(5, 0))
        add_context_menu(self.deepl_monthly_entry)

        # Load existing data
        app_settings = self._app.config_manager.get_app_settings()
        self.limit_entry.insert(0, str(app_settings.get("session_limit", "100")))
        
        self.app_id_entry.insert(0, os.getenv("ADZUNA_APP_ID", ""))
        self.app_key_entry.insert(0, os.getenv("ADZUNA_APP_KEY", ""))
        self.deepl_key_entry.insert(0, os.getenv("DEEPL_AUTH_KEY", ""))
        
        self.adzuna_daily_entry.insert(0, str(app_settings.get("adzuna_daily_limit", "250")))
        self.adzuna_monthly_entry.insert(0, str(app_settings.get("adzuna_monthly_limit", "2500")))
        self.deepl_daily_entry.insert(0, str(app_settings.get("deepl_daily_limit", "50000")))
        self.deepl_monthly_entry.insert(0, str(app_settings.get("deepl_monthly_limit", "500000")))

    def update_language(self, lang):
        texts = TRANSLATIONS[lang]
        self.label.configure(text=texts["settings"])
        self.api_label.configure(text=texts["api_keys"])
        self.adz_reg_btn.configure(text=texts["get_key"])
        self.deepl_reg_btn.configure(text=texts["get_key"])
        self.deepl_label.configure(text=texts["deepl_key"])
        self.limits_label.configure(text=texts["api_limits"])
        self.adz_lbl.configure(text=texts["adzuna_limits"])
        self.deep_lbl.configure(text=texts["deepl_limits"])
        
        self.adz_day_desc.configure(text=texts["day"] + ":")
        self.adz_month_desc.configure(text=texts["month"] + ":")
        self.deep_day_desc.configure(text=texts["day"] + ":")
        self.deep_month_desc.configure(text=texts["month"] + ":")
        
        self.lang_label.configure(text=texts["interface_lang"])
        self.limit_label.configure(text=texts["session_limit"])
        self.save_btn.configure(text=texts["save_settings"])
        # Update dropdown choice to current language
        self.lang_menu.set(lang)

    def on_change_lang(self, lang):
        # Call the update method on the main app window
        self._app.update_language(lang)

    def on_save(self):
        # Save env variables
        os.environ["ADZUNA_APP_ID"] = self.app_id_entry.get()
        os.environ["ADZUNA_APP_KEY"] = self.app_key_entry.get()
        os.environ["DEEPL_AUTH_KEY"] = self.deepl_key_entry.get()
        
        # We should also save to .env file for persistence
        try:
            with open(".env", "w") as f:
                f.write(f"ADZUNA_APP_ID={self.app_id_entry.get()}\n")
                f.write(f"ADZUNA_APP_KEY={self.app_key_entry.get()}\n")
                f.write(f"DEEPL_AUTH_KEY={self.deepl_key_entry.get()}\n")
        except: pass

        # Save limit and other global app settings
        new_limit = self.limit_entry.get()
        
        self._app.config_manager.save_app_settings({
            "session_limit": new_limit,
            "adzuna_daily_limit": self.adzuna_daily_entry.get(),
            "adzuna_monthly_limit": self.adzuna_monthly_entry.get(),
            "deepl_daily_limit": self.deepl_daily_entry.get(),
            "deepl_monthly_limit": self.deepl_monthly_entry.get()
        })
        
        lang = self._app.lang
        self.label.configure(text=TRANSLATIONS[lang]["settings_saved"])
