import os

content = r"""import sqlite3
import re
import pandas as pd
from collections import Counter

class SkillExtractor:
    def __init__(self, db_path="data/career_pulse.sqlite"):
        self.db_path = db_path
        self.skills_patterns = {
            'Python': r'python',
            'SQL': r'sql',
            'R': r'\br\b',
            'Power BI': r'power\s?bi',
            'Tableau': r'tableau',
            'Excel': r'excel',
            'Machine Learning': r'machine\s?learning|ml',
            'Deep Learning': r'deep\s?learning',
            'Azure': r'azure',
            'AWS': r'aws|amazon\s?web',
            'GCP': r'gcp|google\s?cloud',
            'SAP': r'\bsap\b',
            'Airflow': r'airflow',
            'Spark': r'spark',
            'Pandas': r'pandas',
            'MLOps': r'mlops',
            'Docker': r'docker',
            'Kubernetes': r'kubernetes|k8s',
            'PyTorch': r'pytorch',
            'TensorFlow': r'tensorflow',
            'English': r'english|englisch',
            'German': r'german|deutsch',
            'ETL': r'\betl\b',
            'NoSQL': r'nosql|mongodb|cassandra',
            'CI/CD': r'ci/cd|jenkins|gitlab\s?ci',
            'Git': r'\bgit\b|github|gitlab',
            'Communication': r'communication|kommunikations',
            'Problem Solving': r'problem\s?solving'
        }
        self.blacklist = {
            'THE', 'AND', 'FOR', 'WITH', 'FROM', 'THIS', 'THAT', 'YOUR', 'WILL', 'TEAM', 'DATA', 'WORK', 
            'PLEASE', 'FOLLOW', 'SELECT', 'COUNTRY', 'HOME', 'OFFICE', 'JOB', 'TASKS', 'PROFILE', 
            'OFFER', 'BENEFITS', 'UNITED', 'KINGDOM', 'AUSTRALIA', 'ÖSTERREICH', 'BELGIË', 'BRASIL', 
            'CANADA', 'FRANCE', 'DEUTSCHLAND', 'INDIA', 'ITALIA', 'MÉXICO', 'NEDERLAND', 'NEW ZEALAND', 
            'POLSKA', 'SINGAPORE', 'SOUTH AFRICA', 'ESPAÑA', 'SCHWEIZ', 'STATES', 'LOGIN', 'REGISTER', 
            'WIR', 'SIE', 'UND', 'MIT', 'DAS', 'DIESE', 'EINE', 'ODER', 'SIND', 'IHRE', 'BITTE', 'WÄHLEN',
            'ADVISORY', 'ANALYST', 'DIGITAL', 'FUND', 'PERFORMANCE', 'TRANSFORMATION', 'TRANSPARENCY',
            'SERVICES', 'SOLUTION', 'MANAGEMENT', 'STRATEGY', 'PROJECT', 'BUSINESS', 'SENIOR', 'JUNIOR',
            'MANAGER', 'EXPERT', 'PROFESSIONAL', 'SUPPORT', 'GLOBAL', 'CENTRIC', 'FLEXIBLE', 'JOIN',
            'WORKING', 'RECRUITING', 'DEVELOPMENT', 'EMPLOYEE', 'OPPORTUNITY', 'RESPONSIBILITY',
            'ANALYTIC', 'ANALYSIS', 'ANALYST', 'ANALYSTIN', 'ENGINEER', 'DEVELOPER', 'CONSULTANT',
            'GTM', 'UA-', 'GA-', 'COOKIE', 'CONSENT', 'PRIVACY', 'SECURITY', 'LOGOUT', 'BROWSER',
            'CHROME', 'SAFARI', 'FIREFOX', 'MOBILE', 'DESKTOP', 'TABLET', 'WINDOW', 'DOCUMENT',
            'IABG', 'KITA', 'WELLPASS', 'QUALITRAIN', 'JOBCYCLE', 'EGYM', 'MYFITNESS', 'WWW',
            'BENEFIT', 'PENSION', 'INSURANCE', 'VACATION', 'CANTEEN', 'PARKING', 'BONUS', 'SALARY',
            'INTERVIEW', 'CAREER', 'ABOUT', 'CONTACT', 'IMPRINT', 'WEBSITE', 'SOCIAL', 'MEDIA',
            'WHATSAPP', 'TELEGRAM', 'SKYPE', 'LINKEDIN', 'XING', 'FACEBOOK', 'INSTAGRAM'
        }

    def _is_garbage(self, s):
        if not s: return True
        s_upper = s.upper()
        s_lower = s.lower()
        if s_upper in self.blacklist: return True
        
        # 1. Ignore URLs or Domain-like names (.ag, .me, etc)
        if re.search(r'\.(de|com|at|org|net|ag|me|io|info|pro|group|eu|uk|ch)$', s_lower):
            return True
        if '@' in s_lower or s_lower.startswith('www.') or 'http' in s_lower:
            return True
        
        # 2. Ignore pure digits or mixed case with slashes
        if '/' in s and len(s) < 10: 
            if any(c.islower() for c in s) and any(c.isupper() for c in s): return True
        
        # 3. Ignore names in format "first.last"
        if '.' in s and len(s) < 30:
            parts = s.split('.')
            if len(parts) == 2 and all(p.islower() and len(p) > 1 for p in parts):
                return True
        
        # 4. Handle 3-letter strings
        if len(s) == 3 and s.isupper():
            believable_3 = {
                'API', 'CLI', 'GUI', 'NPM', 'SSH', 'SSL', 'TCP', 'UDP', 'XML', 'DOM', 'SDK',
                'NLP', 'LLM', 'OCR', 'RPA', 'ERP', 'CRM', 'BI', 'CI', 'CD', 'UI', 'UX',
                'AWS', 'SQL', 'SAP', 'GCP', 'ETL', 'GIT', 'VPC', 'IAM', 'CDN'
            }
            if s_upper not in believable_3:
                if not any(v in s_upper for v in 'AEIOU'): return True
                if s_upper in ['AME', 'AYY', 'ANQ', 'FZP', 'GGV', 'HBZ', 'HEN', 'OKK', 'OWO']: return True
        
        if any(c.isdigit() for c in s) and any(c.islower() for c in s) and any(c.isupper() for c in s):
            return True
        if s.startswith(('.', '/')) or s.endswith(('.', '/')): return True
        return False

    def extract_from_text(self, text):
        if not text: return []
        text = re.sub(r'(/in|\*in|:in)\b', '', text, flags=re.IGNORECASE)
        lower_text = text.lower()
        found_skills = set()
        for skill, pattern in self.skills_patterns.items():
            if re.search(pattern, lower_text):
                found_skills.add(skill)
        candidates = re.findall(r'\b[A-Z][a-z]+[A-Z][A-Za-z0-9]+\b|\b[A-Z]{3,}\b|\b[A-Za-z0-9]+[./][A-Za-z0-9]{2,}\b', text)
        for cond in candidates:
            cond_clean = cond.strip('.,/() -')
            if len(cond_clean) < 2 or cond_clean.upper() in self.blacklist or self._is_garbage(cond_clean):
                continue
            # Normalization check
            cond_norm = re.sub(r'[^a-z0-9]', '', cond_clean.lower())
            is_known = False
            for known in found_skills:
                if cond_norm == re.sub(r'[^a-z0-9]', '', known.lower()):
                    is_known = True
                    break
            if not is_known:
                found_skills.add(cond_clean)
        return sorted(list(found_skills))

    def analyze_skills(self):
        try:
            conn = sqlite3.connect(self.db_path)
            df = pd.read_sql_query("SELECT signature, title, description FROM vacancies", conn)
            conn.close()
            results = []
            for idx, row in df.iterrows():
                sk = self.extract_from_text(f"{row['title']} {row['description']}")
                results.append((", ".join(sk), row['signature']))
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(vacancies)")
            if 'extracted_skills' not in [c[1] for c in cursor.fetchall()]:
                cursor.execute("ALTER TABLE vacancies ADD COLUMN extracted_skills TEXT")
            cursor.executemany("UPDATE vacancies SET extracted_skills = ? WHERE signature = ?", results)
            conn.commit()
            conn.close()
        except: pass

    def get_top_skills(self, min_salary=None):
        try:
            conn = sqlite3.connect(self.db_path)
            query = "SELECT extracted_skills FROM vacancies WHERE extracted_skills IS NOT NULL"
            df = pd.read_sql_query(query, conn)
            conn.close()
            all_s = []
            for s in df['extracted_skills']:
                if s: all_s.extend(s.split(", "))
            return Counter(all_s).most_common(20)
        except: return []

if __name__ == "__main__":
    extractor = SkillExtractor()
    extractor.analyze_skills()
"""

with open("d:/ICH/CareerPulse/src/skill_extractor.py", "w", encoding="utf-8") as f:
    f.write(content)
