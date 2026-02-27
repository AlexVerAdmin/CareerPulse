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
        self.stats_labels = []
        self._stale = True # Flag to avoid redundant expensive redraws
        
        # Summary area
        self.summary_frame = ctk.CTkFrame(self.scroll_container, fg_color="transparent")
        self.summary_frame.grid(row=0, column=0, columnspan=2, padx=10, pady=10, sticky="ew")

    def refresh_data(self, force=False):
        """Redraws all charts with the latest data. Skips if not stale unless forced."""
        if not self._stale and not force:
            return

        for canvas in self.canvases:
            try: canvas.get_tk_widget().destroy()
            except: pass
        self.canvases = []
        
        for lbl in self.stats_labels:
            lbl.destroy()
        self.stats_labels = []

        try:
            # We take all data joined with profile names for comparative stats
            df = self.db_manager.get_vacancies_with_profiles()
            
            if df.empty:
                self.show_no_data()
                return

            # Overall Stats Cards
            self.draw_overall_stats(df)

            # Chart Grid Management
            current_row = 1
            
            # Row 1: Funnel and Skills
            self.plot_status_funnel(df, row=current_row, col=0)
            self.plot_top_skills(df, row=current_row, col=1)
            current_row += 1

            # Row 2: Platforms and Cities
            self.plot_sources(df, row=current_row, col=0)
            self.plot_jobs_by_city(df, row=current_row, col=1)
            current_row += 1
            
            # Row 3: Salary Comparative Charts (Conditional)
            # Find how many profiles have salary data
            sal_df = df[(df['salary_min'] > 0) | (df['salary_max'] > 0)]
            unique_profiles_with_salary = sal_df['profile_name'].nunique() if not sal_df.empty else 0

            show_role_salary = unique_profiles_with_salary > 1
            
            if show_role_salary:
                self.plot_salary_by_role(df, row=current_row, col=0)
                self.plot_salary_by_city(df, row=current_row, col=1)
            else:
                # If only one profile, just show salary by city across 2 columns or next to sources
                self.plot_salary_by_city(df, row=current_row, col=0)
            
            self._stale = False # We are clean now

        except Exception as e:
            print(f"Dashboard Error: {e}")
            import traceback
            traceback.print_exc()

    def mark_stale(self):
        """Called by external tabs when data changes."""
        self._stale = True

    def draw_overall_stats(self, df):
        # Calculate overall Average Salary
        sal_df = df[(df['salary_min'] > 0) | (df['salary_max'] > 0)].copy()
        avg_text = "Avg Salary: N/A"
        if not sal_df.empty:
            sal_df['avg'] = (sal_df['salary_min'] + sal_df['salary_max']) / 2
            sal_df.loc[sal_df['salary_min'] == 0, 'avg'] = sal_df['salary_max']
            sal_df.loc[sal_df['salary_max'] == 0, 'avg'] = sal_df['salary_min']
            avg_all = sal_df['avg'].mean()
            avg_text = f"Avg Salary\n€{int(avg_all):,}"

        # Status counts for mini-funnel
        status_counts = df['status'].value_counts()
        
        stats = [
            ("Total", len(df), "#3498db"),
            ("Wishlist", status_counts.get('wishlist', 0), "#f1c40f"),
            ("Applied", status_counts.get('applied', 0), "#9b59b6"),
            ("Responses", status_counts.get('response_received', 0), "#e67e22"),
            ("Interviews", status_counts.get('interview', 0), "#2ecc71"),
            ("Avg Salary", avg_text, "#ffffff") # White text for better readability
        ]
        
        for text, value, color in stats:
            card = ctk.CTkFrame(self.summary_frame, corner_radius=10, width=160, height=70, border_width=2, border_color=color)
            card.pack(side="left", padx=10, pady=5)
            card.pack_propagate(False)
            
            if isinstance(value, str) and "\n" in value:
                v_parts = value.split("\n")
                lbl_top = ctk.CTkLabel(card, text=v_parts[0], font=ctk.CTkFont(size=11))
                lbl_top.pack(pady=(5,0))
                lbl_bot = ctk.CTkLabel(card, text=v_parts[1], font=ctk.CTkFont(size=14, weight="bold"), text_color=color)
                lbl_bot.pack()
            else:
                lbl_title = ctk.CTkLabel(card, text=text, font=ctk.CTkFont(size=11))
                lbl_title.pack(pady=(5,0))
                lbl_val = ctk.CTkLabel(card, text=str(value), font=ctk.CTkFont(size=20, weight="bold"), text_color=color)
                lbl_val.pack()
                
            self.stats_labels.append(card)

    def plot_status_funnel(self, df, row, col):
        status_counts = df['status'].value_counts()
        # Updated order with response_received
        order = ['wishlist', 'applied', 'response_received', 'interview', 'offer', 'rejected']
        counts = [status_counts.get(s, 0) for s in order]
        
        # Human readable labels
        labels = ['Wishlist', 'Applied', 'Response', 'Interview', 'Offer', 'Rejected']

        fig, ax = plt.subplots(figsize=(5, 4))
        # ... rest of formatting ...
        is_dark = ctk.get_appearance_mode() == "Dark"
        bg_col = '#2b2b2b' if is_dark else '#dbdbdb'
        fig.patch.set_facecolor(bg_col)
        ax.set_facecolor(bg_col)
        
        colors = ['#3498db', '#9b59b6', '#e67e22', '#2ecc71', '#27ae60', '#e74c3c']
        bars = ax.bar(labels, counts, color=colors)
        ax.set_title("Application Pipeline", color='white' if is_dark else 'black')
        ax.tick_params(axis='x', colors='white' if is_dark else 'black', rotation=45)
        ax.tick_params(axis='y', colors='white' if is_dark else 'black')
        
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

    def plot_jobs_by_city(self, df, row, col):
        is_dark = ctk.get_appearance_mode() == "Dark"
        bg_col = '#2b2b2b' if is_dark else '#dbdbdb'
        txt_col = 'white' if is_dark else 'black'

        fig, ax = plt.subplots(figsize=(5, 4))
        fig.patch.set_facecolor(bg_col)
        ax.set_facecolor(bg_col)
        
        city_counts = df['location'].value_counts().head(10)
        city_counts.plot(kind='bar', ax=ax, color='#3498db')
        ax.set_title("Top 10 Cities", color=txt_col)
        ax.tick_params(axis='x', colors=txt_col, rotation=45)
        ax.tick_params(axis='y', colors=txt_col)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.scroll_container)
        canvas.draw()
        canvas.get_tk_widget().grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        self.canvases.append(canvas)
        plt.close(fig)

    def plot_salary_by_role(self, df, row, col):
        is_dark = ctk.get_appearance_mode() == "Dark"
        bg_col = '#2b2b2b' if is_dark else '#dbdbdb'
        txt_col = 'white' if is_dark else 'black'

        # Filter for valid salaries and calculate avg
        sal_df = df[(df['salary_min'] > 0) | (df['salary_max'] > 0)].copy()
        if sal_df.empty:
            return # No data to plot

        sal_df['avg'] = (sal_df['salary_min'] + sal_df['salary_max']) / 2
        sal_df.loc[sal_df['salary_min'] == 0, 'avg'] = sal_df['salary_max']
        sal_df.loc[sal_df['salary_max'] == 0, 'avg'] = sal_df['salary_min']
        
        # Group by profile/role name
        role_salaries = sal_df.groupby('profile_name')['avg'].mean().sort_values()

        fig, ax = plt.subplots(figsize=(5, 4))
        fig.patch.set_facecolor(bg_col)
        ax.set_facecolor(bg_col)
        
        role_salaries.plot(kind='barh', ax=ax, color='#9b59b6')
        ax.set_title("Avg Salary by Profile", color=txt_col)
        ax.tick_params(axis='x', colors=txt_col)
        ax.tick_params(axis='y', colors=txt_col)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self.scroll_container)
        canvas.draw()
        canvas.get_tk_widget().grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
        self.canvases.append(canvas)
        plt.close(fig)

    def plot_salary_by_city(self, df, row, col):
        is_dark = ctk.get_appearance_mode() == "Dark"
        bg_col = '#2b2b2b' if is_dark else '#dbdbdb'
        txt_col = 'white' if is_dark else 'black'

        sal_df = df[(df['salary_min'] > 0) | (df['salary_max'] > 0)].copy()
        if sal_df.empty:
            return

        sal_df['avg'] = (sal_df['salary_min'] + sal_df['salary_max']) / 2
        sal_df.loc[sal_df['salary_min'] == 0, 'avg'] = sal_df['salary_max']
        sal_df.loc[sal_df['salary_max'] == 0, 'avg'] = sal_df['salary_min']
        
        # Filter for top cities with enough data (e.g. at least 3 vacancies)
        city_counts = sal_df['location'].value_counts()
        top_cities = city_counts[city_counts >= 1].head(8).index
        city_salaries = sal_df[sal_df['location'].isin(top_cities)].groupby('location')['avg'].mean().sort_values()

        fig, ax = plt.subplots(figsize=(5, 4))
        fig.patch.set_facecolor(bg_col)
        ax.set_facecolor(bg_col)
        
        city_salaries.plot(kind='barh', ax=ax, color='#2ecc71')
        ax.set_title("Avg Salary by City (Top)", color=txt_col)
        ax.tick_params(axis='x', colors=txt_col)
        ax.tick_params(axis='y', colors=txt_col)
        fig.tight_layout()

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

if __name__ == "__main__":
    pass
