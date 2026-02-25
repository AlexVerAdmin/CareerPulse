import customtkinter as ctk
import webbrowser
from utils.translations import TRANSLATIONS

class HelpTab(ctk.CTkScrollableFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.master = master
        self._setup_ui()

    def _setup_ui(self):
        # We will use a main frame to easily clear and rebuild on language change
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True)
        self.refresh_content()

    def refresh_content(self):
        # Clear existing content if any
        for child in self.container.winfo_children():
            child.destroy()

        lang = getattr(self.master, 'lang', 'EN')

        # Header
        if lang == "RU":
            header_text = "CareerPulse: Ваш персональный контроль поиска"
        elif lang == "UA":
            header_text = "CareerPulse: Ваш персональний контроль пошуку"
        else:
            header_text = "CareerPulse: Your Personal Career Hub"
            
        self.header = ctk.CTkLabel(self.container, text=header_text, font=ctk.CTkFont(size=26, weight="bold"))
        self.header.pack(pady=(20, 10), padx=20, anchor="w")

        # Introduction
        intro_ru = (
            "CareerPulse — это мощная экосистема для управления вашим поиском работы. "
            "Все ваши отклики, резюме и история поиска собраны в одном портативном приложении.\n\n"
            "Приложение полностью автономно: данные хранятся в папке 'data' рядом с программой."
        )
        intro_ua = (
            "CareerPulse — це потужна екосистема для управління вашим пошуком роботи. "
            "Усі ваші відгуки, резюме та історія пошуку зібрані в одному портативному додатку.\n\n"
            "Додаток повністю автономний: дані зберігаються в папці 'data' поруч із програмою."
        )
        intro_en = (
            "CareerPulse is a powerful ecosystem for managing your job search. "
            "All your applications, resumes, and history are unified in one portable app.\n\n"
            "The app is fully autonomous: data is stored in the 'data' folder next to the program."
        )
        
        if lang == "RU":
            intro_text = intro_ru
        elif lang == "UA":
            intro_text = intro_ua
        else:
            intro_text = intro_en
            
        self.intro = ctk.CTkLabel(self.container, text=intro_text, wraplength=720, justify="left", font=ctk.CTkFont(size=14))
        self.intro.pack(pady=10, padx=20, anchor="w")

        # Sections
        if lang == "RU":
            self._add_help_section("👤 Умные Профили", 
                "Создавайте отдельные профили для разных ролей (например, 'Python Developer' и 'Data Analyst'). "
                "Каждый профиль хранит свои настройки поиска и историю.")
                
            self._add_help_section("📂 Учет Файлов", 
                "Для каждой вакансии сохраняйте именно те версии резюме (CV), которые вы отправили. "
                "Открывайте их одним кликом прямо из вкладки поиска или канбана.")

            self._add_help_section("📋 Визуальный Канбан", 
                "Отслеживайте путь к офферу: Wishlist → Отклик → Интервью → Оффер. "
                "Экспортируйте доску в CSV для отчетности.")

            self._add_help_section("📊 Аналитика", 
                "Наглядные графики вашей активности на Dashboard. Видьте прогресс и эффективность воронки.")
            
            self._add_help_section("🚀 Планы (Roadmap)", 
                "Мы постоянно развиваемся! В будущих релизах: прямая интеграция с LinkedIn и Indeed, "
                "AI-генерация сопроводительных писем и автоматический парсинг PDF-резюме.")
        elif lang == "UA":
            self._add_help_section("👤 Розумні Профілі", 
                "Створюйте окремі профілі для різних ролей (наприклад, 'Python Developer' та 'Data Analyst'). "
                "Кожен профіль зберігає свої налаштування пошуку та історію.")
                
            self._add_help_section("📂 Облік Файлів", 
                "Для кожної вакансії зберігайте саме ті версії резюме (CV), які ви відправили. "
                "Відкривайте їх одним кліком прямо з вкладки пошуку або канбану.")

            self._add_help_section("📋 Візуальний Канбан", 
                "Відстежуйте шлях до оффера: Wishlist → Відгук → Інтерв'ю → Оффер. "
                "Експортуйте дошку в CSV для звітності.")

            self._add_help_section("📊 Аналітика", 
                "Наочні графіки вашої активності на Dashboard. Бачте прогрес та ефективність воронки.")
            
            self._add_help_section("🚀 Планы (Roadmap)", 
                "Майбутні оновлення: пряма інтеграція з LinkedIn та Indeed, "
                "AI-генерація супровідних листів та автоматичний парсинг резюме.")
        else:
            self._add_help_section("👤 Smart Profiles", 
                "Create separate profiles for different roles (e.g., 'Python Dev' and 'Data Analyst'). "
                "Each profile stores its own settings and history.")
                
            self._add_help_section("📂 File Tracking", 
                "Save the specific resume versions you sent for each vacancy. "
                "Open them with one click from search or kanban tabs.")

            self._add_help_section("📋 Kanban Board", 
                "Track your journey: Wishlist → Applied → Interview → Offer. "
                "Export your data to CSV for external analysis.")

            self._add_help_section("📊 Analytics", 
                "Visual charts of your activity on the Dashboard. See your progress and funnel efficiency.")

            self._add_help_section("🚀 Roadmap", 
                "Upcoming features: Native LinkedIn & Indeed integration, AI Cover Letter generator, "
                "and automatic career history analysis.")

        # Footer
        footer = ctk.CTkFrame(self.container, fg_color="transparent")
        footer.pack(pady=30, padx=20, fill="x")
        
        if lang == "RU":
            git_text = "Открыть GitHub"
        elif lang == "UA":
            git_text = "Відкрити GitHub"
        else:
            git_text = "Visit GitHub"
            
        btn = ctk.CTkButton(footer, text=git_text, height=35, command=lambda: webbrowser.open("https://github.com/AlexVerAdmin/CareerPulse"))
        btn.pack(side="left")

    def _add_help_section(self, title, content):
        frame = ctk.CTkFrame(self.container, fg_color="transparent")
        frame.pack(pady=10, padx=20, fill="x")
        
        lbl_title = ctk.CTkLabel(frame, text=title, font=ctk.CTkFont(size=16, weight="bold"), text_color="#1f6aa5")
        lbl_title.pack(anchor="w")
        
        lbl_content = ctk.CTkLabel(frame, text=content, wraplength=680, justify="left")
        lbl_content.pack(anchor="w", pady=(2, 0))

    def update_language(self, lang):
        self.refresh_content()
