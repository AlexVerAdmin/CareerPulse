import customtkinter as ctk
from utils.translations import TRANSLATIONS
from utils.config_manager import ConfigManager
from tkinter import filedialog
from gui.gui_utils import messagebox
import webbrowser
import os
import csv
import time

class KanbanTab(ctk.CTkFrame):
    def __init__(self, master, db_manager, **kwargs):
        super().__init__(master, **kwargs)
        self.db_manager = db_manager
        self.config_manager = ConfigManager()
        self.active_profile_id = self.config_manager.get_active_profile_id()
        
        # Grid layout for columns
        self.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=24, weight="bold"))
        self.label.grid(row=0, column=0, columnspan=2, padx=20, pady=10, sticky="w")

        # Top Buttons Frame
        self.top_btns = ctk.CTkFrame(self, fg_color="transparent")
        self.top_btns.grid(row=0, column=2, columnspan=3, padx=20, pady=10, sticky="e")

        self.export_btn = ctk.CTkButton(self.top_btns, text="Export CSV", width=100, command=self.export_kanban)
        self.export_btn.pack(side="right", padx=5)

        self.refresh_btn = ctk.CTkButton(self.top_btns, text="Refresh", width=100, command=self.load_data)
        self.refresh_btn.pack(side="right", padx=5)

        self.columns = {}
        # New "response_received" state added between "applied" and "interview"
        self.column_titles = ["wishlist", "applied", "response_received", "interview", "offer", "rejected"]
        
        # Grid layout for columns (update to 6 columns)
        self.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)
        self.grid_rowconfigure(1, weight=1)

        for i, col_key in enumerate(self.column_titles):
            col_frame = ctk.CTkFrame(self)
            col_frame.grid(row=1, column=i, padx=5, pady=5, sticky="nsew")
            
            title_lbl = ctk.CTkLabel(col_frame, text="", font=ctk.CTkFont(size=14, weight="bold"))
            title_lbl.pack(fill="x", pady=5)
            
            scroll_frame = ctk.CTkScrollableFrame(col_frame, fg_color="transparent")
            scroll_frame.pack(fill="both", expand=True)
            
            self.columns[col_key] = {
                "frame": scroll_frame,
                "title_label": title_lbl
            }

    def load_data(self):
        # Update active profile from config
        self.active_profile_id = self.config_manager.get_active_profile_id()
        
        # Clear existing cards
        for col in self.columns.values():
            for child in col["frame"].winfo_children():
                child.destroy()
        
        # Load filtered by profile
        df = self.db_manager.get_vacancies(profile_id=self.active_profile_id, status_list=self.column_titles)
        
        for _, app in df.iterrows():
            status = app.get("status", "wishlist")
            if status in self.columns:
                self.add_app_card(self.columns[status]["frame"], app["signature"], app.to_dict())

    def add_app_card(self, parent, app_id, app):
        card = ctk.CTkFrame(parent, border_width=1)
        card.pack(fill="x", pady=(2, 2), padx=2)
        
        # Header: Title + Delete
        header = ctk.CTkFrame(card, fg_color="transparent", height=20)
        header.pack(fill="x", padx=5, pady=(2, 0))
        
        is_active = app.get("is_active", 1)
        
        from data_utils import simplify_title, fix_mojibake
        nice_title = simplify_title(app.get("title", "Unknown"), 
                                    company=app.get("company"), 
                                    location=app.get("location"))
        
        # Mark inactive in title if needed
        display_title = nice_title if is_active else f"✖ {nice_title}"
        title_color = None if is_active else ("#808080", "#606060")

        title_lbl = ctk.CTkLabel(header, text=display_title, font=ctk.CTkFont(size=11, weight="bold"), 
                               anchor="w", height=15, 
                               text_color=title_color)
        title_lbl.pack(side="left", fill="x", expand=True)
        
        del_btn = ctk.CTkButton(header, text="✕", width=18, height=18, fg_color="transparent", 
                               hover_color=("#E0E0E0", "#404040"), text_color="gray",
                               command=lambda id=app_id: self.delete_entry(id))
        del_btn.pack(side="right")

        company = fix_mojibake(app.get("company", "Unknown"))
        comp_lbl = ctk.CTkLabel(card, text=company, font=ctk.CTkFont(size=10), anchor="w", 
                               height=12, text_color="gray" if is_active else ("#A0A0A0", "#454545"))
        comp_lbl.pack(fill="x", padx=5, pady=(0, 2))
        
        btn_row = ctk.CTkFrame(card, fg_color="transparent", height=20)
        btn_row.pack(fill="x", padx=5, pady=0)
        
        # Open details button
        open_btn = ctk.CTkButton(btn_row, text="🔍", width=25, height=20, font=ctk.CTkFont(size=10),
                                fg_color=("#D0D0D0", "#303030"), text_color=("#000000", "#FFFFFF"),
                                command=lambda a=app: self.show_app_details(a))
        open_btn.pack(side="left", padx=1)

        # Link to files if they exist
        if app.get("resume_path"):
            resume_btn = ctk.CTkButton(btn_row, text="CV", width=25, height=20, font=ctk.CTkFont(size=9), 
                                      command=lambda p=app["resume_path"]: os.startfile(p) if os.path.exists(p) else None)
            resume_btn.pack(side="left", padx=1)

        # Status Dropdown
        status_menu = ctk.CTkOptionMenu(card, values=self.column_titles, height=18, 
                                       font=ctk.CTkFont(size=9),
                                       command=lambda new_status, id=app_id: self.change_status(id, new_status))
        status_menu.set(app.get("status", "wishlist"))
        status_menu.pack(fill="x", padx=5, pady=(2, 4))

    def change_status(self, app_id, new_status):
        self.db_manager.update_vacancy_status(app_id, new_status)
        self.load_data()

    def delete_entry(self, app_id):
        if messagebox.askyesno("Confirm", "Delete this record?"):
            self.db_manager.delete_vacancy_permanently(app_id)
            self.load_data()

    def show_app_details(self, app):
        """Shows full vacancy details using the SearchTab's logic."""
        # Use the master (CareerPulseApp) methods to switch tab and show details
        self.master.select_tab("search")
        self.master.search_tab.show_detail(app)

    def export_kanban(self):
        """Exports all vacancies for the active profile to a CSV file."""
        if not getattr(self.master, 'is_verified', False):
            messagebox.showwarning("Unverified", "Export feature is restricted in the unverified version.")
            return

        self.active_profile_id = self.config_manager.get_active_profile_id()
        df = self.db_manager.get_vacancies(profile_id=self.active_profile_id)
        
        if df.empty:
            messagebox.showinfo("Export", "No data to export.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            initialfile=f"kanban_export_{int(time.time())}.csv"
        )
        
        if file_path:
            try:
                # Select important columns and export
                cols_to_export = [
                    'title', 'company', 'location', 'status', 
                    'salary_min', 'salary_max', 'url', 'added_date', 'applied_date'
                ]
                # Only include columns that exist in the dataframe
                available_cols = [c for c in cols_to_export if c in df.columns]
                
                df[available_cols].to_csv(file_path, index=False, encoding='utf-8-sig')
                messagebox.showinfo("Success", f"Data exported successfully to:\n{file_path}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to export: {str(e)}")

    def update_language(self, lang):
        texts = TRANSLATIONS[lang]
        self.label.configure(text=texts["kanban"])
        self.refresh_btn.configure(text=texts.get("refresh", "Refresh"))
        self.export_btn.configure(text=texts.get("export", "Export CSV"))
        
        for col_key in self.column_titles:
            self.columns[col_key]["title_label"].configure(text=texts[col_key])
            
        self.load_data()
