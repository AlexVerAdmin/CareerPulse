import customtkinter as ctk
import sqlite3
import re
import pandas as pd
from utils.translations import TRANSLATIONS
from utils.defaults import SPECIALTY_DEFAULTS, ALL_SOURCES, ALL_COUNTRIES, ALL_REMOTE_OPTIONS, ALL_CITIES
from utils.config_manager import ConfigManager
from gui.components.multi_select import MultiSelect
from tkinter import filedialog, Menu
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
from gui.gui_utils import add_context_menu, make_label_copyable, messagebox

class SearchTab(ctk.CTkFrame):
    def __init__(self, master, db_manager, **kwargs):
        super().__init__(master, **kwargs)
        self.db_manager = db_manager
        self.settings_modified = False
        self.config_manager = ConfigManager()
        self.is_running = False
        self.found_vacancies = []
        self.active_profile = None
        
        lang = getattr(self.master, 'lang', "UA")
        texts = TRANSLATIONS.get(lang, TRANSLATIONS["UA"])

        self.label = ctk.CTkLabel(self, text=texts.get("job_search", "Job Search"), font=ctk.CTkFont(size=24, weight="bold"))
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

        # Quick Tools Row (SMART PASTE)
        self.tools_row = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.tools_row.pack(fill="x", pady=(10, 5), padx=10)
        
        self.smart_paste_btn = ctk.CTkButton(self.tools_row, 
                                           text=texts.get("smart_paste", "Smart Paste (4-in-1)"),
                                           fg_color="#9C27B0", hover_color="#7B1FA2",
                                           font=ctk.CTkFont(size=12, weight="bold"),
                                           command=self.smart_paste_from_clipboard)
        self.smart_paste_btn.pack(side="left", fill="both", expand=True, padx=(0, 5))
        
        self.extract_desc_btn = ctk.CTkButton(self.tools_row, 
                                           text=texts.get("extract_from_desc", "Extract from Desc"),
                                           fg_color="#607D8B", hover_color="#455A64",
                                           font=ctk.CTkFont(size=11),
                                           command=self.extract_meta_from_description)
        self.extract_desc_btn.pack(side="left", fill="both", expand=True)
        
        # 1. First row: ID and Date
        self.row1 = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row1.pack(fill="x", pady=5, padx=10)
        
        self.id_label = ctk.CTkLabel(self.row1, text="System ID: #N/A", font=ctk.CTkFont(size=11, weight="bold"))
        self.id_label.pack(side="left")
        
        self.created_label = ctk.CTkLabel(self.row1, text="Found on: N/A", font=ctk.CTkFont(size=11), text_color="gray")
        self.created_label.pack(side="right")

        # 1b. Title Row
        self.row1b = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row1b.pack(fill="x", pady=2, padx=10)
        self.lbl_title = ctk.CTkLabel(self.row1b, text=texts.get("title", "Title:"), width=80, anchor="w")
        self.lbl_title.pack(side="left")
        self.title_entry = ctk.CTkEntry(self.row1b, height=28)
        self.title_entry.pack(side="left", fill="x", expand=True)
        
        # 2. Company row
        self.row2 = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row2.pack(fill="x", pady=2, padx=10)
        self.lbl_company = ctk.CTkLabel(self.row2, text=texts.get("company", "Company:"), width=80, anchor="w")
        self.lbl_company.pack(side="left")
        self.company_entry = ctk.CTkEntry(self.row2, height=28)
        self.company_entry.pack(side="left", fill="x", expand=True)

        self.paste_comp_btn = ctk.CTkButton(self.row2, text=texts.get("paste", "Paste"), width=50, height=28, 
                                          fg_color=("#D0D0D0", "#3D3D3D"), text_color=("#333333", "#EEEEEE"),
                                          hover_color=("#BBBBBB", "#4D4D4D"),
                                          command=lambda: self.paste_to_widget(self.company_entry))
        self.paste_comp_btn.pack(side="right", padx=(5, 0))

        # 3. Location row
        self.row3 = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row3.pack(fill="x", pady=2, padx=10)
        self.lbl_location = ctk.CTkLabel(self.row3, text=texts.get("location", "Location:"), width=80, anchor="w")
        self.lbl_location.pack(side="left")
        self.location_entry = ctk.CTkEntry(self.row3, height=28)
        self.location_entry.pack(side="left", fill="x", expand=True)

        self.paste_loc_btn = ctk.CTkButton(self.row3, text=texts.get("paste", "Paste"), width=50, height=28, 
                                         fg_color=("#D0D0D0", "#3D3D3D"), text_color=("#333333", "#EEEEEE"),
                                         hover_color=("#BBBBBB", "#4D4D4D"),
                                         command=lambda: self.paste_to_widget(self.location_entry))
        self.paste_loc_btn.pack(side="right", padx=(5, 0))

        # 4. Salary range row
        self.row4 = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row4.pack(fill="x", pady=2, padx=10)
        
        self.lbl_salary_min = ctk.CTkLabel(self.row4, text=texts.get("salary_min", "Salary (Min):"), width=85, anchor="w")
        self.lbl_salary_min.pack(side="left")
        self.salary_min_entry = ctk.CTkEntry(self.row4, width=65, height=28)
        self.salary_min_entry.pack(side="left", padx=(0, 10))
        
        self.lbl_salary_max = ctk.CTkLabel(self.row4, text=texts.get("salary_max", "Salary (Max):"), width=85, anchor="w")
        self.lbl_salary_max.pack(side="left")
        self.salary_max_entry = ctk.CTkEntry(self.row4, width=65, height=28)
        self.salary_max_entry.pack(side="left", padx=(0, 10))

        # Single Smart Paste button for both fields
        self.paste_salary_btn = ctk.CTkButton(self.row4, text="📒", width=35, height=28, 
                                            fg_color=("#D0D0D0", "#3D3D3D"), text_color=("#333333", "#EEEEEE"),
                                            hover_color=("#BBBBBB", "#4D4D4D"),
                                            command=self.smart_paste_salary)
        self.paste_salary_btn.pack(side="left")

        # 4b. Skills row (New)
        self.row4b = ctk.CTkFrame(self.meta_editor, fg_color="transparent")
        self.row4b.pack(fill="x", pady=2, padx=10)
        self.lbl_skills = ctk.CTkLabel(self.row4b, text="Skills:", width=80, anchor="w")
        self.lbl_skills.pack(side="left")
        self.skills_entry = ctk.CTkEntry(self.row4b, height=28, placeholder_text="Keywords, separated by comma...")
        self.skills_entry.pack(side="left", fill="x", expand=True)

        # Apply Context Menu to all inputs (including description)
        for widget in [self.title_entry, self.company_entry, self.location_entry, self.salary_min_entry, self.salary_max_entry, self.skills_entry]:
            add_context_menu(widget)

        # 5. Global metadata save button
        self.save_meta_btn = ctk.CTkButton(self.meta_editor, text="Save Information Changes", 
                                        fg_color="#4CAF50", hover_color="#388E3C",
                                        command=self.save_all_meta)
        self.save_meta_btn.pack(fill="x", pady=10, padx=10)

        # Kanban/Application Section
        self.app_frame = ctk.CTkFrame(self.detail_scroll)
        self.app_frame.pack(fill="x", pady=10, padx=5)

        # 1. Action Row (Now on top for easier access)
        self.actions_row = ctk.CTkFrame(self.app_frame, fg_color="transparent")
        self.actions_row.grid(row=0, column=0, columnspan=2, padx=10, pady=5, sticky="ew")

        # 2. Documents Section (Hidden for search_result status)
        self.docs_grid_frame = ctk.CTkFrame(self.app_frame, fg_color="transparent")
        self.docs_grid_frame.grid(row=1, column=0, columnspan=2, padx=1, pady=1, sticky="nsew")

        # Left side: My Documents
        self.left_docs_frame = ctk.CTkFrame(self.docs_grid_frame, fg_color="transparent")
        self.left_docs_frame.grid(row=0, column=0, padx=10, pady=5, sticky="nsew")
        self.docs_grid_frame.grid_columnconfigure(0, weight=1)

        self.lbl_my_docs = ctk.CTkLabel(self.left_docs_frame, text=texts.get("application_docs", "My Documents:"), font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_my_docs.pack(anchor="w", pady=(0, 5))

        self.my_docs_list = ctk.CTkFrame(self.left_docs_frame, fg_color="transparent")
        self.my_docs_list.pack(fill="x")

        self.add_my_doc_btn = ctk.CTkButton(self.left_docs_frame, text=texts.get("add_doc", "+ Add Document"), height=24, font=ctk.CTkFont(size=11), 
                                          command=lambda: self.add_document_ui("app"))
        self.add_my_doc_btn.pack(fill="x", pady=5)

        # Right side: Employer Responses
        self.right_docs_frame = ctk.CTkFrame(self.docs_grid_frame, fg_color="transparent")
        self.right_docs_frame.grid(row=0, column=1, padx=10, pady=5, sticky="nsew")
        self.docs_grid_frame.grid_columnconfigure(1, weight=1)

        self.lbl_resp_docs = ctk.CTkLabel(self.right_docs_frame, text=texts.get("response_docs", "Responses:"), font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_resp_docs.pack(anchor="w", pady=(0, 5))

        self.resp_docs_list = ctk.CTkFrame(self.right_docs_frame, fg_color="transparent")
        self.resp_docs_list.pack(fill="x")

        self.add_resp_doc_btn = ctk.CTkButton(self.right_docs_frame, text=texts.get("add_doc", "+ Add Response"), height=24, font=ctk.CTkFont(size=11),
                                           command=lambda: self.add_document_ui("resp"))
        self.add_resp_doc_btn.pack(fill="x", pady=5)

        # Define buttons in Action Row
        self.apply_btn = ctk.CTkButton(self.actions_row, text=texts.get("set_applied", "Mark as Applied"), fg_color="blue", command=lambda: self.move_to_status("applied"))
        self.apply_btn.pack(side="left", fill="x", expand=True, padx=(0, 2))
        
        self.btn_resp_received = ctk.CTkButton(self.actions_row, text=texts.get("response_received", "Got Response"), fg_color="#FF9800", 
                                              command=lambda: self.move_to_status("response_received"))
        self.btn_resp_received.pack(side="left", fill="x", expand=True, padx=(2, 2))

        self.btn_interview = ctk.CTkButton(self.actions_row, text=texts.get("interview", "Interview"), fg_color="#2ecc71", 
                                              command=lambda: self.move_to_status("interview"))
        self.btn_interview.pack(side="left", fill="x", expand=True, padx=(2, 0))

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

        self.paste_desc_btn = ctk.CTkButton(self.desc_header_frame, text="📋 Paste", 
                                          width=80, height=24, font=ctk.CTkFont(size=11),
                                          fg_color="transparent", text_color=("#808080", "#A0A0A0"),
                                          command=lambda: self.paste_to_widget(self.detail_text))
        self.paste_desc_btn.pack(side="right", padx=10)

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
        # STABILITY: Re-fetch the latest data from DB using signature or ID 
        # to prevent ID mismatch (#103 vs #104) due to background updates
        sig = vacancy.get('signature')
        v_id = vacancy.get('id')
        
        # Simple lookup in DB
        with sqlite3.connect(self.db_manager.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            if v_id: cursor.execute("SELECT * FROM vacancies WHERE id = ?", (v_id,))
            else: cursor.execute("SELECT * FROM vacancies WHERE signature = ?", (sig,))
            row = cursor.fetchone()
            if row: 
                vacancy = dict(row) # Updated fresh version

        self.current_vacancy = vacancy
        self.list_view.pack_forget()
        self.detail_view.pack(fill="both", expand=True)
        
        lang = self.master.lang
        texts = TRANSLATIONS.get(lang, TRANSLATIONS["EN"])

        # Update static labels and buttons for localization
        self.translate_btn.configure(text=texts.get("translate", "Translate"))
        self.extract_skills_btn.configure(text=texts.get("find_skills", "Find Skills"))
        self.save_meta_btn.configure(text=texts.get("save_changes", "Save Changes"))
        self.lbl_title.configure(text=texts.get("title", "Title:"))
        self.lbl_company.configure(text=texts.get("company", "Company:"))
        self.lbl_location.configure(text=texts.get("location", "Location:"))
        self.lbl_salary_min.configure(text=texts.get("salary_min", "Salary (Min):"))
        self.lbl_salary_max.configure(text=texts.get("salary_max", "Salary (Max):"))
        self.lbl_skills.configure(text=texts.get("skills", "Skills:"))
        self.save_desc_btn.configure(text=texts.get("save_desc", "Save Description"))
        self.desc_label.configure(text=texts.get("description", "Description"))

        # 1. Headline
        title = vacancy.get('title', 'Unknown Title')
        company = fix_mojibake(str(vacancy.get('company', 'Unknown')))
        self.vacancy_title_label.configure(text=f"{title}")
        
        # 2. Populate information editor fields
        v_sys_id = vacancy.get('id', '???')
        self.id_label.configure(text=f"{texts['system_id']} #{v_sys_id}")
        
        date_str = vacancy.get('last_seen') or vacancy.get('created') or "Unknown"
        platform_info = f"{texts['found_on']} {vacancy.get('source', '').upper()} | Seen: {date_str[:10]}"
        self.created_label.configure(text=platform_info)

        # Title entry
        self.title_entry.delete(0, "end")
        self.title_entry.insert(0, title)

        # Company entry
        self.company_entry.delete(0, "end")
        self.company_entry.insert(0, company)

        # Location entry
        self.location_entry.delete(0, "end")
        self.location_entry.insert(0, vacancy.get('location', ''))

        # Salary entries (handle None and NaN)
        self.salary_min_entry.delete(0, "end")
        s_min = vacancy.get('salary_min')
        if s_min and not pd.isna(s_min): 
            try: self.salary_min_entry.insert(0, str(int(float(s_min))))
            except: pass

        self.salary_max_entry.delete(0, "end")
        s_max = vacancy.get('salary_max')
        if s_max and not pd.isna(s_max): 
            try: self.salary_max_entry.insert(0, str(int(float(s_max))))
            except: pass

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
        
        # Draw and Load Documents
        self.update_docs_displays()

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
        self.detail_text.tag_config("important", foreground="#1f538d")
        self.detail_text.tag_config("salary", foreground="green")
        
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
        """Deprecated: use add_document_ui instead."""
        self.add_document_ui("app")

    def add_document_ui(self, doc_type):
        """Standard file dialog to add a document to the current vacancy."""
        if not self.current_vacancy: return
        file_path = filedialog.askopenfilename()
        if not file_path: return

        import json
        field = "app_docs" if doc_type == "app" else "resp_docs"
        current_json = self.current_vacancy.get(field, "[]")
        try:
            docs = json.loads(current_json) if current_json else []
        except: docs = []
        
        if file_path not in docs:
            docs.append(file_path)
            self.current_vacancy[field] = json.dumps(docs)
            # Auto-save to SQLite immediately for documents
            if self.active_profile:
                self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])
            self.update_docs_displays()

    def update_docs_displays(self):
        """Redraws the lists of associated documents."""
        if not self.current_vacancy: return
        import json
        
        lang = getattr(self.master, 'lang', "UA")
        texts = TRANSLATIONS.get(lang, TRANSLATIONS["UA"])

        # 0. Show/Hide based on status to save space
        status = self.current_vacancy.get("status", "search_result")
        if status == "search_result":
            self.docs_grid_frame.grid_remove()
        else:
            self.docs_grid_frame.grid()

        # 1. Clear current displays
        for child in self.my_docs_list.winfo_children(): child.destroy()
        for child in self.resp_docs_list.winfo_children(): child.destroy()

        # 2. Draw Application Docs
        app_docs_json = self.current_vacancy.get("app_docs", "[]")
        try: app_docs = json.loads(app_docs_json) if app_docs_json else []
        except: app_docs = []
        
        for i, path in enumerate(app_docs):
            self._add_doc_row(self.my_docs_list, path, "app", i, texts)

        # 3. Draw Response Docs
        resp_docs_json = self.current_vacancy.get("resp_docs", "[]")
        try: resp_docs = json.loads(resp_docs_json) if resp_docs_json else []
        except: resp_docs = []
        
        for i, path in enumerate(resp_docs):
            self._add_doc_row(self.resp_docs_list, path, "resp", i, texts)

        # 4. Ultra-Dynamic Visibility: Hide the Replies column if empty for early stages
        if status != "search_result":
            # If we are in Wishlist/Applied but have no replies, hide the right column to give more space to the left one
            if len(resp_docs) == 0 and status in ["wishlist", "applied"]:
                self.right_docs_frame.grid_remove()
                self.docs_grid_frame.grid_columnconfigure(1, weight=0) # Collapsed
            else:
                self.right_docs_frame.grid()
                self.docs_grid_frame.grid_columnconfigure(1, weight=1) # Expanded
            
            # Hide Personal Docs only if empty and we have responses? 
            # No, usually My Docs should be visible for Wishlist/Applied to allow adding.
            if len(app_docs) == 0 and status not in ["wishlist", "applied"]:
                # If we have a response received but NO application docs (maybe manually added status?), hide it
                if len(resp_docs) > 0:
                    self.left_docs_frame.grid_remove()
                    self.docs_grid_frame.grid_columnconfigure(0, weight=0)
            else:
                self.left_docs_frame.grid()
                self.docs_grid_frame.grid_columnconfigure(0, weight=1)

    def _add_doc_row(self, parent, path, doc_type, index, texts):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=1)
        
        name = os.path.basename(path)
        lbl = ctk.CTkLabel(row, text=name, font=ctk.CTkFont(size=11), anchor="w")
        lbl.pack(side="left", fill="x", expand=True)

        # Open button
        btn_open = ctk.CTkButton(row, text="📂", width=24, height=22, fg_color="transparent", 
                               hover_color=("#D0D0D0", "#3D3D3D"),
                               command=lambda p=path: os.startfile(p) if os.name == 'nt' else webbrowser.open(f'file://{p}'))
        btn_open.pack(side="left", padx=2)

        # Delete button
        btn_del = ctk.CTkButton(row, text="✕", width=22, height=22, fg_color="transparent", 
                               text_color="gray", hover_color=("#FFCCCC", "#552222"),
                               command=lambda dt=doc_type, idx=index: self.remove_document(dt, idx))
        btn_del.pack(side="left")

    def remove_document(self, doc_type, index):
        if not self.current_vacancy: return
        import json
        field = "app_docs" if doc_type == "app" else "resp_docs"
        docs = json.loads(self.current_vacancy.get(field, "[]"))
        if 0 <= index < len(docs):
            docs.pop(index)
            self.current_vacancy[field] = json.dumps(docs)
            if self.active_profile:
                self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])
            self.update_docs_displays()

    def move_to_status(self, status):
        """Moves current vacancy to a new status (e.g. response_received)."""
        if not self.current_vacancy or not self.active_profile: return
        self.current_vacancy["status"] = status
        # First seen / last seen / etc handled by DB manager
        self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])
        
        # Mark other tabs as needing refresh
        if hasattr(self.master, "dashboard_tab"):
            self.master.dashboard_tab.mark_stale()
            
        lang = getattr(self.master, 'lang', "UA")
        texts = TRANSLATIONS.get(lang, TRANSLATIONS["UA"])
        messagebox.showinfo("Status Updated", f"Status changed to: {texts.get(status, status)}")
        
        # Immediate UI refresh in this tab
        self.update_docs_displays()

    def open_url(self):
        if self.current_vacancy and self.current_vacancy.get("url"):
            webbrowser.open(self.current_vacancy["url"])

    def paste_to_widget(self, widget):
        """Helper to paste clipboard content directly into a CTK input widget with smart splitting for salaries."""
        try:
            text = self.clipboard_get().strip()
            if not text: return

            # SMARTER SALARY PASTE: If pasting into a salary field and it contains a range
            if widget in [self.salary_min_entry, self.salary_max_entry]:
                # Heuristic: split by common range separators
                parts = re.split(r'\s*[-–—то]\s*', text)
                if len(parts) >= 2:
                    # Extract only numbers from the parts
                    def clean_num(s): return "".join(filter(str.isdigit, s))
                    v1, v2 = clean_num(parts[0]), clean_num(parts[1])
                    if v1 and v2:
                        self.salary_min_entry.delete(0, "end")
                        self.salary_min_entry.insert(0, v1)
                        self.salary_max_entry.delete(0, "end")
                        self.salary_max_entry.insert(0, v2)
                        return

            if isinstance(widget, ctk.CTkEntry):
                if widget in [self.salary_min_entry, self.salary_max_entry]:
                    # Just numbers for salary
                    text = "".join(filter(str.isdigit, text))
                widget.delete(0, "end")
                widget.insert(0, text)
            elif isinstance(widget, ctk.CTkTextbox):
                widget.insert("insert", text)
        except Exception as e:
            print(f"Paste error: {e}")
            pass

    def smart_paste_salary(self):
        """Extracts salary range from clipboard and fills BOTH min and max fields."""
        try:
            from description_manager import DescriptionManager
            text = self.clipboard_get().strip()
            if not text: return
            
            dm = DescriptionManager()
            # This uses our improved logic with commas and different range characters
            v1, v2 = dm.extract_salary_from_text(text)
            
            if v1 and v2:
                # Use str(int(v)) to remove decimals if they are .0
                self.salary_min_entry.delete(0, "end")
                self.salary_min_entry.insert(0, str(int(v1)))
                self.salary_max_entry.delete(0, "end")
                self.salary_max_entry.insert(0, str(int(v2)))
            else:
                # Fallback: maybe it's just one number or something we missed
                # Let's try to extract any numbers present
                nums = re.findall(r'\d{3,}(?:[.,]\d+)?', text.replace(' ', '').replace(',', ''))
                if nums:
                    self.salary_min_entry.delete(0, "end")
                    self.salary_min_entry.insert(0, nums[0])
                    if len(nums) > 1:
                        self.salary_max_entry.delete(0, "end")
                        self.salary_max_entry.insert(0, nums[1])
        except Exception as e:
            pass

    def smart_paste_from_clipboard(self):
        """Extracts Title, Company, Location, and Salary from a clipboard block."""
        try:
            text = self.clipboard_get().strip()
            if not text:
                return

            from description_manager import DescriptionManager
            dm = DescriptionManager()
            extracted = dm.parse_header_block(text)
            
            count = 0
            if extracted.get("title") and self.current_vacancy:
                # Update title in card and editor
                self.current_vacancy["title"] = extracted["title"]
                self.vacancy_title_label.configure(text=extracted["title"])
                count += 1
            
            if extracted.get("company"):
                self.company_entry.delete(0, "end")
                self.company_entry.insert(0, extracted["company"])
                count += 1
                
            if extracted.get("location"):
                self.location_entry.delete(0, "end")
                self.location_entry.insert(0, extracted["location"])
                count += 1
                
            if extracted.get("salary_min"):
                self.salary_min_entry.delete(0, "end")
                self.salary_min_entry.insert(0, str(int(extracted["salary_min"])))
                self.salary_max_entry.delete(0, "end")
                self.salary_max_entry.insert(0, str(int(extracted["salary_max"])))
                count += 1

            lang = getattr(self.master, 'lang', "UA")
            texts = TRANSLATIONS.get(lang, TRANSLATIONS["UA"])
            
            if count > 0:
                msg = texts.get("smart_paste_success", "Extracted {0} fields.").format(count)
                messagebox.showinfo("Smart Paste", msg)
            else:
                msg = texts.get("smart_paste_fail", "Could not find any clear data in the clipboard.")
                messagebox.showwarning("Smart Paste", msg)
                
        except Exception as e:
            print(f"Smart paste error: {e}")
            pass

    def extract_meta_from_description(self):
        """Extracts missing metadata from the current description text."""
        try:
            content = self.detail_text.get("1.0", "end").strip()
            if not content: return

            from description_manager import DescriptionManager
            dm = DescriptionManager()
            extracted = dm.parse_header_block(content) # Re-use same parser
            
            # Specifically focus on filling fields that are empty or equal "Manual"
            curr_comp = self.company_entry.get().strip()
            curr_loc = self.location_entry.get().strip()
            curr_min = self.salary_min_entry.get().strip()
            
            count = 0
            if extracted.get("company") and (not curr_comp or curr_comp.lower() == "manual"):
                self.company_entry.delete(0, "end")
                self.company_entry.insert(0, extracted["company"])
                count += 1
            if extracted.get("location") and (not curr_loc or curr_loc.lower() == "manual"):
                self.location_entry.delete(0, "end")
                self.location_entry.insert(0, extracted["location"])
                count += 1
            if extracted.get("salary_min") and (not curr_min or curr_min in ["0", "None"]):
                self.salary_min_entry.delete(0, "end")
                self.salary_min_entry.insert(0, str(int(extracted["salary_min"])))
                self.salary_max_entry.delete(0, "end")
                self.salary_max_entry.insert(0, str(int(extracted["salary_max"])))
                count += 1
                
            if count > 0:
                lang = getattr(self.master, 'lang', "UA")
                texts = TRANSLATIONS.get(lang, TRANSLATIONS["UA"])
                messagebox.showinfo("Extraction", texts.get("smart_paste_success", "Extracted {0} fields.").format(count))
        except: pass

    def save_all_meta(self):
        """Saves edited metadata from entries back to DB."""
        if not self.current_vacancy or not self.active_profile: return
        
        new_title = self.title_entry.get().strip()
        new_company = self.company_entry.get().strip()
        new_location = self.location_entry.get().strip()
        new_min = self.salary_min_entry.get().strip()
        new_max = self.salary_max_entry.get().strip()
        new_skills = self.skills_entry.get().strip()

        if not new_title or not new_company or not new_location:
            messagebox.showwarning("Incomplete Data", "Title, Company and Location cannot be empty.")
            return

        # Update object and Headline in UI
        self.current_vacancy["title"] = new_title
        self.vacancy_title_label.configure(text=new_title)
        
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
        # Allow clearing translation but warn if original description is cleared
        if not new_desc and not getattr(self, "is_showing_translation", False):
            if not messagebox.askyesno("Empty Content", "Clear original description? This cannot be undone easily."):
                return

        # Update object (save to proper field based on whether we are viewing translation)
        if getattr(self, "is_showing_translation", False):
            self.current_vacancy["translated_description"] = new_desc if new_desc else None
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

    def clean_description(self, text):
        """Basic cleaning of job description text."""
        if not text: return ""
        # Remove multiple newlines
        text = re.sub(r'\n{3,}', '\n\n', text)
        # Remove excessive spaces
        text = re.sub(r' {2,}', ' ', text)
        return text.strip()

    def _update_fetched_desc(self, desc):
        """Updates the description in memory and DB, and tries to extract metadata like salary/skills."""
        if not self.current_vacancy or not self.active_profile: return
        
        # Don't save errors or 'nan' to the DB! (Prevents losing previous good data)
        if not desc or str(desc).lower() == "nan" or desc.startswith("ERR_") or desc.startswith("COULD NOT FETCH") or desc.startswith("FAILED TO FETCH") or desc.startswith("Error during fallback"):
            self.detail_text.delete("1.0", "end")
            self.detail_text.insert("end", desc if desc else "No description found.") # Show to user, but don't commit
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
            
            # Update salary if current fields are empty OR if they contain 0
            current_min = self.salary_min_entry.get().strip()
            current_max = self.salary_max_entry.get().strip()
            
            if s_min and (not current_min or current_min == "0"):
                self.salary_min_entry.delete(0, "end")
                self.salary_min_entry.insert(0, str(int(s_min)))
                self.current_vacancy["salary_min"] = s_min
            if s_max and (not current_max or current_max == "0"):
                self.salary_max_entry.delete(0, "end")
                self.salary_max_entry.insert(0, str(int(s_max)))
                self.current_vacancy["salary_max"] = s_max
                
            # Update skills if current field is empty or has very few skills
            current_skills = self.skills_entry.get().strip()
            if not current_skills or current_skills.count(',') < 2:
                from skill_extractor import SkillExtractor
                extractor = SkillExtractor()
                new_skills_list = extractor.extract_from_text(desc)
                if new_skills_list:
                    new_skills_str = ", ".join(new_skills_list)
                    self.skills_entry.delete(0, "end")
                    self.skills_entry.insert(0, new_skills_str)
                    self.current_vacancy["extracted_skills"] = new_skills_str
            
            # Auto-save changes to DB
            self.db_manager.save_vacancies([self.current_vacancy], self.active_profile['id'])
            
        except Exception as ex:
            print(f"Metadata extraction error: {ex}")

        self.highlight_keywords()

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
        stored_translation = self.current_vacancy.get("translated_description")
        if stored_translation and str(stored_translation).lower() != "nan":
            self.detail_text.delete("1.0", "end")
            self.detail_text.insert("end", stored_translation)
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
        """Extracts skills from the original description text, even if translation is shown."""
        if not self.current_vacancy: return
        
        # Always use original description and title for better accuracy
        orig_desc = self.current_vacancy.get("description", "").strip()
        orig_title = self.current_vacancy.get("title", "").strip()
        full_text = f"{orig_title}\n{orig_desc}"

        if not orig_desc or len(orig_desc) < 20: 
            messagebox.showwarning("No Content", "Description is too short to analyze.")
            return

        self.extract_skills_btn.configure(state="disabled", text="Analyzing...")
        
        def run_analysis():
            try:
                # Use the refactored SkillExtractor
                extractor = SkillExtractor()
                found_skills_list = extractor.extract_from_text(full_text)
                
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
        # Apply simplify_title to remove genres (m/w/d) etc.
        raw_title = vacancy.get('title', 'Unknown Title')
        cleaned_title = simplify_title(raw_title, company, location)
        
        title_lbl = ctk.CTkLabel(content_frame, text=cleaned_title, 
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

    def move_to_status(self, new_status):
        """Unified method for state transitions."""
        if not self.current_vacancy or not self.active_profile: return
        
        # Capture current metadata before moving
        self.current_vacancy["company"] = self.company_entry.get().strip()
        self.current_vacancy["location"] = self.location_entry.get().strip()
        self.current_vacancy["description"] = self.detail_text.get("1.0", "end").strip()
        
        old_status = self.current_vacancy.get("status", "search_result")
        self.current_vacancy["status"] = new_status
        
        # Add timestamp for the transition if it doesn't exist
        field_map = {
            "applied": "applied_date",
            "response_received": "response_date",
            "interview": "interview_date",
            "offer": "offer_date"
        }
        if new_status in field_map:
            self.current_vacancy[field_map[new_status]] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        self.db_manager.save_vacancies([self.current_vacancy], self.active_profile["id"])
        
        # Refresh UI
        self.update_docs_displays()
        
        # UI Feedback
        lang = getattr(self.master, 'lang', 'UA')
        titles = {"applied": "Applied", "response_received": "Response Received", "interview": "Interview Scheduled"}
        msg = f"Status updated to: {titles.get(new_status, new_status)}"
        messagebox.showinfo("Status Update", msg)

    def toggle_scraping(self):
        if not getattr(self.master, 'is_verified', False):
            messagebox.showwarning("Unverified", "This feature is only available in the official version from GitHub.")
            return

        if not self.is_running:
            self.start_scraping()
        else:
            self.stop_scraping()

    def start_scraping(self):
        # Gathering settings
        sources = self.ms_sources.get_selected()
        
        # --- StepStone Safety Logic ---
        if "StepStone" in sources:
            import time
            app_settings = self.config_manager.get_app_settings()
            last_ss = app_settings.get("last_stepstone_search_ts", 0)
            now = time.time()
            
            # Recommendation: 15 minutes (900 seconds)
            if (now - last_ss) < 900:
                elapsed_min = int((now - last_ss) // 60)
                msg = f"StepStone search was performed {elapsed_min} minutes ago.\n\n" \
                      "Searching too often might lead to a temporary IP block (403 Forbidden).\n\n" \
                      "Recommended interval: 15 minutes.\n" \
                      "Do you want to continue StepStone search anyway?"
                
                # Custom silent dialog
                if not messagebox.askyesno("StepStone Caution", msg, master=self.master):
                    # Filter out StepStone for this specific run
                    sources = [s for s in sources if s != "StepStone"]
                    if not sources: return # Abort if only StepStone was selected

            # Update last search timestamp
            self.config_manager.save_app_settings({"last_stepstone_search_ts": now})

        self.is_running = True
        self.search_btn.configure(text="CANCEL / STOP", fg_color="#D32F2F", hover_color="#B71C1C")
        self.progress_bar.set(0)
        
        roles = self.ms_roles.get_selected()
        levels = self.ms_levels.get_selected()
        # use the potentially filtered sources
        countries = self.ms_countries.get_selected()
        cities = self.ms_cities.get_selected()
        app_settings = self.config_manager.get_app_settings()
        
        try:
            limit = int(app_settings.get("session_limit", 10))
        except (ValueError, TypeError):
            limit = 10
        
        # Start thread with modified sources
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

        # Updated default to 'Deutschland' for better compatibility with German sources (esp. AA)
        search_locations = [normalize_location(c) for c in cities] if cities else ["Deutschland"]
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
                    if "stepstone" in source_name.lower():
                        status_text = f"Polite scan: {q} on StepStone..."
                    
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
                            import random
                            time.sleep(random.uniform(4, 8)) # Be human-like for StepStone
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
                                    # Hard filter: if cities were selected, the found location MUST contain 
                                    # at least one of the selected city names.
                                    loc_lower = location.lower()
                                    if not any(c.lower() in loc_lower for c in cities):
                                        # Skip far-away "sponsored" results (e.g. Hamburg result in Munich search)
                                        continue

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
        # Verification check
        is_verified = getattr(self.master, 'is_verified', False)
        if not is_verified:
            messagebox.showwarning("Unverified", "Adding vacancies by URL is restricted in the unverified version.")
            return

        lang = getattr(self.master, 'lang', "UA")
        texts = TRANSLATIONS.get(lang, TRANSLATIONS["UA"])
        
        # 1. Custom URL Input Modal which supports context menus and paste buttons
        modal = ctk.CTkToplevel(self)
        modal.title(texts.get("url_modal_title", "Add Vacancy"))
        modal.geometry("500x200")
        modal.resizable(False, False)
        modal.transient(self) # Keep on top of main window
        modal.grab_set()      # Make it modal
        
        # Center the modal
        modal.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (modal.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (modal.winfo_height() // 2)
        modal.geometry(f"+{x}+{y}")

        ctk.CTkLabel(modal, text=texts.get("enter_url", "Enter vacancy URL:"), font=ctk.CTkFont(size=13, weight="bold")).pack(pady=(20, 5))
        
        url_entry = ctk.CTkEntry(modal, width=440, height=30, placeholder_text="https://...")
        url_entry.pack(padx=20, pady=5)
        add_context_menu(url_entry)
        url_entry.focus_set()

        def on_add():
            url = url_entry.get().strip()
            if url and url.startswith("http"):
                modal.destroy()
                self._process_url_addition(url)
            else:
                messagebox.showwarning("Invalid Link", "Please enter a valid URL starting with http/https")

        # Paste from clipboard button
        def on_paste_and_add():
            try:
                paste_text = self.clipboard_get().strip()
                if paste_text.startswith("http"):
                    url_entry.delete(0, "end")
                    url_entry.insert(0, paste_text)
                    on_add() # Trigger immediate addition
                else:
                    messagebox.showwarning("Clipboard Warning", "Clipboard does not contain a valid URL starting with http")
            except: pass

        btn_frame = ctk.CTkFrame(modal, fg_color="transparent")
        btn_frame.pack(pady=15)

        # Clearer Paste & Add button
        self.paste_add_btn = ctk.CTkButton(btn_frame, text=texts.get("paste_and_add", "Paste & Add"), 
                                          width=140, fg_color="#FF9800", hover_color="#F57C00",
                                          command=on_paste_and_add)
        self.paste_add_btn.pack(side="left", padx=5)
        
        ctk.CTkButton(btn_frame, text=texts.get("add_item", "Add Link"), width=120, command=on_add).pack(side="left", padx=5)
        ctk.CTkButton(btn_frame, text=texts.get("cancel", "Cancel"), width=80, fg_color="gray", command=modal.destroy).pack(side="left", padx=5)

        # Allow Enter key to trigger Add
        modal.bind("<Return>", lambda e: on_add())
        modal.bind("<Escape>", lambda e: modal.destroy())

    def _process_url_addition(self, url):
        """Logic to create a placeholder and start background refinement."""
        import hashlib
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
                last_part = path_parts[-1]
                if not re.search(r'\d{5,}', last_part):
                    title = last_part.replace("-", " ").replace("_", " ").capitalize()
        except:
            pass
        
        display_company = source
        if source.lower() in ["stepstone", "xing", "adzuna"]:
            display_company = "..."
        
        # Create a simple vacancy object
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        profile_id = self.active_profile.get('id') if self.active_profile else None
        
        # STABILITY: Use a unique placeholder signature based on URL 
        # to avoid collisions and keep ID stable during refinement
        url_hash = hashlib.md5(url.encode()).hexdigest()[:10]
        signature = f"manual_{url_hash}"
        
        vacancy = {
            "signature": signature,
            "api_id": f"manual_{int(datetime.now().timestamp())}",
            "title": title,
            "company": display_company,
            "location": "Manual",
            "country_api": "manual",
            "salary_min": 0,
            "salary_max": 0,
            "description": f"Target URL: {url}\n\nAdded manually via link. Click 'Fetch Description' to update data.",
            "created": now,
            "url": url,
            "source": source.lower(),
            "status": "search_result",
            "is_active": 1,
            "first_seen": now,
            "last_seen": now,
            "profile_id": profile_id
        }
        
        # Save to DB - this will assign the ID to the vacancy dict
        self.db_manager.save_vacancies([vacancy], profile_id=profile_id)
        
        # Update UI local list
        if hasattr(self, 'found_vacancies'):
            self.found_vacancies.insert(0, vacancy)
            self.known_signatures.add(signature)

        # Show in UI (at top)
        self.add_vacancy_card(vacancy, is_new=True)
        
        # Try to fetch real title in background
        threading.Thread(target=self._refine_manual_vacancy, args=(vacancy, signature), daemon=True).start()

    def _refine_manual_vacancy(self, vacancy, old_signature):
        # Try to fetch page title and meta
        try:
            import requests
            from bs4 import BeautifulSoup
            from description_manager import DescriptionManager
            from data_utils import simplify_title, get_job_signature
            
            dm = DescriptionManager(db_path=self.db_manager.db_path)
            headers = dm.get_headers(vacancy['url'])
            
            # StepStone specific fix - they check Referer and User-Agent
            if 'stepstone' in vacancy['url']:
                headers['Referer'] = 'https://www.google.com/'
                headers['Accept-Language'] = 'de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7'
                headers['Sec-Fetch-Dest'] = 'document'
                headers['Sec-Fetch-Mode'] = 'navigate'
                headers['Sec-Fetch-Site'] = 'cross-site'
            
            # Use random delay to seem more human
            import random
            time.sleep(random.uniform(2.0, 4.0))

            response = requests.get(vacancy["url"], headers=headers, timeout=15)
            if response.status_code == 200:
                html_text = response.text
                # Better check for blocking:
                if len(html_text) < 5000 or any(x in html_text.lower() for x in ["security check", "captcha", "distil", "incapsula"]):
                    from utils.logger import logger
                    logger.log(f"Manual refinement BLOCKED by Anti-Bot: {vacancy['url']}", "WARNING")
                    # Fallback metadata from URL and meta only
                    soup = BeautifulSoup(html_text, 'html.parser')
                    meta_title = soup.find('meta', property='og:title')
                    if meta_title: vacancy["title"] = simplify_title(meta_title.get('content', '').split('|')[0])
                    # Re-save even if blocked to at least update title from meta
                    self.db_manager.delete_vacancy_permanently(old_signature)
                    self.db_manager.save_vacancies([vacancy], profile_id=vacancy.get('profile_id'))
                    self.after(0, self.restore_previous_results)
                    return

                soup = BeautifulSoup(html_text, 'html.parser')
                
                # 1. Scraping full content using our engine
                extracted_data = None
                
                if 'stepstone' in vacancy['url']:
                    extracted_data = dm.scrape_stepstone(response.text)
                elif 'xing.com' in vacancy['url']:
                    extracted_data = dm.scrape_xing(response.text)
                else:
                    extracted_data = dm.scrape_json_ld(response.text)

                # 2. Extract better title if possible
                real_title = None
                h1 = soup.find('h1')
                if h1:
                    real_title = h1.get_text(strip=True)
                
                if not real_title or len(real_title) < 5:
                    real_title = soup.title.string if soup.title else None
                
                if real_title:
                    # Apply cleaning to remove (m/w/d) etc.
                    real_title = re.sub(r'\s+[|\-–].*$', '', real_title).strip()
                    vacancy["title"] = simplify_title(real_title)

                # 3. Update extracted data
                if extracted_data:
                    if extracted_data.get('description'):
                        vacancy['description'] = extracted_data['description']
                    
                    # Update Company & Location if available in extracted data
                    if extracted_data.get('company') and extracted_data['company'] != "Manual":
                        vacancy['company'] = extracted_data['company']
                    if extracted_data.get('location') and extracted_data['location'] != "Manual":
                        vacancy['location'] = extracted_data['location']

                    # Try to extract salary 
                    if not extracted_data.get('salary_min') or extracted_data.get('salary_min') == 0:
                        s_min, s_max = dm.extract_salary_from_text(vacancy['description'])
                        if s_min:
                            vacancy['salary_min'] = s_min
                            vacancy['salary_max'] = s_max
                    else:
                        vacancy['salary_min'] = extracted_data['salary_min']
                        vacancy['salary_max'] = extracted_data['salary_max']

                # 4. Try to improve company and location if they are placeholders
                if vacancy["company"] == "Manual" or "." in vacancy["company"]:
                    # Try to find common company markers on pages
                    # StepStone or Xing specific or general meta
                    meta_company = soup.find('meta', property='og:site_name') or \
                                   soup.find('meta', property='og:title')
                    if meta_company:
                        c_text = meta_company.get('content', '').split('|')[0].strip()
                        if c_text and len(c_text) > 2: vacancy["company"] = c_text
                
                if vacancy["location"] == "Manual":
                    # Look for location markers (StepStone uses specific data-tests)
                    loc_elem = soup.find('div', {'data-test': 'job-details-location'}) or \
                               soup.find('span', class_=re.compile(r'location|Address|Ort', re.I))
                    if loc_elem:
                        l_text = loc_elem.get_text(" ", strip=True)
                        if l_text: vacancy["location"] = l_text

                # 5. Critical: Re-calculate signature with new real data
                new_signature = get_job_signature(vacancy["title"], vacancy["company"], vacancy["location"])
                v_sys_id = vacancy.get('id')
                
                # Replace placeholder with real record keeping the SAME system ID
                with sqlite3.connect(self.db_manager.db_path) as conn:
                    cursor = conn.cursor()
                    
                    # Check if another record already has this new real signature
                    cursor.execute("SELECT id FROM vacancies WHERE signature = ? AND id != ?", (new_signature, v_sys_id))
                    existing = cursor.fetchone()
                    
                    if existing:
                        # Collision: this vacancy was already in our DB (maybe from a scrape)
                        # Remove our current manual placeholder and redirect to the existing one
                        cursor.execute("DELETE FROM vacancies WHERE id = ?", (v_sys_id,))
                        conn.commit()
                        self.after(0, self.restore_previous_results)
                        return

                    # No collision: Update placeholder with real data
                    cursor.execute("""
                        UPDATE vacancies SET 
                            signature = ?, 
                            title = ?, 
                            company = ?, 
                            location = ?, 
                            description = ?,
                            salary_min = ?,
                            salary_max = ?
                        WHERE id = ?
                    """, (
                        new_signature, vacancy["title"], vacancy["company"], vacancy["location"],
                        vacancy["description"], vacancy.get('salary_min', 0), vacancy.get('salary_max', 0),
                        v_sys_id
                    ))
                    conn.commit()

                vacancy["signature"] = new_signature
                # Refresh UI so user sees the "Python Developer" instead of "Manual Entry"
                self.after(0, self.restore_previous_results)
                
        except Exception as e:
            from utils.logger import logger
            logger.log(f"Manual refinement error: {e}", "ERROR")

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
        
        self.lbl_my_docs.configure(text=texts.get("application_docs", "My Documents:"))
        self.lbl_resp_docs.configure(text=texts.get("response_docs", "Responses:"))
        self.add_my_doc_btn.configure(text=texts.get("add_doc", "+ Add Document"))
        self.add_resp_doc_btn.configure(text=texts.get("add_doc", "+ Add Response"))
        self.apply_btn.configure(text=texts["set_applied"])
        self.btn_resp_received.configure(text=texts.get("response_received", "Got Response"))
        self.btn_interview.configure(text=texts.get("interview", "Interview"))
        
        # Metadata editor labels
        self.lbl_company.configure(text=texts["company"])
        self.lbl_location.configure(text=texts["location"])
        self.lbl_salary_min.configure(text=texts["salary_min"])
        self.lbl_salary_max.configure(text=texts["salary_max"])
        self.save_meta_btn.configure(text=texts["save_changes"])
        self.desc_label.configure(text=texts.get("description", "Description"))
        self.save_desc_btn.configure(text=texts.get("save_desc", "Save Description"))
        
        # Tooltip-like paste icons
        paste_txt = texts.get("paste", "Paste")
        for btn in [self.paste_comp_btn, self.paste_loc_btn, self.paste_salary_btn]:
            # Keep the Salary one different as it implies "Smart" logic (notebook icon)
            if btn != self.paste_salary_btn:
                btn.configure(text="📋")

        self.paste_desc_btn.configure(text=f"📋 {paste_txt}")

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
