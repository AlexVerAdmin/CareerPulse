import customtkinter as ctk
from utils.translations import TRANSLATIONS
from utils.defaults import SPECIALTY_DEFAULTS, ALL_SOURCES, ALL_COUNTRIES, ALL_REMOTE_OPTIONS, ALL_CITIES
from utils.config_manager import ConfigManager
from gui.components.multi_select import MultiSelect
from tkinter import messagebox, filedialog, Menu
import tkinter as tk
import threading
import time
import webbrowser
import os
from datetime import datetime
from data_utils import fix_mojibake, simplify_title, normalize_location, get_job_signature
from scrapers.adzuna import AdzunaScraper
from scrapers.arbeitsagentur import ArbeitsagenturScraper
from skill_extractor import SkillExtractor
from gui.gui_utils import add_context_menu, make_label_copyable

class SearchTab(ctk.CTkFrame):
    def __init__(self, master, db_manager, **kwargs):
        super().__init__(master, **kwargs)
        self.db_manager = db_manager
        self.settings_modified = False
        self.config_manager = ConfigManager()
        self.is_running = False
        self.found_vacancies = []
        self.active_profile = None

        self.label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=24, weight="bold"))
        self.label.grid(row=0, column=0, columnspan=2, padx=20, pady=10, sticky="w")

        # Main horizontal layout: Left settings, Right results
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.grid(row=1, column=0, columnspan=2, padx=20, pady=10, sticky="nsew")
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Settings scroll area (on the left)
        self.settings_scroll = ctk.CTkScrollableFrame(self.main_container, width=220)
        self.settings_scroll.pack(side="left", fill="both", expand=False, padx=(0, 10))

        self.settings_label = ctk.CTkLabel(self.settings_scroll, text="Search Settings", font=ctk.CTkFont(size=16, weight="bold"))
        self.settings_label.pack(pady=(10, 5))

        # --- Template Selection ---
        self.tpl_label = ctk.CTkLabel(self.settings_scroll, text="Load Template:", font=ctk.CTkFont(size=12, slant="italic"))
        self.tpl_label.pack(pady=0)
        
        tpl_options = ["None"] + list(SPECIALTY_DEFAULTS.keys())
        self.template_menu = ctk.CTkOptionMenu(self.settings_scroll, values=tpl_options, command=self.apply_template_ui, height=22, font=ctk.CTkFont(size=11))
        self.template_menu.pack(pady=(2, 10))
        self.template_menu.set("None")

        # 8 MultiSelect components
        self.ms_roles = MultiSelect(self.settings_scroll, "Target Roles")
        self.ms_roles.pack(fill="x", pady=5)
        
        self.ms_levels = MultiSelect(self.settings_scroll, "Experience Levels")
        self.ms_levels.pack(fill="x", pady=5)

        self.ms_sources = MultiSelect(self.settings_scroll, "Job Portals", suggested_items=ALL_SOURCES)
        self.ms_sources.pack(fill="x", pady=5)

        self.ms_countries = MultiSelect(self.settings_scroll, "Countries", suggested_items=ALL_COUNTRIES)
        self.ms_countries.pack(fill="x", pady=5)

        self.ms_cities = MultiSelect(self.settings_scroll, "Cities", suggested_items=ALL_CITIES)
        self.ms_cities.pack(fill="x", pady=5)

        self.ms_remote = MultiSelect(self.settings_scroll, "Remote Options", suggested_items=ALL_REMOTE_OPTIONS)
        self.ms_remote.pack(fill="x", pady=5)

        self.ms_exclude = MultiSelect(self.settings_scroll, "Exclude Keywords")
        self.ms_exclude.pack(fill="x", pady=5)

        self.ms_confirm = MultiSelect(self.settings_scroll, "Confirm Keywords")
        self.ms_confirm.pack(fill="x", pady=5)

        # Connect change detection
        for ms in [self.ms_roles, self.ms_levels, self.ms_sources, self.ms_countries, 
                   self.ms_cities, self.ms_remote, self.ms_exclude, self.ms_confirm]:
            ms.configured_callback = self.mark_modified

        # Right side: Results & Log & Details
        self.right_container = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.right_container.pack(side="right", fill="both", expand=True)

        # 1. List View
        self.list_view = ctk.CTkFrame(self.right_container, fg_color="transparent")
        self.list_view.pack(fill="both", expand=True)

        self.control_bar = ctk.CTkFrame(self.list_view, fg_color="transparent")
        self.control_bar.pack(fill="x", pady=(0, 10))

        self.search_btn = ctk.CTkButton(self.control_bar, text="", height=50, 
                                       font=ctk.CTkFont(size=16, weight="bold"),
                                       command=self.toggle_scraping)
        self.search_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))

        self.add_url_btn = ctk.CTkButton(self.control_bar, text="🔗", height=50,
                                        font=ctk.CTkFont(size=14),
                                        command=self.show_add_url_dialog)
        self.add_url_btn.pack(side="left", padx=(5, 0))

        self.progress_bar = ctk.CTkProgressBar(self.list_view)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", pady=(0, 5))

        self.status_label = ctk.CTkLabel(self.list_view, text="", font=ctk.CTkFont(size=11, slant="italic"), text_color="gray")
        self.status_label.pack(fill="x", pady=(0, 5))

        self.vacancies_frame = ctk.CTkScrollableFrame(self.list_view)
        self.vacancies_frame.pack(fill="both", expand=True)

        # 2. Detail View (Initially hidden)
        self.detail_view = ctk.CTkFrame(self.right_container, fg_color="transparent")
        # detail_view hidden initially by not calling pack()

        self.detail_header = ctk.CTkFrame(self.detail_view, fg_color="transparent")
        self.detail_header.pack(fill="x", pady=(0, 10))

        self.back_btn = ctk.CTkButton(self.detail_header, text="Back", width=80, command=self.show_list)
        self.back_btn.pack(side="left", padx=(0, 10))

        self.vacancy_title_label = ctk.CTkLabel(self.detail_header, text="", font=ctk.CTkFont(size=18, weight="bold"))
        self.vacancy_title_label.pack(side="left")

        self.detail_actions = ctk.CTkFrame(self.detail_view, fg_color="transparent")
        self.detail_actions.pack(fill="x", pady=(0, 5))

        self.visit_btn = ctk.CTkButton(self.detail_actions, text="Visit Website", fg_color="green", hover_color="darkgreen", command=self.open_url)
        self.visit_btn.pack(side="left", padx=(0, 10))

        self.fetch_desc_btn = ctk.CTkButton(self.detail_actions, text="Fetch Description", fg_color="#FF9800", hover_color="#F57C00", command=self.fetch_desc)
        self.fetch_desc_btn.pack(side="left", padx=(0, 10))

        self.translate_btn = ctk.CTkButton(self.detail_actions, text="Translate", command=self.translate_desc)
        self.translate_btn.pack(side="left", padx=(0, 10))

        self.extract_skills_btn = ctk.CTkButton(self.detail_actions, text="Find Skills", fg_color="#607D8B", hover_color="#455A64", command=self.analyze_skills_local)
        self.extract_skills_btn.pack(side="left")

        # --- NEW: Scrollable Content Container ---
        self.detail_scroll = ctk.CTkScrollableFrame(self.detail_view, fg_color="transparent")
        self.detail_scroll.pack(fill="both", expand=True, pady=5)

        # --- REFINED: Vacancy Metadata Editor Section ---
        self.meta_editor = ctk.CTkFrame(self.detail_scroll, fg_color=("#EAEAEA", "#2B2B2B"))
        self.meta_editor.pack(fill="x", pady=10, padx=5)

        # 1. First row: ID and Date
        self.row1 = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row1.pack(fill="x", pady=5, padx=10)
        
        self.id_label = ctk.CTkLabel(self.row1, text="System ID: #N/A", font=ctk.CTkFont(size=11, weight="bold"))
        self.id_label.pack(side="left")
        
        self.created_label = ctk.CTkLabel(self.row1, text="Found on: N/A", font=ctk.CTkFont(size=11), text_color="gray")
        self.created_label.pack(side="right")

        # 2. Company row
        self.row2 = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row2.pack(fill="x", pady=2, padx=10)
        self.lbl_company = ctk.CTkLabel(self.row2, text="Company:", width=80, anchor="w")
        self.lbl_company.pack(side="left")
        self.company_entry = ctk.CTkEntry(self.row2, height=28)
        self.company_entry.pack(side="left", fill="x", expand=True)

        # 3. Location row
        self.row3 = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row3.pack(fill="x", pady=2, padx=10)
        self.lbl_location = ctk.CTkLabel(self.row3, text="Location:", width=80, anchor="w")
        self.lbl_location.pack(side="left")
        self.location_entry = ctk.CTkEntry(self.row3, height=28)
        self.location_entry.pack(side="left", fill="x", expand=True)

        # 4. Salary range row
        self.row4 = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row4.pack(fill="x", pady=2, padx=10)
        self.lbl_salary_min = ctk.CTkLabel(self.row4, text="Salary (Min):", width=80, anchor="w")
        self.lbl_salary_min.pack(side="left")
        self.salary_min_entry = ctk.CTkEntry(self.row4, width=80, height=28)
        self.salary_min_entry.pack(side="left", padx=(0, 20))
        
        self.lbl_salary_max = ctk.CTkLabel(self.row4, text="Salary (Max):", width=80, anchor="w")
        self.lbl_salary_max.pack(side="left")
        self.salary_max_entry = ctk.CTkEntry(self.row4, width=80, height=28)
        self.salary_max_entry.pack(side="left")

        # 4b. Skills row (New)
        self.row4b = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row4b.pack(fill="x", pady=2, padx=10)
        self.lbl_skills = ctk.CTkLabel(self.row4b, text="Skills:", width=80, anchor="w")
        self.lbl_skills.pack(side="left")
        self.skills_entry = ctk.CTkEntry(self.row4b, height=28, placeholder_text="Keywords, separated by comma...")
        self.skills_entry.pack(side="left", fill="x", expand=True)

        # Apply Context Menu to all inputs (including description)
        for widget in [self.company_entry, self.location_entry, self.salary_min_entry, self.salary_max_entry, self.skills_entry]:
            add_context_menu(widget)

        # 5. Global metadata save button
        self.save_meta_btn = ctk.CTkButton(self.meta_editor, text="Save Information Changes", 
                                        fg_color="#4CAF50", hover_color="#388E3C",
                                        command=self.save_all_meta)
        self.save_meta_btn.pack(fill="x", pady=10, padx=10)

        # Kanban/Application Section
        self.app_frame = ctk.CTkFrame(self.detail_scroll)
        self.app_frame.pack(fill="x", pady=10, padx=5)

        self.resume_label = ctk.CTkLabel(self.app_frame, text="Resume File:")
        self.resume_label.grid(row=0, column=0, padx=10, pady=5, sticky="w")
        self.resume_path_label = ctk.CTkLabel(self.app_frame, text="None", text_color="gray")
        self.resume_path_label.grid(row=0, column=1, padx=10, pady=5, sticky="w")
        self.resume_btn = ctk.CTkButton(self.app_frame, text="Select...", width=100, command=lambda: self.select_file("resume"))
        self.resume_btn.grid(row=0, column=2, padx=10, pady=5)

        self.req_label = ctk.CTkLabel(self.app_frame, text="Request File:")
        self.req_label.grid(row=1, column=0, padx=10, pady=5, sticky="w")
        self.req_path_label = ctk.CTkLabel(self.app_frame, text="None", text_color="gray")
        self.req_path_label.grid(row=1, column=1, padx=10, pady=5, sticky="w")
        self.req_btn = ctk.CTkButton(self.app_frame, text="Select...", width=100, command=lambda: self.select_file("request"))
        self.req_btn.grid(row=1, column=2, padx=10, pady=5)

        self.apply_btn = ctk.CTkButton(self.app_frame, text="Mark as Applied", fg_color="blue", command=self.save_as_applied)
        self.apply_btn.grid(row=2, column=0, columnspan=3, padx=10, pady=10, sticky="ew")

        # Description text setup inside scroll, but with its own height control
        self.desc_header_frame = ctk.CTkFrame(self.detail_scroll, fg_color="transparent")
        self.desc_header_frame.pack(fill="x", padx=10, pady=(10, 0))

        self.desc_label = ctk.CTkLabel(self.desc_header_frame, text="Description", font=ctk.CTkFont(size=14, weight="bold"))
        self.desc_label.pack(side="left")

        self.save_desc_btn = ctk.CTkButton(self.desc_header_frame, text="Save Description", 
                                         width=120, height=24, font=ctk.CTkFont(size=11),
                                         fg_color="#4CAF50", hover_color="#388E3C",
                                         command=self.save_description_edit)
        self.save_desc_btn.pack(side="right")

        self.detail_text = ctk.CTkTextbox(self.detail_scroll, font=ctk.CTkFont(size=13), height=500)
        self.detail_text.pack(fill="both", expand=True, padx=5, pady=5)
        add_context_menu(self.detail_text)

        # Allow ID and Date to be copied with a separate handler
        make_label_copyable(self.id_label)
        make_label_copyable(self.created_label)

    def set_profile(self, profile):
        self.active_profile = profile
        self.restore_previous_results()
        self.load_profile_settings()

    def restore_previous_results(self):
        """Loads and displays search results from the unified SQLite database."""
        for child in self.vacancies_frame.winfo_children():
            child.destroy()
        
        if not self.active_profile: 
            self.known_signatures = set()
            return
            
        df = self.db_manager.get_vacancies(profile_id=self.active_profile["id"], status_list=["search_result"])
        self.found_vacancies = df.to_dict('records')
        self.known_signatures = set(v['signature'] for v in self.found_vacancies)
        for vacancy in self.found_vacancies:
            self.add_vacancy_card(vacancy)

    def mark_modified(self):
        self.settings_modified = True
        self.save_current_settings()

    def load_profile_settings(self):
        if not self.active_profile: return
        
        import json
        settings = json.loads(self.active_profile.get("settings_json", "{}"))
        
        # Update selections
        self.ms_roles.set_items(settings.get("roles", []))
        self.ms_levels.set_items(settings.get("levels", []))
        self.ms_sources.set_items(settings.get("sources", []))
        self.ms_countries.set_items(settings.get("countries", []))
        self.ms_cities.set_items(settings.get("cities", []))
        self.ms_remote.set_items(settings.get("remote", []))
        self.ms_exclude.set_items(settings.get("exclude_keywords", []))
        self.ms_confirm.set_items(settings.get("confirm_keywords", []))

        # Always set broad suggestions
        self.ms_sources.set_suggestions(ALL_SOURCES)
        self.ms_countries.set_suggestions(ALL_COUNTRIES)
        self.ms_cities.set_suggestions(ALL_CITIES)
        self.ms_remote.set_suggestions(ALL_REMOTE_OPTIONS)

        self.settings_modified = False

    def apply_template_ui(self, choice):
        if choice == "None": return
        
        tpl = SPECIALTY_DEFAULTS.get(choice)
        if not tpl: return
        
        # Confirmation
        from tkinter import messagebox
        if not messagebox.askyesno("Confirm Template", f"Apply '{choice}' template? This will replace your current settings for this profile."):
            self.template_menu.set("None")
            return
            
        # Update UI components
        self.ms_roles.set_items(tpl.get("roles", []))
        self.ms_levels.set_items(tpl.get("levels", []))
        self.ms_sources.set_items(tpl.get("sources", []))
        self.ms_countries.set_items(tpl.get("countries", []))
        self.ms_cities.set_items(tpl.get("cities", []))
        self.ms_remote.set_items(tpl.get("remote", []))
        self.ms_exclude.set_items(tpl.get("exclude_keywords", []))
        self.ms_confirm.set_items(tpl.get("confirm_keywords", []))
        
        # Trigger save
        self.save_current_settings()
        self.template_menu.set("None")

    def save_current_settings(self):
        """Internal method to save current UI state to database."""
        if not self.active_profile: return
        
        import json
        settings = {
            "roles": self.ms_roles.get_selected(),
            "levels": self.ms_levels.get_selected(),
            "sources": self.ms_sources.get_selected(),
            "countries": self.ms_countries.get_selected(),
            "cities": self.ms_cities.get_selected(),
            "remote": self.ms_remote.get_selected(),
            "exclude_keywords": self.ms_exclude.get_selected(),
            "confirm_keywords": self.ms_confirm.get_selected()
        }
        self.db_manager.update_profile(self.active_profile["id"], settings_json=json.dumps(settings))
        self.active_profile["settings_json"] = json.dumps(settings)
        self.settings_modified = False

    def on_specialty_change(self, specialty):
        pass # Deprecated in favor of set_profile

    def show_list(self):
        self.detail_view.pack_forget()
        self.list_view.pack(fill="both", expand=True)

    def show_detail(self, vacancy):
        self.current_vacancy = vacancy
        self.list_view.pack_forget()
        self.detail_view.pack(fill="both", expand=True)
        
        lang = self.master.lang
        texts = TRANSLATIONS.get(lang, TRANSLATIONS["EN"])

        # Update static labels and buttons for localization
        self.translate_btn.configure(text=texts.get("translate", "Translate"))
        self.extract_skills_btn.configure(text=texts.get("find_skills", "Find Skills"))
        self.save_meta_btn.configure(text=texts.get("save_changes", "Save Changes"))
        self.lbl_company.configure(text=texts.get("company", "Company:"))
        self.lbl_location.configure(text=texts.get("location", "Location:"))
        self.lbl_salary_min.configure(text=texts.get("salary_min", "Salary (Min):"))
        self.lbl_salary_max.configure(text=texts.get("salary_max", "Salary (Max):"))
        self.lbl_skills.configure(text=texts.get("skills", "Skills:"))
        self.save_desc_btn.configure(text=texts.get("save_desc", "Save Description"))
        self.desc_label.configure(text=texts.get("description", "Description"))

        # 1. Headline - ONLY Title as requested
        title = vacancy.get('title', 'Unknown Title')
        company = fix_mojibake(str(vacancy.get('company', 'Unknown')))
        self.vacancy_title_label.configure(text=f"{title}")
        
        # 2. Populate information editor fields
        v_sys_id = vacancy.get('id', '???')
        self.id_label.configure(text=f"{texts['system_id']} #{v_sys_id}")
        
        date_str = vacancy.get('last_seen') or vacancy.get('created') or "Unknown"
        platform_info = f"{texts['found_on']} {vacancy.get('source', '').upper()} | Seen: {date_str[:10]}"
        self.created_label.configure(text=platform_info)

        # Company entry
        self.company_entry.delete(0, "end")
        self.company_entry.insert(0, company)

        # Location entry
        self.location_entry.delete(0, "end")
        self.location_entry.insert(0, vacancy.get('location', ''))

        # Salary entries (handle None)
        self.salary_min_entry.delete(0, "end")
        s_min = vacancy.get('salary_min')
        if s_min: self.salary_min_entry.insert(0, str(int(s_min)))

        self.salary_max_entry.delete(0, "end")
        s_max = vacancy.get('salary_max')
        if s_max: self.salary_max_entry.insert(0, str(int(s_max)))

        # Skills entry
        self.skills_entry.delete(0, "end")
        skills = vacancy.get('extracted_skills', '')
        if skills: self.skills_entry.insert(0, skills)

        # Check if we have a translated version already
        if vacancy.get("translated_description"):
            self.translate_btn.configure(text=texts.get("show_original", "Show Original"))
            self.detail_text.delete("1.0", "end")
            self.detail_text.insert("end", vacancy["translated_description"])
            self.is_showing_translation = True
        else:
            self.translate_btn.configure(text=texts.get("translate", "Translate"))
            self.detail_text.delete("1.0", "end")
            self.detail_text.insert("end", vacancy.get("description", "No description available."))
            self.is_showing_translation = False

        self.highlight_keywords()
        self.detail_text.see("1.0")
        
        # Reset selection labels
        self.resume_path_label.configure(text="None")
        self.req_path_label.configure(text="None")

    def clean_description(self, text):
        """Standardizes description formatting (newlines, bullet points, etc)."""
        if not text: return ""
        # Remove multiple newlines
        text = re.sub(r'\n{3,}', '\n\n', text)
        # Ensure space after bullet points if missing
        text = re.sub(r'•([^\s])', r'• \1', text)
        # Attempt to add newlines before common German section headers
        headers = ['Ihr Profil', 'Ihre Aufgaben', 'Wir bieten', 'Voraussetzungen', 'Anforderungen']
        for h in headers:
            text = re.sub(f'({h})', r'\n\n\1', text)
        return text.strip()

    def highlight_keywords(self):
        """Highlights important keywords in the description box."""
        self.detail_text.tag_config("important", foreground="#1f538d", font=ctk.CTkFont(weight="bold"))
        self.detail_text.tag_config("salary", foreground="green", font=ctk.CTkFont(weight="bold"))
        
        content = self.detail_text.get("1.0", "end").lower()
        
        # 1. Highlight Skill keywords from SkillExtractor patterns
        from skill_extractor import SkillExtractor
        patterns = SkillExtractor().skills_patterns
        for skill, pattern in patterns.items():
            for match in re.finditer(pattern, content, re.IGNORECASE):
                start = f"1.0 + {match.start()} chars"
                end = f"1.0 + {match.end()} chars"
                self.detail_text.tag_add("important", start, end)

        # 2. Highlight Salary terms
        salary_terms = [r'€', r'eur', r'euro', r'gehalt', r'salary', r'bezahlung']
        for pattern in salary_terms:
            for match in re.finditer(pattern, content, re.IGNORECASE):
                start = f"1.0 + {match.start()} chars"
                end = f"1.0 + {match.end()} chars"
                self.detail_text.tag_add("salary", start, end)

    def select_file(self, file_type):
        file_path = filedialog.askopenfilename()
        if file_path:
            name = os.path.basename(file_path)
            if file_type == "resume":
                self.resume_path_label.configure(text=name)
                self.current_vacancy["resume_path"] = file_path
            else:
                self.req_path_label.configure(text=name)
                self.current_vacancy["request_path"] = file_path

    def open_url(self):
        if self.current_vacancy and self.current_vacancy.get("url"):
            webbrowser.open(self.current_vacancy["url"])

    def save_all_meta(self):
        """Saves edited metadata from entries back to DB."""
        if not self.current_vacancy or not self.active_profile: return
        
        new_company = self.company_entry.get().strip()
        new_location = self.location_entry.get().strip()
        new_min = self.salary_min_entry.get().strip()
        new_max = self.salary_max_entry.get().strip()
        new_skills = self.skills_entry.get().strip()

        if not new_company or not new_location:
            messagebox.showwarning("Incomplete Data", "Company and Location cannot be empty.")
            return

        # Update object
        self.current_vacancy["company"] = new_company
        self.current_vacancy["location"] = new_location
        self.current_vacancy["extracted_skills"] = new_skills
        try:
            self.current_vacancy["salary_min"] = float(new_min) if new_min else None
            self.current_vacancy["salary_max"] = float(new_max) if new_max else None
        except ValueError:
            messagebox.showwarning("Invalid Format", "Salary must be numeric.")
            return

        # Save to SQLite
        self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])
        messagebox.showinfo("Success", "Vacancy information updated!")

    def save_description_edit(self):
        """Saves the manually edited description from the Textbox back to DB."""
        if not self.current_vacancy or not self.active_profile: return
        
        new_desc = self.detail_text.get("1.0", "end").strip()
        if not new_desc:
            messagebox.showwarning("Empty Content", "Description cannot be completely empty.")
            return

        # Update object (save to proper field based on whether we are viewing translation)
        if getattr(self, "is_showing_translation", False):
            self.current_vacancy["translated_description"] = new_desc
        else:
            self.current_vacancy["description"] = new_desc
            
        # Save to SQLite
        self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])
        messagebox.showinfo("Success", "Job description saved!")

    def fetch_desc(self):
        if not self.current_vacancy: return
        if not getattr(self.master, 'is_verified', False):
            messagebox.showwarning("Unverified", "Fetching full descriptions is disabled in the unverified version.")
            return
        
        self.fetch_desc_btn.configure(state="disabled", text="Fetching...")
        
        def run_fetch():
            from description_manager import DescriptionManager
            from scrapers.arbeitsagentur import ArbeitsagenturScraper
            
            desc = "Could not fetch description."
            try:
                # Use api_id for BA instead of system id
                if self.current_vacancy["source"].lower() == "arbeitsagentur" and self.current_vacancy.get("api_id"):
                    aa = ArbeitsagenturScraper()
                    desc = aa.get_job_description(self.current_vacancy["api_id"])
                elif self.current_vacancy.get("url"):
                    dm = DescriptionManager()
                    desc = dm.fetch_description(self.current_vacancy["url"])
                
                # Update UI
                self.master.after(0, lambda: self._update_fetched_desc(desc))
            except Exception as e:
                error_msg = f"ERROR FETCHING DESCRIPTION:\n{str(e)}\n\nURL: {self.current_vacancy.get('url')}"
                self.master.after(0, lambda: self._update_fetched_desc(error_msg))
            finally:
                self.master.after(0, lambda: self.fetch_desc_btn.configure(state="normal", text="Fetch Description"))

        threading.Thread(target=run_fetch, daemon=True).start()

    def _update_fetched_desc(self, desc):
        """Updates the description in memory and DB, and tries to extract metadata like salary/skills."""
        if not self.current_vacancy or not self.active_profile: return
        
        # Don't save errors to the DB! (Prevents losing previous good data)
        if desc.startswith("ERR_") or desc.startswith("COULD NOT FETCH") or desc.startswith("FAILED TO FETCH") or desc.startswith("Error during fallback"):
            self.detail_text.delete("1.0", "end")
            self.detail_text.insert("end", desc) # Show to user, but don't commit
            return

        # Clean description formatting
        desc = self.clean_description(desc)

        self.current_vacancy["description"] = desc
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("end", desc)
        
        # --- NEW: Auto-Extraction of metadata from new description ---
        try:
            from description_manager import DescriptionManager
            dm = DescriptionManager()
            s_min, s_max = dm.extract_salary_from_text(desc)
            
            # Update salary if current fields are empty
            if s_min and not self.salary_min_entry.get():
                self.salary_min_entry.delete(0, "end")
                self.salary_min_entry.insert(0, str(int(s_min)))
                self.current_vacancy["salary_min"] = s_min
            if s_max and not self.salary_max_entry.get():
                self.salary_max_entry.delete(0, "end")
                self.salary_max_entry.insert(0, str(int(s_max)))
                self.current_vacancy["salary_max"] = s_max
                
            # Update skills if current field is empty or has very few skills
            current_skills = self.skills_entry.get().strip()
            if not current_skills or current_skills.count(',') < 2:
                from skill_extractor import SkillExtractor
                extractor = SkillExtractor()
                found_skills = extractor.extract_from_text(desc)
                if found_skills:
                    skills_str = ", ".join(found_skills)
                    self.skills_entry.delete(0, "end")
                    self.skills_entry.insert(0, skills_str)
                    self.current_vacancy["extracted_skills"] = skills_str
            
            self.highlight_keywords()
        except:
            pass # Extraction is a 'nice to have' feature during manual fetch

        # Update SQLite directly
        self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])

    def translate_desc(self):
        # Local import to avoid circular dependency
        from translator import translate_text
        lang = self.master.lang
        
        if not getattr(self.master, 'is_verified', False):
            messagebox.showwarning("Unverified", "Translation is a premium feature available in the official version.")
            return

        # If we are showing translation, switch back to original
        if getattr(self, "is_showing_translation", False):
            self.detail_text.delete("1.0", "end")
            self.detail_text.insert("end", self.current_vacancy.get("description", ""))
            self.translate_btn.configure(text=TRANSLATIONS[lang]["show_translation"])
            self.is_showing_translation = False
            return

        # If we have a stored translation, just show it
        if self.current_vacancy.get("translated_description"):
            self.detail_text.delete("1.0", "end")
            self.detail_text.insert("end", self.current_vacancy["translated_description"])
            self.translate_btn.configure(text=TRANSLATIONS[lang]["show_original"])
            self.is_showing_translation = True
            return

        # Otherwise, translate now
        curr_text = self.detail_text.get("1.0", "end").strip()
        if not curr_text: return
        
        try:
            self.translate_btn.configure(state="disabled", text="Translating...")
            translated = translate_text(curr_text, target_lang=lang)
            self.detail_text.delete("1.0", "end")
            self.detail_text.insert("end", translated)
            
            # Store in current vacancy
            if self.current_vacancy and self.active_profile:
                self.current_vacancy["translated_description"] = translated
                # Update SQLite directly
                self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])
            
            self.translate_btn.configure(text=TRANSLATIONS[lang]["show_original"])
            self.is_showing_translation = True
                
        except Exception as e:
            messagebox.showwarning("Translation Error", f"Could not translate: {e}")
            self.translate_btn.configure(text=TRANSLATIONS[lang]["translate"])
        finally:
            self.translate_btn.configure(state="normal")

    def analyze_skills_local(self):
        """Extracts skills from the current description text."""
        if not self.current_vacancy: return
        
        desc = self.detail_text.get("1.0", "end").strip()
        if not desc or len(desc) < 20: 
            messagebox.showwarning("No Content", "Description is too short to analyze.")
            return

        self.extract_skills_btn.configure(state="disabled", text="Analyzing...")
        
        def run_analysis():
            try:
                # Use the refactored SkillExtractor
                extractor = SkillExtractor()
                found_skills_list = extractor.extract_from_text(desc)
                
                # Combine with any existing manual skills if desired, or just overwrite
                # found_skills_list is now a list, so join works correctly as intentioned
                skills_str = ", ".join(found_skills_list)
                
                def update_ui():
                    self.skills_entry.delete(0, "end")
                    self.skills_entry.insert(0, skills_str)
                    self.extract_skills_btn.configure(state="normal", text="Find Skills")
                    # Auto-save to current object
                    self.current_vacancy["extracted_skills"] = skills_str
                
                self.master.after(0, update_ui)
            except Exception as e:
                self.master.after(0, lambda: messagebox.showerror("Analysis Error", str(e)))
                self.master.after(0, lambda: self.extract_skills_btn.configure(state="normal", text="Find Skills"))

        threading.Thread(target=run_analysis, daemon=True).start()

    def remove_vacancy(self, vacancy, card):
        """Removes a vacancy from the database."""
        sig = vacancy.get('signature')
        if sig:
            self.db_manager.delete_vacancy_permanently(sig)
        if vacancy in self.found_vacancies:
            self.found_vacancies.remove(vacancy)
        card.destroy()

    def add_vacancy_card(self, vacancy, is_new=False):
        from data_utils import simplify_title
        
        # New findings highlighted with a slight border or different background
        bg_color = ("#F0F8FF", "#1A2A3A") if is_new else None # Light blue tint for new
        card = ctk.CTkFrame(self.vacancies_frame, height=35, fg_color=bg_color)
        
        # New vacancies go to the TOP
        if is_new:
            card.pack(fill="x", pady=2, padx=5, side="top", before=self.vacancies_frame.winfo_children()[0] if self.vacancies_frame.winfo_children() else None)
        else:
            card.pack(fill="x", pady=2, padx=5)
        
        # Action buttons on the right side
        actions_frame = ctk.CTkFrame(card, fg_color="transparent")
        actions_frame.pack(side="right", padx=5)

        # Wishlist heart button
        wish_btn = ctk.CTkButton(actions_frame, text="♥", width=30, height=28, 
                               fg_color="transparent", text_color="#FF4081",
                               hover_color=("#E0E0E0", "#404040"),
                               command=lambda v=vacancy: self.move_to_wishlist(v))
        wish_btn.pack(side="left", padx=2)
        
        # Delete button
        del_btn = ctk.CTkButton(actions_frame, text="✕", width=30, height=28, 
                               fg_color="transparent", hover_color=("#E0E0E0", "#404040"), 
                               text_color=("#808080", "#A0A0A0"),
                               command=lambda v=vacancy, c=card: self.remove_vacancy(v, c))
        del_btn.pack(side="left", padx=2)

        # Content frame
        content_frame = ctk.CTkFrame(card, fg_color="transparent")
        content_frame.pack(side="left", fill="both", expand=True)

        company = fix_mojibake(str(vacancy.get('company', "Unknown")))
        location = normalize_location(vacancy.get('location', "Unknown"))
        
        # Use System Numeric ID as requested (100% unique in our base)
        v_id = str(vacancy.get('id', 'N/A'))
        is_active = vacancy.get('is_active', 1)
        
        # ID Badge (with status indicator)
        id_text = f" #{v_id} "
        id_color = ("#808080", "#CC9900") if is_active else ("#A0A0A0", "#606060")
        if not is_active:
            id_text = f" ✖ #{v_id} " # Add an icon for inactive
            
        id_lbl = ctk.CTkLabel(content_frame, text=id_text, 
                             font=ctk.CTkFont(size=10, weight="bold"), 
                             fg_color=("#E0E0E0", "#303030") if is_active else ("#D0D0D0", "#252525"),
                             text_color=id_color,
                             corner_radius=4)
        id_lbl.pack(side="left", padx=(10, 4))
        
        # Bold title (Headline)
        title_lbl = ctk.CTkLabel(content_frame, text=vacancy.get('title', 'Unknown Title'), 
                               font=ctk.CTkFont(size=12, weight="bold"), 
                               anchor="w",
                               text_color=None if is_active else ("#808080", "#606060")) # Dim the title if inactive
        title_lbl.pack(side="left", padx=(2, 2))

        # Rest in normal font
        rest_text = f"  •  {company}  •  {location}"
        rest_lbl = ctk.CTkLabel(content_frame, text=rest_text,
                                font=ctk.CTkFont(size=12, weight="normal"),
                                anchor="w",
                                text_color=None if is_active else ("#A0A0A0", "#505050"))
        rest_lbl.pack(side="left", fill="both", expand=True)
        
        for widget in [card, content_frame, title_lbl, rest_lbl]:
            widget.bind("<Button-1>", lambda e, v=vacancy: self.show_detail(v))

    def move_to_wishlist(self, vacancy):
        """Saves a vacancy to the wishlist for the active profile."""
        if not self.active_profile: return
        
        # In case we were on the detail view and edited/translated it
        if self.current_vacancy and self.current_vacancy.get('signature') == vacancy.get('signature'):
            vacancy = self.current_vacancy
            vacancy["description"] = self.detail_text.get("1.0", "end").strip()

        vacancy["status"] = "wishlist"
        vacancy["added_to_wishlist_date"] = time.strftime("%Y-%m-%d %H:%M:%S")
        
        # Save to SQLite
        self.db_manager.save_vacancies([vacancy], self.active_profile["id"])
        messagebox.showinfo("Wishlist", f"'{vacancy.get('title', 'Job')}' added to Wishlist!")

    def save_as_applied(self):
        if not self.current_vacancy or not self.active_profile: return
        
        # Merge with current text content (in case it was fetched/translated/edited)
        self.current_vacancy["description"] = self.detail_text.get("1.0", "end").strip()
        self.current_vacancy["status"] = "applied"
        self.current_vacancy["applied_date"] = time.strftime("%Y-%m-%d %H:%M:%S")
        
        # Save to SQLite
        self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])
        messagebox.showinfo("Success", "Vacancy marked as applied!")

    def toggle_scraping(self):
        if not getattr(self.master, 'is_verified', False):
            messagebox.showwarning("Unverified", "This feature is only available in the official version from GitHub.")
            return

        if not self.is_running:
            self.start_scraping()
        else:
            self.stop_scraping()

    def start_scraping(self):
        self.is_running = True
        self.search_btn.configure(text="CANCEL / STOP", fg_color="#D32F2F", hover_color="#B71C1C")
        self.progress_bar.set(0)
        
        # Gathering settings
        roles = self.ms_roles.get_selected()
        levels = self.ms_levels.get_selected()
        sources = self.ms_sources.get_selected()
        countries = self.ms_countries.get_selected()
        cities = self.ms_cities.get_selected()
        app_settings = self.config_manager.get_app_settings()
        
        try:
            limit = int(app_settings.get("session_limit", 10))
        except (ValueError, TypeError):
            limit = 10
        
        # Start thread
        self.scraping_thread = threading.Thread(target=self.run_scraping_process, 
                                              args=(roles, levels, sources, countries, cities, limit))
        self.scraping_thread.daemon = True
        self.scraping_thread.start()

    def stop_scraping(self):
        self.is_running = False
        lang = self.master.lang
        self.search_btn.configure(text=TRANSLATIONS[lang]["start_scraping"], 
                                 fg_color=ctk.ThemeManager.theme["CTkButton"]["fg_color"],
                                 hover_color=ctk.ThemeManager.theme["CTkButton"]["hover_color"])
        # Clear status label and reset progress bar on finish/cancel
        self.status_label.configure(text="")
        if self.progress_bar.get() < 1.0:
            self.progress_bar.set(0)
            
        # Deactivate old vacancies that haven't been seen for 3 days
        try:
            from utils.logger import logger
            deactivated = self.db_manager.mark_stale_vacancies(threshold_days=3)
            if deactivated > 0:
                logger.log(f"Marked {deactivated} stale vacancies as inactive.")
        except: pass

    def run_scraping_process(self, roles, levels, sources, countries, cities, limit):
        from utils.logger import logger
        
        if not self.active_profile:
            self.master.after(0, self.stop_scraping)
            return

        logger.log(f"START SCRAPING: Profile={self.active_profile['name']}, Roles={roles}, Sources={sources}, Limit={limit}")
        
        if not roles or not sources:
            self.master.after(0, self.stop_scraping)
            return

        # Ensure Adzuna is always last as it is an aggregator
        sources = sorted(sources, key=lambda s: "adzuna" in s.lower())

        # Prepare queries
        base_queries = []
        for r in roles:
            if levels:
                for lv in levels: base_queries.append(f"{lv} {r}")
            else: base_queries.append(r)
        
        # Consolidate aggregator sources to avoid duplicate API calls
        aggregator_sources = {"adzuna", "linkedin", "indeed"}
        consolidated_sources = []
        has_aggregator = False
        for s in sources:
            if s.lower() in aggregator_sources:
                if not has_aggregator:
                    consolidated_sources.append("Aggregator (Adzuna)")
                    has_aggregator = True
            else:
                consolidated_sources.append(s)
        
        search_locations = [normalize_location(c) for c in cities] if cities else ["Germany"]
        country_code = countries[0].lower() if countries else "de"

        adzuna = AdzunaScraper()
        aa = ArbeitsagenturScraper()
        count = 0
        
        # Prepare total steps for progress bar
        total_steps = len(base_queries) * len(search_locations) * len(consolidated_sources)
        current_step = 0

        # We process each combination
        for q in base_queries:
            if not self.is_running or count >= limit: break
            
            for loc in search_locations:
                if not self.is_running or count >= limit: break
                
                # Dynamic loader for sources
                for source_name in consolidated_sources:
                    if not self.is_running or count >= limit: break
                    
                    current_step += 1
                    status_text = f"Searching {q} in {loc} ({source_name})..."
                    self.master.after(0, lambda t=status_text: self.status_label.configure(text=t))
                    
                    # Even if no jobs found, update search progress to show we are moving
                    search_progress = current_step / total_steps
                    self.master.after(0, lambda p=search_progress: self.progress_bar.set(p))

                    try:
                        s_lower = source_name.lower()
                        found_at_once = []
                        if "aggregator" in s_lower:
                            # Use Adzuna API which aggregates LinkedIn/Indeed results legally
                            raw_results = adzuna.fetch_jobs(country=country_code, query=q, location=loc)
                            
                            # Filter results according to what the user actually asked for
                            user_chosen_sources = [s.lower() for s in sources]
                            
                            # If "adzuna" is NOT in user's choices, keep only LinkedIn/Indeed
                            if "adzuna" not in user_chosen_sources:
                                found_at_once = [j for j in raw_results if j.get('source', '').lower() in user_chosen_sources]
                            else:
                                # Keep all from Adzuna API (which includes all its sources)
                                found_at_once = raw_results

                        elif "arbeitsagentur" in s_lower:
                            found_at_once = aa.fetch_jobs(query=q, location=loc)
                        elif "xing" in s_lower:
                            from scrapers.xing import XingScraper
                            found_at_once = XingScraper().fetch_jobs(query=q, location=loc)
                        elif "stepstone" in s_lower:
                            from scrapers.stepstone import StepStoneScraper
                            found_at_once = StepStoneScraper().fetch_jobs(query=q, location=loc)
                        
                        if found_at_once:
                            # Filter only truly new jobs to add to UI
                            new_jobs_for_ui = []
                            for job in found_at_once:
                                # Determine company and location
                                title = job.get('title')
                                raw_company = job.get('company', {}).get('display_name') if isinstance(job.get('company'), dict) else job.get('company')
                                company = fix_mojibake(str(raw_company)) if raw_company else "Unknown"
                                
                                raw_location = job.get('location', {}).get('display_name') if isinstance(job.get('location'), dict) else job.get('location')
                                location = normalize_location(raw_location) if raw_location else "Germany"
                                
                                # --- COUNTRY & RELAXED LOCATION FILTER ---
                                allowed_countries = [c.upper() for c in countries]
                                
                                # Specific country check based on our city mapping labels
                                if "(CH)" in location and "CH" not in allowed_countries:
                                    continue
                                if "(AT)" in location and "AT" not in allowed_countries:
                                    continue
                                
                                # Relaxed city match: keep all results from the requested cities (and their radius)
                                # but still apply the country filter above to avoid far-away cities.
                                if cities:
                                    # Since we trust the scraper's search radius, we don't strictly enforce 
                                    # the city name match anymore, unless it belongs to a skipped country.
                                    pass 

                                sig = get_job_signature(title, company, location)
                                
                                if sig not in self.known_signatures:
                                    self.known_signatures.add(sig)
                                    # Normalize job data for UI before adding
                                    job['title'] = title
                                    job['company'] = company
                                    job['location'] = location
                                    job['signature'] = sig
                                    new_jobs_for_ui.append(job)
                            
                            if new_jobs_for_ui:
                                for job in new_jobs_for_ui:
                                    if count >= limit: break
                                    
                                    # Save single vacancy and check if it was truly new
                                    newly_added = self.db_manager.save_vacancies([job], self.active_profile["id"])
                                    if newly_added:
                                        count += 1
                                        # Add only to UI if was added to DB
                                        self.master.after(0, lambda v=job: self.add_vacancy_card(v, is_new=True))
                    except Exception as e:
                        logger.log(f"Error in {source_name}: {e}\nFull trace: {e.__doc__}", "ERROR")
                
                time.sleep(0.5)

        self.master.after(0, self.stop_scraping)
        logger.log(f"FINISHED: {count} new vacancies found.")

    def show_add_url_dialog(self):
        if not getattr(self.master, 'is_verified', False):
            messagebox.showwarning("Unverified", "Adding vacancies by URL is restricted in the unverified version.")
            return

        lang = self.master.master.settings.get("language", "EN")
        texts = TRANSLATIONS.get(lang, TRANSLATIONS["EN"])
        
        dialog = ctk.CTkInputDialog(text=texts["enter_url"], title=texts["url_modal_title"])
        url = dialog.get_input()
        
        if url and url.strip().startswith("http"):
            url = url.strip()
            # Simple metadata extraction
            source = "Manual"
            title = "Manual Entry"
            try:
                from urllib.parse import urlparse
                domain = urlparse(url).netloc
                if domain:
                    source = domain.replace("www.", "").split(".")[0].capitalize()
                
                # Try to get something from path for title
                path_parts = [p for p in urlparse(url).path.split("/") if p and len(p) > 3]
                if path_parts:
                    title = path_parts[-1].replace("-", " ").replace("_", " ").capitalize()
            except:
                pass
            
            # Create a simple vacancy object
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            profile_id = self.active_profile.get('id') if self.active_profile else None
            # IMPORTANT: Signature MUST match what DB calculates to allow updates/wishlist
            signature = get_job_signature(title, source, "Manual")
            
            vacancy = {
                "signature": signature,
                "api_id": f"manual_{int(datetime.now().timestamp())}",
                "title": title,
                "company": source,
                "location": "Manual",
                "country_api": "manual",
                "salary_min": None,
                "salary_max": None,
                "description": f"Target URL: {url}\n\nAdded manually via link.",
                "created": now,
                "url": url,
                "source": source,
                "status": "search_result",
                "is_active": 1,
                "first_seen": now,
                "last_seen": now,
                "profile_id": profile_id
            }
            
            # Save to DB
            self.db_manager.save_vacancies([vacancy], profile_id=profile_id)
            
            # Show in UI (scroll to top)
            self.add_vacancy_card(vacancy, is_new=True)
            
            # If we want to be fancy, we could try to fetch the real title in background
            threading.Thread(target=self._refine_manual_vacancy, args=(vacancy,), daemon=True).start()

    def _refine_manual_vacancy(self, vacancy):
        # Try to fetch page title
        try:
            import requests
            from bs4 import BeautifulSoup
            headers = {'User-Agent': 'Mozilla/5.0'}
            response = requests.get(vacancy["url"], headers=headers, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                title = soup.title.string if soup.title else None
                if title:
                    title = title.strip().split("|")[0].split("-")[0].strip()
                    # Update vacancy in DB
                    vacancy["title"] = title
                    self.db_manager.save_vacancies([vacancy])
        except:
            pass

    def update_language(self, lang):
        texts = TRANSLATIONS[lang]
        self.label.configure(text=texts["search_tab"])
        self.search_btn.configure(text=texts["start_scraping"])
        self.add_url_btn.configure(text=texts.get("add_by_url", "🔗"))
        self.settings_label.configure(text=texts["scraping_settings"])
        self.tpl_label.configure(text=texts.get("select_specialty", "Select Specialty"))
        
        # Detail view buttons
        self.back_btn.configure(text=texts["back"])
        self.visit_btn.configure(text=texts["view_site"])
        self.fetch_desc_btn.configure(text=texts["fetch_description"])
        self.translate_btn.configure(text=texts["translate"])
        self.extract_skills_btn.configure(text=texts.get("find_skills", "Find Skills"))
        
        self.resume_label.configure(text=texts["resume_file"])
        self.req_label.configure(text=texts["request_file"])
        self.resume_btn.configure(text=texts["select_file"])
        self.req_btn.configure(text=texts["select_file"])
        self.apply_btn.configure(text=texts["set_applied"])
        
        # Metadata editor labels
        self.lbl_company.configure(text=texts["company"])
        self.lbl_location.configure(text=texts["location"])
        self.lbl_salary_min.configure(text=texts["salary_min"])
        self.lbl_salary_max.configure(text=texts["salary_max"])
        self.save_meta_btn.configure(text=texts["save_changes"])
        self.desc_label.configure(text=texts.get("description", "Description"))
        self.save_desc_btn.configure(text=texts.get("save_desc", "Save Description"))

        # Update components with base label text
        self.ms_roles.label_text_base = texts["roles"]
        self.ms_roles.update_header()
        
        self.ms_levels.label_text_base = texts["levels"]
        self.ms_levels.update_header()

        self.ms_sources.label_text_base = texts["sources"]
        self.ms_sources.update_header()

        self.ms_countries.label_text_base = texts["countries"]
        self.ms_countries.update_header()

        self.ms_cities.label_text_base = texts["cities"]
        self.ms_cities.update_header()

        self.ms_remote.label_text_base = texts["remote"]
        self.ms_remote.update_header()

        self.ms_exclude.label_text_base = texts["exclude_keywords"]
        self.ms_exclude.update_header()

        self.ms_confirm.label_text_base = texts["confirm_keywords"]
        self.ms_confirm.update_header()
