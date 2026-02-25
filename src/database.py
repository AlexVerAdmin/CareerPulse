import sqlite3
import os
import pandas as pd
from datetime import datetime
from data_utils import get_job_signature

class DatabaseManager:
    def __init__(self, db_path="data/career_pulse.sqlite"):
        self.db_path = db_path
        self._init_db()

    def _create_vacancies_table(self, cursor):
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vacancies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                signature TEXT UNIQUE,
                api_id TEXT,
                title TEXT,
                company TEXT,
                location TEXT,
                country_api TEXT,
                salary_min REAL,
                salary_max REAL,
                salary_is_predicted INTEGER DEFAULT 0,
                description TEXT,
                created TEXT,
                url TEXT,
                source TEXT,
                profile_id INTEGER,
                status TEXT DEFAULT 'search_result',
                applied_date TEXT,
                resume_path TEXT,
                request_path TEXT,
                first_seen TEXT,
                last_seen TEXT,
                is_active INTEGER DEFAULT 1,
                translated_title TEXT,
                translated_description TEXT,
                extracted_skills TEXT,
                FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
            )
        ''')

    def _init_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 1. Profiles table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE,
                    settings_json TEXT,
                    created_at TEXT
                )
            ''')

            # 2. Vacancies table (Unified)
            self._create_vacancies_table(cursor)
            
            # Migration: ensure id exists and rename signature
            cursor.execute("PRAGMA table_info(vacancies)")
            columns = [col[1] for col in cursor.fetchall()]
            
            if columns and "id" not in columns:
                # 1. Rename old table
                cursor.execute("ALTER TABLE vacancies RENAME TO vacancies_old")
                # 2. Re-create new table (already defined above)
                self._create_vacancies_table(cursor)
                # 3. Copy data (let ID be auto-incremented)
                col_names = ", ".join(columns) 
                cursor.execute(f"INSERT INTO vacancies ({col_names}) SELECT {col_names} FROM vacancies_old")
                # 4. Drop old
                cursor.execute("DROP TABLE vacancies_old")
                
                # Refresh column list for subsequent ALTER checks
                cursor.execute("PRAGMA table_info(vacancies)")
                columns = [col[1] for col in cursor.fetchall()]
            
            if "translated_description" not in columns:
                try: cursor.execute("ALTER TABLE vacancies ADD COLUMN translated_description TEXT")
                except: pass
            
            if "is_active" not in columns:
                cursor.execute("ALTER TABLE vacancies ADD COLUMN is_active INTEGER DEFAULT 1")
            
            if "extracted_skills" not in columns:
                cursor.execute("ALTER TABLE vacancies ADD COLUMN extracted_skills TEXT")

            # 3. Salary History
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS salary_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    country TEXT,
                    role TEXT,
                    month TEXT,
                    avg_salary REAL,
                    UNIQUE(country, role, month)
                )
            ''')
            
            # Ensure a default profile exists
            cursor.execute("SELECT COUNT(*) FROM profiles")
            if cursor.fetchone()[0] == 0:
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cursor.execute(
                    "INSERT INTO profiles (name, settings_json, created_at) VALUES (?, ?, ?)",
                    ("Default Profile", "{}", now)
                )
            
            conn.commit()

    # --- Profile Management ---
    
    def get_profiles(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM profiles ORDER BY name")
            return [dict(row) for row in cursor.fetchall()]

    def add_profile(self, name, settings_json="{}"):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO profiles (name, settings_json, created_at) VALUES (?, ?, ?)",
                    (name, settings_json, now)
                )
                conn.commit()
                return cursor.lastrowid
        except sqlite3.IntegrityError:
            return None

    def delete_profile(self, profile_id):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
            conn.commit()

    def update_profile(self, profile_id, **kwargs):
        if not kwargs: return
        fields = ", ".join([f"{k} = ?" for k in kwargs.keys()])
        values = list(kwargs.values()) + [profile_id]
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(f"UPDATE profiles SET {fields} WHERE id = ?", tuple(values))
            conn.commit()

    def copy_profile(self, source_id, new_name):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT settings_json FROM profiles WHERE id = ?", (source_id,))
            source = cursor.fetchone()
            if source:
                return self.add_profile(new_name, source[0])
        return None

    # --- Vacancy Management ---

    def save_vacancies(self, jobs, profile_id):
        if not jobs: return 0
        from data_utils import get_job_signature, normalize_location, fix_mojibake
        today = datetime.now().strftime("%Y-%m-%d")
        new_count = 0
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            for job in jobs:
                try:
                    title = fix_mojibake(job.get('title')) if job.get('title') else "Unknown"
                    
                    # More robust parsing for company and location to avoid dict values
                    c_raw = job.get('company')
                    if isinstance(c_raw, dict):
                        company = fix_mojibake(c_raw.get('display_name', 'Unknown'))
                    else:
                        company = fix_mojibake(str(c_raw)) if c_raw else "Unknown"
                    
                    l_raw = job.get('location')
                    if isinstance(l_raw, dict):
                        location = normalize_location(l_raw.get('display_name', 'Germany'))
                    else:
                        location = normalize_location(str(l_raw)) if l_raw else "Germany"
                    
                    signature = get_job_signature(title, company, location)

                    cursor.execute("SELECT signature FROM vacancies WHERE signature = ?", (signature,))
                    exists = cursor.fetchone()

                    # Convert all values to strings/numbers to avoid dict binding errors
                    api_id = str(job.get('api_id') or job.get('id', '0'))
                    country_api = str(job.get('country_search') or job.get('country_api', 'DE'))
                    s_min = job.get('salary_min')
                    s_max = job.get('salary_max')
                    desc = job.get('description', '')
                    url = str(job.get('url') or job.get('redirect_url', ''))
                    source = str(job.get('source', 'unknown'))
                    trans_desc = job.get('translated_description')
                    skills = job.get('extracted_skills')
                    status = job.get('status', 'search_result')

                    cursor.execute('''
                        INSERT INTO vacancies (signature, api_id, title, company, location, country_api, 
                                              salary_min, salary_max, salary_is_predicted, description, created, 
                                              url, source, profile_id, first_seen, last_seen, status, 
                                              translated_description, extracted_skills)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(signature) DO UPDATE SET 
                            last_seen = excluded.last_seen,
                            is_active = 1,
                            status = CASE 
                                WHEN excluded.status != 'search_result' THEN excluded.status 
                                ELSE vacancies.status 
                            END,
                            url = COALESCE(excluded.url, vacancies.url),
                            description = CASE
                                WHEN length(excluded.description) > length(vacancies.description) THEN excluded.description
                                ELSE vacancies.description
                            END,
                            translated_description = COALESCE(excluded.translated_description, vacancies.translated_description),
                            extracted_skills = COALESCE(excluded.extracted_skills, vacancies.extracted_skills),
                            company = excluded.company,
                            location = excluded.location,
                            salary_min = COALESCE(excluded.salary_min, vacancies.salary_min),
                            salary_max = COALESCE(excluded.salary_max, vacancies.salary_max)
                    ''', (
                        signature,
                        api_id,
                        title,
                        company,
                        location,
                        country_api,
                        s_min,
                        s_max,
                        1 if job.get('salary_is_predicted') else 0,
                        desc,
                        job.get('created'),
                        url,
                        source,
                        profile_id,
                        today,
                        today,
                        status,
                        trans_desc,
                        skills
                    ))
                    
                    # Get the assigned system ID (numeric)
                    cursor.execute("SELECT id FROM vacancies WHERE signature = ?", (signature,))
                    row = cursor.fetchone()
                    if row:
                        job['id'] = row[0]

                    if not exists:
                        new_count += 1
                except Exception as e:
                    print(f"[DB Error] {e}")
            conn.commit()
        return new_count

    def get_vacancies(self, profile_id=None, status_list=None):
        query = "SELECT * FROM vacancies WHERE 1=1"
        params = []
        
        if profile_id:
            query += " AND profile_id = ?"
            params.append(profile_id)
        
        if status_list:
            placeholders = ','.join(['?'] * len(status_list))
            query += f" AND status IN ({placeholders})"
            params.extend(status_list)

        query += " ORDER BY last_seen DESC, created DESC"

        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql_query(query, conn, params=params)

    def update_vacancy_status(self, signature, new_status, applied_date=None, resume_path=None):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            updates = ["status = ?"]
            params = [new_status]
            
            if applied_date:
                updates.append("applied_date = ?")
                params.append(applied_date)
            if resume_path:
                updates.append("resume_path = ?")
                params.append(resume_path)
                
            params.append(signature)
            query = f"UPDATE vacancies SET {', '.join(updates)} WHERE signature = ?"
            cursor.execute(query, tuple(params))
            conn.commit()

    def delete_vacancy_permanently(self, signature):
        """Hard delete for specific items."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM vacancies WHERE signature = ?", (signature,))
            conn.commit()

    def mark_stale_vacancies(self, threshold_days=7):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE vacancies 
                SET is_active = 0 
                WHERE is_active = 1 
                AND status = 'search_result' -- Only archive pure search results
                AND (julianday('now') - julianday(last_seen)) > ?
            ''', (threshold_days,))
            conn.commit()
            return cursor.rowcount

    def save_salary_history(self, country, role, history_data):
        if not history_data: return
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            for month, avg_salary in history_data.items():
                cursor.execute('''
                    INSERT INTO salary_history (country, role, month, avg_salary)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(country, role, month) DO UPDATE SET avg_salary = excluded.avg_salary
                ''', (country.upper(), role, month, avg_salary))
            conn.commit()

    def get_salary_history(self, country=None, role=None):
        query = "SELECT * FROM salary_history WHERE 1=1"
        params = []
        if country:
            query += " AND country = ?"
            params.append(country.upper())
        if role:
            query += " AND role = ?"
            params.append(role)
        query += " ORDER BY month ASC"
        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql_query(query, conn, params=params)
