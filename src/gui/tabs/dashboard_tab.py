import customtkinter as ctk
from utils.translations import TRANSLATIONS
from utils.config_manager import ConfigManager
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import os

class DashboardTab(ctk.CTkFrame):
    def __init__(self, master, db_manager, **kwargs):
        super().__init__(master, **kwargs)
        self.db_manager = db_manager
        self.config_manager = ConfigManager()
        
        # Grid configuration
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Header
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, padx=20, pady=(10, 0), sticky="ew")
        
        self.label = ctk.CTkLabel(self.header_frame, text="", font=ctk.CTkFont(size=24, weight="bold"))
        self.label.pack(side="left")

        self.refresh_btn = ctk.CTkButton(self.header_frame, text="Refresh Data", width=120, command=self.refresh_data)
        self.refresh_btn.pack(side="right", padx=10)

        # Scrollable area for charts
        self.scroll_container = ctk.CTkScrollableFrame(self)
        self.scroll_container.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        self.scroll_container.grid_columnconfigure((0, 1), weight=1)

        # Visualizations placeholders
        self.canvases = []
        self.refresh_data()

    def refresh_data(self):
        """Redraws all charts with the latest data filtered by active profile."""
        for canvas in self.canvases:
            canvas.get_tk_widget().destroy()
        self.canvases = []

        try:
            profile_id = self.config_manager.get_active_profile_id()
            df = self.db_manager.get_vacancies(profile_id=profile_id)
            
            if df.empty:
                self.show_no_data()
                return

            # Plotting logic remains same but uses filtered df
            self.plot_status_funnel(df, row=0, col=0)
            self.plot_top_skills(df, row=0, col=1)
            self.plot_salaries(df, row=1, col=0)
            self.plot_sources(df, row=1, col=1)

        except Exception as e:
            print(f"Dashboard Error: {e}")
            self.show_no_data()

    def plot_status_funnel(self, df, row, col):
        status_counts = df['status'].value_counts()
        # Define order and nice labels
        order = ['wishlist', 'applied', 'interview', 'offer', 'rejected']
        counts = [status_counts.get(s, 0) for s in order]
        labels = [s.capitalize() for s in order]

        fig, ax = plt.subplots(figsize=(5, 4))
        fig.patch.set_facecolor('#2b2b2b' if ctk.get_appearance_mode() == "Dark" else '#dbdbdb')
        ax.set_facecolor('#2b2b2b' if ctk.get_appearance_mode() == "Dark" else '#dbdbdb')
        
        colors = ['#3498db', '#9b59b6', '#f1c40f', '#2ecc71', '#e74c3c']
        bars = ax.bar(labels, counts, color=colors)
        ax.set_title("Application Pipeline", color='white' if ctk.get_appearance_mode() == "Dark" else 'black')
        ax.tick_params(axis='x', colors='white' if ctk.get_appearance_mode() == "Dark" else 'black')
        ax.tick_params(axis='y', colors='white' if ctk.get_appearance_mode() == "Dark" else 'black')
        
        canvas = FigureCanvasTkAgg(fig, master=self.scroll_container)
        canvas.draw()
        canvas.get_tk_widget().grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        self.canvases.append(canvas)
        plt.close(fig)

    def plot_top_skills(self, df, row, col):
        # Flatten the extracted_skills column if it exists
        is_dark = ctk.get_appearance_mode() == "Dark"
        bg_col = '#2b2b2b' if is_dark else '#dbdbdb'
        txt_col = 'white' if is_dark else 'black'

        fig, ax = plt.subplots(figsize=(5, 4))
        fig.patch.set_facecolor(bg_col)
        ax.set_facecolor(bg_col)

        if 'extracted_skills' not in df.columns or df['extracted_skills'].dropna().empty:
            ax.text(0.5, 0.5, "Skills analysis pending...\n(Run analyze_skills.py)", 
                    transform=ax.transAxes, ha='center', color=txt_col)
            ax.set_title("Required Skills (Empty)", color=txt_col)
            ax.set_xticks([])
            ax.set_yticks([])
        else:
            all_skills = []
            for s in df['extracted_skills'].dropna():
                all_skills.extend([x.strip() for x in s.split(',')])
            
            top_skills = pd.Series(all_skills).value_counts().head(10)
            top_skills.plot(kind='barh', ax=ax, color='#1abc9c')
            ax.invert_yaxis()
            ax.set_title("Top 10 Required Skills", color=txt_col)
            ax.tick_params(axis='x', colors=txt_col)
            ax.tick_params(axis='y', colors=txt_col)

        canvas = FigureCanvasTkAgg(fig, master=self.scroll_container)
        canvas.draw()
        canvas.get_tk_widget().grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        self.canvases.append(canvas)
        plt.close(fig)

    def plot_salaries(self, df, row, col):
        # We need salary columns (this might require adding them if missing)
        fig, ax = plt.subplots(figsize=(5, 4))
        fig.patch.set_facecolor('#2b2b2b' if ctk.get_appearance_mode() == "Dark" else '#dbdbdb')
        ax.set_facecolor('#2b2b2b' if ctk.get_appearance_mode() == "Dark" else '#dbdbdb')
        
        # Placeholder till we have real salary data in Pulse
        source_counts = df['location'].value_counts().head(8)
        source_counts.plot(kind='pie', ax=ax, autopct='%1.1f%%', colors=plt.cm.Paired.colors)
        ax.set_ylabel('')
        ax.set_title("Jobs by City", color='white' if ctk.get_appearance_mode() == "Dark" else 'black')

        canvas = FigureCanvasTkAgg(fig, master=self.scroll_container)
        canvas.draw()
        canvas.get_tk_widget().grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        self.canvases.append(canvas)
        plt.close(fig)

    def plot_sources(self, df, row, col):
        source_counts = df['source'].value_counts()
        is_dark = ctk.get_appearance_mode() == "Dark"
        bg_col = '#2b2b2b' if is_dark else '#dbdbdb'
        txt_col = 'white' if is_dark else 'black'

        fig, ax = plt.subplots(figsize=(5, 4))
        fig.patch.set_facecolor(bg_col)
        ax.set_facecolor(bg_col)
        
        source_counts.plot(kind='bar', ax=ax, color='#e67e22')
        ax.set_title("Jobs by Platform", color=txt_col)
        ax.tick_params(axis='x', colors=txt_col, rotation=35)
        ax.tick_params(axis='y', colors=txt_col)
        
        # Adjust layout to make room for rotated labels
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.scroll_container)
        canvas.draw()
        canvas.get_tk_widget().grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        self.canvases.append(canvas)
        plt.close(fig)

    def show_no_data(self):
        msg = ctk.CTkLabel(self.scroll_container, text="No data found. Perform a search first!")
        msg.grid(row=0, column=0, columnspan=2, pady=50)

    def update_language(self, lang):
        texts = TRANSLATIONS[lang]
        self.label.configure(text=texts["stats_title"])
        # Info label was in old version, removed now for full charts
