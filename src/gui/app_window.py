import customtkinter as ctk
import os
from gui.tabs.search_tab import SearchTab
from gui.tabs.dashboard_tab import DashboardTab
from gui.tabs.settings_tab import SettingsTab
from gui.tabs.kanban_tab import KanbanTab
from gui.tabs.help_tab import HelpTab
from utils.translations import TRANSLATIONS
from utils.config_manager import ConfigManager
from database import DatabaseManager
from tkinter import simpledialog
from gui.gui_utils import messagebox
from PIL import Image, ImageTk

class CareerPulseApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.db_manager = DatabaseManager()
        self.config_manager = ConfigManager()
        app_settings = self.config_manager.get_app_settings()
        
        self.lang = app_settings.get("language", "UA")
        self.title("🦉 CareerPulse - Student Career Manager")
        self.geometry("1200x800")

        # Set App Icon
        self._set_app_icon()

        ctk.set_appearance_mode(app_settings.get("appearance_mode", "System"))

        # Layout configuration
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # 1. Top Navigation (Tabs)
        self.navigation_frame = ctk.CTkFrame(self, height=60, corner_radius=0)
        self.navigation_frame.grid(row=0, column=0, sticky="ew")
        self.navigation_frame.grid_columnconfigure(4, weight=1)

        self.logo_label = ctk.CTkLabel(self.navigation_frame, text="🦉 CareerPulse", font=ctk.CTkFont(size=22, weight="bold"), text_color="#3498DB")
        self.logo_label.grid(row=0, column=0, padx=20, pady=10)

        # Tabs Styling
        self.tab_buttons = []
        
        self.search_button = ctk.CTkButton(self.navigation_frame, text="", 
                                         command=lambda: self.select_tab("search"), 
                                         width=140, height=40, corner_radius=8,
                                         fg_color="transparent", text_color=("gray20", "gray80"),
                                         hover_color=("gray85", "gray25"))
        self.search_button.grid(row=0, column=1, padx=5, pady=(20, 0))
        self.tab_buttons.append(self.search_button)

        self.kanban_button = ctk.CTkButton(self.navigation_frame, text="", 
                                         command=lambda: self.select_tab("kanban"), 
                                         width=140, height=40, corner_radius=8,
                                         fg_color="transparent", text_color=("gray20", "gray80"),
                                         hover_color=("gray85", "gray25"))
        self.kanban_button.grid(row=0, column=2, padx=5, pady=(20, 0))
        self.tab_buttons.append(self.kanban_button)

        self.dashboard_button = ctk.CTkButton(self.navigation_frame, text="", 
                                            command=lambda: self.select_tab("dashboard"), 
                                            width=140, height=40, corner_radius=8,
                                            fg_color="transparent", text_color=("gray20", "gray80"),
                                            hover_color=("gray85", "gray25"))
        self.dashboard_button.grid(row=0, column=3, padx=5, pady=(20, 0))
        self.tab_buttons.append(self.dashboard_button)

        self.settings_button = ctk.CTkButton(self.navigation_frame, text="", 
                                           command=lambda: self.select_tab("settings"), 
                                           width=140, height=40, corner_radius=8,
                                           fg_color="transparent", text_color=("gray20", "gray80"),
                                           hover_color=("gray85", "gray25"))
        self.settings_button.grid(row=0, column=4, padx=5, pady=(20, 0), sticky="w")
        self.tab_buttons.append(self.settings_button)

        self.help_button = ctk.CTkButton(self.navigation_frame, text="?", 
                                           command=lambda: self.select_tab("help"), 
                                           width=40, height=40, corner_radius=8,
                                           fg_color="transparent", text_color=("gray20", "gray80"),
                                           hover_color=("gray85", "gray25"))
        self.help_button.grid(row=0, column=5, padx=5, pady=(20, 0), sticky="w")
        self.tab_buttons.append(self.help_button)

        self.appearance_menu = ctk.CTkOptionMenu(self.navigation_frame, values=["System", "Light", "Dark"], command=self.change_appearance, width=100)
        self.appearance_menu.grid(row=0, column=6, padx=20, pady=10)
        self.appearance_menu.set(app_settings.get("appearance_mode", "System"))

        # 2. Profile Selection Bar
        self.profile_frame = ctk.CTkFrame(self, height=40, corner_radius=0, fg_color="transparent")
        self.profile_frame.grid(row=1, column=0, sticky="ew", padx=20, pady=(10, 0))
        
        self.prof_label = ctk.CTkLabel(self.profile_frame, text="Active Profile:", font=ctk.CTkFont(size=13, weight="bold"))
        self.prof_label.pack(side="left", padx=(0, 10))

        self.profiles = self.db_manager.get_profiles()
        self.profile_names = [p["name"] for p in self.profiles]
        
        self.profile_menu = ctk.CTkOptionMenu(self.profile_frame, values=self.profile_names, command=self.on_profile_change, width=200)
        self.profile_menu.pack(side="left", padx=5)

        # Profile buttons
        self.add_prof_btn = ctk.CTkButton(self.profile_frame, text="+ New", width=70, fg_color="#2ECC71", hover_color="#27AE60", command=self.add_profile)
        self.add_prof_btn.pack(side="left", padx=5)

        self.copy_prof_btn = ctk.CTkButton(self.profile_frame, text="⎘ Copy", width=70, command=self.copy_profile)
        self.copy_prof_btn.pack(side="left", padx=5)

        self.del_prof_btn = ctk.CTkButton(self.profile_frame, text="🗑 Delete", width=70, fg_color="#E74C3C", hover_color="#C0392B", command=self.delete_profile)
        self.del_prof_btn.pack(side="left", padx=5)

        # 3. Footer with Dev Info
        self.footer_frame = ctk.CTkFrame(self, height=20, fg_color="transparent")
        self.footer_frame.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 2))
        
        self.dev_label = ctk.CTkLabel(
            self.footer_frame, 
            text="🛠️ IT Career Hub | Developed by Oleksandr Veremeienko (130625-dam)   ", 
            font=ctk.CTkFont(size=10, slant="italic"), 
            text_color=("gray20", "gray70")
        )
        self.dev_label.pack(side="right")

        # Set initial profile
        active_id = self.config_manager.get_active_profile_id()
        current_prof = next((p for p in self.profiles if p["id"] == active_id), self.profiles[0])
        self.profile_menu.set(current_prof["name"])
        self.active_profile = current_prof

        # Content frames (Tabs)
        # Pass db_manager and config_manager to tabs
        self.search_tab = SearchTab(self, db_manager=self.db_manager)
        self.dashboard_tab = DashboardTab(self, db_manager=self.db_manager)
        self.kanban_tab = KanbanTab(self, db_manager=self.db_manager)
        self.settings_tab = SettingsTab(self)
        self.help_tab = HelpTab(self)

        self.tabs = {
            "search": self.search_tab,
            "kanban": self.kanban_tab,
            "dashboard": self.dashboard_tab,
            "settings": self.settings_tab,
            "help": self.help_tab
        }

        # Set initial profile for SearchTab
        self.search_tab.set_profile(self.active_profile)

        # Update language for all UI elements
        self.update_language(self.lang)

        # Initial tab
        self.select_tab("search")

    def _set_app_icon(self):
        """Sets the window icon using СоваБезФона.png with a slight delay to ensure Windows applies it."""
        def apply_icon():
            try:
                # Path relative to CareerPulse root
                icon_path = os.path.join(os.path.dirname(__file__), "..", "..", "СоваБезФона.png")
                if not os.path.exists(icon_path):
                    icon_path = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "СоваБезФона.png")
                
                if os.path.exists(icon_path):
                    img = Image.open(icon_path)
                    
                    # Ensure the image is in a format Tkinter likes and not too massive
                    img.thumbnail((256, 256), Image.Resampling.LANCZOS)
                    
                    # Using master=self is crucial when a splash screen existed
                    photo = ImageTk.PhotoImage(img, master=self)
                    
                    # Set icon for both the window and the taskbar
                    self.iconphoto(True, photo) # True applies it to all future windows too
                    self._icon_ref = photo # Persist reference
            except Exception as e:
                print(f"Delayed icon error: {e}")

        # Execute with a 200ms delay after window initialization
        self.after(200, apply_icon)

    def on_profile_change(self, name):
        prof = next((p for p in self.profiles if p["name"] == name), None)
        if prof:
            self.active_profile = prof
            self.config_manager.set_active_profile_id(prof["id"])
            # Refresh tabs
            self.search_tab.set_profile(prof)
            if self.kanban_tab.winfo_ismapped(): self.kanban_tab.load_data()
            if self.dashboard_tab.winfo_ismapped(): self.dashboard_tab.refresh_data()

    def add_profile(self):
        name = simpledialog.askstring("New Profile", "Enter profile name:")
        if name and name not in self.profile_names:
            new_id = self.db_manager.add_profile(name)
            if new_id:
                self.refresh_profiles(name)

    def copy_profile(self):
        new_name = simpledialog.askstring("Copy Profile", f"Enter name for copy of '{self.active_profile['name']}':")
        if new_name and new_name not in self.profile_names:
            new_id = self.db_manager.copy_profile(self.active_profile["id"], new_name)
            if new_id:
                self.refresh_profiles(new_name)

    def delete_profile(self):
        if len(self.profiles) <= 1:
            messagebox.showwarning("Delete Profile", "At least one profile must exist.")
            return
            
        confirm = messagebox.askyesno("Delete Profile", f"Are you sure you want to delete profile '{self.active_profile['name']}'?\nALL VACANCIES in this profile will be permanently deleted!")
        if confirm:
            self.db_manager.delete_profile(self.active_profile["id"])
            self.refresh_profiles()

    def refresh_profiles(self, select_name=None):
        self.profiles = self.db_manager.get_profiles()
        self.profile_names = [p["name"] for p in self.profiles]
        self.profile_menu.configure(values=self.profile_names)
        
        if select_name and select_name in self.profile_names:
            self.profile_menu.set(select_name)
            self.on_profile_change(select_name)
        else:
            first_name = self.profile_names[0]
            self.profile_menu.set(first_name)
            self.on_profile_change(first_name)

    def update_language(self, lang):
        self.lang = lang
        self.config_manager.save_app_settings({"language": lang})
        texts = TRANSLATIONS[lang]
        
        self.search_button.configure(text=texts["job_search"])
        self.dashboard_button.configure(text=texts["dashboard"])
        self.kanban_button.configure(text=texts["kanban"])
        self.settings_button.configure(text=texts["settings"])

        self.search_tab.update_language(lang)
        self.dashboard_tab.update_language(lang)
        self.kanban_tab.update_language(lang)
        self.settings_tab.update_language(lang)

    def select_tab(self, name):
        # Update tab visual selection
        for btn in self.tab_buttons:
            btn.configure(fg_color="transparent", text_color=("gray20", "gray80"))
            
        # Common behavior: forget all before grid
        self.search_tab.grid_forget()
        self.dashboard_tab.grid_forget()
        self.kanban_tab.grid_forget()
        self.settings_tab.grid_forget()
        self.help_tab.grid_forget()

        if name == "search":
            self.search_button.configure(fg_color=("gray82", "gray28"), text_color=("#3B8ED0", "#1F6AA5"))
            self.search_tab.grid(row=2, column=0, sticky="nsew", padx=20, pady=20)
        elif name == "dashboard":
            self.dashboard_button.configure(fg_color=("gray82", "gray28"), text_color=("#3B8ED0", "#1F6AA5"))
            self.dashboard_tab.grid(row=2, column=0, sticky="nsew", padx=20, pady=20)
            self.dashboard_tab.refresh_data() # Now uses _stale flag by default
        elif name == "kanban":
            self.kanban_button.configure(fg_color=("gray82", "gray28"), text_color=("#3B8ED0", "#1F6AA5"))
            self.kanban_tab.grid(row=2, column=0, sticky="nsew", padx=20, pady=20)
            self.kanban_tab.load_data() # Kanban could also use _stale flag eventually
        elif name == "settings":
            self.settings_button.configure(fg_color=("gray82", "gray28"), text_color=("#3B8ED0", "#1F6AA5"))
            self.settings_tab.grid(row=2, column=0, sticky="nsew", padx=20, pady=20)
        elif name == "help":
            self.help_tab.grid(row=2, column=0, sticky="nsew", padx=20, pady=20)

    def change_appearance(self, mode):
        ctk.set_appearance_mode(mode)
        self.config_manager.save_app_settings({"appearance_mode": mode})

if __name__ == "__main__":
    app = CareerPulseApp()
    app.mainloop()
