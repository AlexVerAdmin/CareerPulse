import sqlite3
import requests
from bs4 import BeautifulSoup
import time
import random
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

class DescriptionManager:
    def __init__(self, db_path="data/career_pulse.sqlite"):
        self.db_path = db_path
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36 Edg/133.0.0.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
        ]

    def get_headers(self, url=None):
        ua = random.choice(self.user_agents)
        headers = {
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://www.google.com/",
            "Connection": "keep-alive"
        }
        return headers

    def get_pending_vacancies(self, limit=100):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT signature, url, source, title FROM vacancies 
            WHERE (length(description) < 600 OR description = title)
            AND is_active = 1
            ORDER BY last_seen DESC
            LIMIT ?
        ''', (limit,))
        rows = cursor.fetchall()
        conn.close()
        return rows

    def scrape_json_ld(self, html):
        results = {"description": None, "salary_min": None, "salary_max": None}
        try:
            soup = BeautifulSoup(html, 'html.parser')
            scripts = soup.find_all('script', type='application/ld+json')
            for script in scripts:
                try:
                    import json
                    data = json.loads(script.string)
                    items = data if isinstance(data, list) else [data]
                    for item in items:
                        if isinstance(item, dict) and item.get('@type') == 'JobPosting':
                            if 'description' in item:
                                content_html = str(item['description'])
                                try:
                                    if 'Ã' in content_html or 'Â' in content_html:
                                        content_html = content_html.encode('latin1').decode('utf-8')
                                except: pass
                                clean_soup = BeautifulSoup(content_html, 'html.parser')
                                results["description"] = clean_soup.get_text(" ", strip=True)
                            salary = item.get('baseSalary')
                            if isinstance(salary, dict):
                                value = salary.get('value')
                                if isinstance(value, dict):
                                    results["salary_min"] = value.get('minValue') or value.get('value')
                                    results["salary_max"] = value.get('maxValue') or value.get('value')
                            if results["description"]: return results
                except: continue
        except: pass
        return results if results["description"] else None

    def scrape_stepstone(self, html):
        data = self.scrape_json_ld(html)
        if not data: data = {"description": None, "salary_min": None, "salary_max": None, "company": None, "location": None, "title": None}
        
        try:
             soup = BeautifulSoup(html, 'html.parser')
             
             # Extract better title
             title_elem = soup.find('h1', {'data-testid': 'job-title'}) or soup.find('h1')
             if title_elem: data['title'] = title_elem.get_text(strip=True)

             # Extract company
             company_elem = soup.find('a', {'data-testid': 'job-details-company-name'}) or \
                            soup.find('div', {'data-testid': 'job-details-company-name'}) or \
                            soup.find('div', class_='at-listing-nav-company-name-link') or \
                            soup.find('span', class_=re.compile(r'companyName|Company')) or \
                            soup.find('meta', property='og:description')
             
             if company_elem: 
                 if company_elem.name == 'meta':
                     # Description often starts with "Company name is hiring..."
                     content = company_elem.get('content', '')
                     match = re.search(r'^([^.]+)\s+is\s+hiring', content, re.I)
                     if match: c_text = match.group(1)
                     else: c_text = None
                 else:
                     c_text = company_elem.get_text(strip=True)
                 
                 if c_text and c_text.lower() not in ["stepstone", "security check", "captcha"]:
                     data['company'] = c_text

             # Extract location
             loc_elem = soup.find('div', {'data-testid': 'job-details-location'}) or \
                        soup.find('span', {'data-test': 'job-details-location'}) or \
                        soup.find('span', class_=re.compile(r'location|Address|Ort', re.I)) or \
                        soup.find('meta', property='business:contact_data:locality')
             
             if loc_elem: 
                 if loc_elem.name == 'meta':
                     data['location'] = loc_elem.get('content')
                 else:
                     data['location'] = loc_elem.get_text(strip=True)

             # Try to find estimated salary if not in JSON-LD
             if not data.get('salary_min'):
                 # Modern StepStone selectors for salary planner / estimates
                 salary_block = soup.find('div', {'data-testid': 'salary-planner-container'}) or \
                                soup.find('div', {'data-test': 'job-details-salary'}) or \
                                soup.find('div', class_=re.compile(r'salary-planner|SalaryPlanner')) or \
                                soup.find('div', {'data-testid': 'salary-bracket'})
                 
                 if salary_block:
                     text_with_salary = salary_block.get_text(" ", strip=True)
                     # Find numbers like 55.000 or 55 000
                     # Improved regex to avoid IDs: must have € or be in range
                     nums = re.findall(r'(\d{1,3}[\.\s]?\d{3})', text_with_salary)
                     if nums:
                         clean_nums = [float(n.replace('.', '').replace(' ', '')) for n in nums]
                         # Filter common IDs-like numbers (must be > 2000 and < 300000)
                         clean_nums = [n for n in clean_nums if 2000 <= n <= 300000]
                         if clean_nums:
                             s_min, s_max = min(clean_nums), max(clean_nums)
                             # Only accept if they are reasonably close (not a postcode vs a salary)
                             if s_max / s_min < 2.5:
                                 prefix = f"Estimated StepStone Salary: {int(s_min)} - {int(s_max)}\n\n"
                                 if data['description']:
                                     data['description'] = prefix + data['description']
                                 else:
                                     data['description'] = prefix
                                 data['salary_min'] = s_min
                                 data['salary_max'] = s_max

             if not data.get('description') or len(data['description']) < 100:
                 content = soup.find('div', {'data-testid': 'job-description'}) or \
                           soup.find('div', class_=lambda x: x and 'JobDescription' in x) or \
                           soup.find('div', class_='js-app-ld-ContentBlock') or \
                           soup.find('div', class_=re.compile(r'job-description-content|jobDescription'))
                 if content:
                     for noise in content.find_all(['button', 'script', 'style']): noise.decompose()
                     desc_text = content.get_text(" ", strip=True)
                     if data.get('description') and "Estimated" in data['description']:
                         data['description'] += desc_text
                     else:
                         data['description'] = desc_text
             
             return data if data.get('description') else None
        except Exception as e: 
            from utils.logger import logger
            logger.log(f"Stepstone detail parse error: {e}", "ERROR")
        return None

    def scrape_adzuna_redirect(self, url):
        try:
            session = requests.Session()
            h = self.get_headers(url)
            res = session.get(url, headers=h, timeout=15, allow_redirects=True)
            if res.status_code == 403 or (res.status_code == 200 and len(res.text) < 5000):
                time.sleep(2.0)
                if 'stepstone' in url:
                    match = re.search(r'--(\d+)(?:-inline)?\.html', url)
                    if match:
                        job_id = match.group(1)
                        domain = "www.stepstone.de" if "stepstone.de" in url else "www.stepstone.at"
                        alt_url = f"https://{domain}/stellenangebote--{job_id}.html"
                        res = session.get(alt_url, headers=self.get_headers(alt_url), timeout=15)
                if res.status_code == 403:
                    time.sleep(1.0)
                    h_mobile = self.get_headers(url)
                    h_mobile["User-Agent"] = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
                    res = session.get(url, headers=h_mobile, timeout=15)
            if res.status_code == 403: return res.url, "ERR_403"
            return res.url, res.text
        except: return url, None

    def update_vacancy_fields(self, signature, data):
        desc = data.get('description')
        if not desc or len(desc) < 300: return False
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("UPDATE vacancies SET description = ? WHERE signature = ?", (desc, signature))
        conn.commit()
        conn.close()
        return True

    def scrape_xing(self, html):
        data = self.scrape_json_ld(html)
        if not data: data = {"description": None, "salary_min": None, "salary_max": None, "company": None, "location": None, "title": None}
        
        soup = BeautifulSoup(html, 'html.parser')
        
        # Meta info
        if not data.get('company'):
            comp_elem = soup.find('div', {'data-testid': 'hiring-organization-name'}) or \
                        soup.find('span', {'data-testid': 'hiring-organization-name'})
            if comp_elem: data['company'] = comp_elem.get_text(strip=True)
            
        if not data.get('location'):
            loc_elem = soup.find('div', {'data-testid': 'job-location'}) or \
                       soup.find('span', {'data-testid': 'job-location'})
            if loc_elem: data['location'] = loc_elem.get_text(strip=True)

        if data: 
            # Check if salary is missing in JSON-LD but present in HTML
            if not data.get('salary_min'):
                soup = BeautifulSoup(html, 'html.parser')
                salary_card = soup.find('div', {'data-testid': 'job-details-salary-card'})
                if salary_card:
                    # Look for all numbers like 50.000 in the salary card
                    nums = re.findall(r'(\d{1,3}[\.\s]?\d{3})', salary_card.get_text())
                    if nums:
                        clean_nums = [float(n.replace('.', '').replace(' ', '')) for n in nums]
                        s_min, s_max = min(clean_nums), max(clean_nums)
                        data['description'] = f"Estimated Salary: {int(s_min)} - {int(s_max)}\n\n" + data['description']
            return data
            
        try:
             soup = BeautifulSoup(html, 'html.parser')
             content = soup.find('div', id='job-description') or soup.find('div', class_=re.compile(r'job-description|JobDescription'))
             
             salary_info = ""
             salary_card = soup.find('div', {'data-testid': 'job-details-salary-card'})
             if salary_card:
                 nums = re.findall(r'(\d{1,3}[\.\s]?\d{3})', salary_card.get_text())
                 if nums:
                     clean_nums = [float(n.replace('.', '').replace(' ', '')) for n in nums]
                     salary_info = f"Estimated Salary: {int(min(clean_nums))} - {int(max(clean_nums))}\n\n"

             if content:
                 desc = content.get_text(" ", strip=True)
                 try:
                    if 'Ã' in desc: desc = desc.encode('latin1').decode('utf-8')
                 except: pass
                 return {"description": salary_info + desc, "salary_min": None, "salary_max": None}
             elif salary_info:
                 return {"description": salary_info, "salary_min": None, "salary_max": None}
        except: pass
        return None

    def scrape_arbeitsagentur(self, html):
        """
        Extract description from Arbeitsagentur site (usually via JSON-LD or specific div).
        """
        data = self.scrape_json_ld(html)
        if data: return data
        try:
            soup = BeautifulSoup(html, 'html.parser')
            # Look for content in specific IDs
            content = soup.find(id='ba-job-detail-description') or \
                      soup.find('div', class_=re.compile(r'job-detail-description|job-description')) or \
                      soup.find('main')
            if content:
                for noise in content.find_all(['button', 'script', 'style']): noise.decompose()
                return {"description": content.get_text(" ", strip=True), "salary_min": None, "salary_max": None}
        except: pass
        return None

    def fetch_description(self, url):
        try:
            final_url, html = self.scrape_adzuna_redirect(url)
            if html in ["ERR_403", "ERR_404"] or not html: return f"ERROR: {html}"
            data = None
            if 'stepstone' in final_url: data = self.scrape_stepstone(html)
            elif 'xing' in final_url: data = self.scrape_xing(html)
            elif 'arbeitsagentur' in final_url: data = self.scrape_arbeitsagentur(html)
            else: data = self.scrape_json_ld(html)
            return data["description"] if data and "description" in data else "Extraction failed."
        except Exception as e: return str(e)

    def parse_header_block(self, text):
        """
        Parses a block of text (copied from a job header) to extract multiple fields at once.
        Returns a dict with found fields.
        """
        if not text: return {}
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        if not lines: return {}
        
        results = {
            "title": None,
            "company": None,
            "location": None,
            "salary_min": None,
            "salary_max": None
        }
        
        # 1. Extract Salary from the whole block
        s_min, s_max = self.extract_salary_from_text(text)
        results["salary_min"] = s_min
        results["salary_max"] = s_max
        
        # 2. Heuristics for Company (GmbH, AG, Inc, etc)
        company_suffixes = r'\b(?:GmbH|AG|KGaA|OHG|PartnerMBB|GbR|Co\.?\s?KG|Inc|Ltd|Limited|Corp|Corporation|SE|Group|Solutions|Technologies|Systems|Consulting|IABG)\b'
        
        # 3. Heuristics for Location (PLZ 5 digits or common city patterns)
        # German PLZ: 5 digits.
        plz_pattern = r'\b\d{5}\b'
        
        cities = ["Berlin", "München", "Hamburg", "Köln", "Frankfurt", "Stuttgart", "Düsseldorf", "Leipzig", "Bremen", "Essen", "Dortmund", "Hannover", "Nürnberg", "Ottobrunn", "Unterschleißheim", "Garching", "Ismaning", "Putzbrunn", "Taufkirchen", "Germering", "Wien", "Graz", "Linz", "Salzburg", "Innsbruck", "Zürich", "Bern", "Basel"]
        
        remaining_lines = []
        for i, line in enumerate(lines[:8]): # Check first 8 non-empty lines
            # Clean special characters that can confuse salary detection
            clean_line = line.replace('\u20AC', '€').replace(',', '')
            
            # If line matches salary range we already found, skip it for title/company
            if results["salary_min"] and str(int(results["salary_min"])) in clean_line:
                continue
            
            # Match Company
            is_company = not results["company"] and re.search(company_suffixes, line, re.I)
            if is_company:
                results["company"] = line
                # Only skip if it's NOT the first line (first line usually contains Title too)
                if i > 0: continue
            
            # Match Location
            is_location = not results["location"] and (re.search(plz_pattern, line) or any(c in line for c in cities))
            if is_location:
                results["location"] = line
                # Only skip if it's NOT the first line or it's clearly a dedicated location line (short)
                if i > 0 or len(line) < 25: continue
            
            remaining_lines.append(line)
            
        # 4. Title is usually the first line that isn't company or location
        if remaining_lines:
            # If we didn't find company, but the second line looks like one (e.g. capitalized name)
            # and the first line is clearly a job title.
            # But let's be simple: First remaining line is Title.
            results["title"] = remaining_lines[0]
            
            # If we STILL didn't find company, maybe it's the 2nd line
            if not results["company"] and len(remaining_lines) > 1:
                results["company"] = remaining_lines[1]
                
        # Clean up location from zip codes for the UI
        if results["location"]:
            results["location"] = re.sub(r'^\d{5}\s+', '', results["location"]).strip()
            
        return results

    def extract_salary_from_text(self, text):
        """
        Regex-based salary extraction for German/English postings.
        Supports annual (50k+), monthly (2k-8k), and hourly (15-50) ranges.
        Returns (min_salary, max_salary) or (None, None).
        """
        if not text: return None, None
        
        # Pre-clean text: handle common mojibake and non-breaking spaces
        text = text.replace('\xa0', ' ').replace('\u2013', '-').replace('\u2014', '-').replace('\u2012', '-')
        
        # Keywords that indicate a salary block to reduce false positives from IDs/Postcodes
        salary_markers = r'gehalt|salary|vergütung|verdienst|bezahlung|pay|lohn|brutto|gross|€|eur|euro|compensation'
        
        # 1. Range matching. 
        # Improved to handle currency symbols/k inside the range and between numbers.
        # Captures: "57000 - 77000", "57.000 € - 77.000 €", "60k - 80k", etc.
        # UPDATED: Support for currency before or after the numbers and comma as thousand separator
        num_part = r'(?:\b\d{1,3}(?:[.,\s]\d{3})*(?:[.,]\d{2})?\b|[1-9]\d{1,2}\s?k\b)'
        sep_part = r'\s{0,5}(?:-|\u2013|\u2014|bis|to|und|/|–|—|—)\s{0,5}'
        curr_part = r'(?:€|EUR|USD|[$£]|k)'
        
        # Range matching with symbols before or after numbers (e.g. €39,000 - €44,000)
        range_pattern = re.compile(rf'(?:{curr_part}\s?)?({num_part})\s?{curr_part}?{sep_part}(?:{curr_part}\s?)?({num_part})\s?{curr_part}?', re.I)
        
        matches_with_pos = []
        for m in range_pattern.finditer(text):
            matches_with_pos.append({
                'range': (m.group(1), m.group(2)),
                'start': m.start(),
                'end': m.end()
            })
        
        candidates = []
        for m_obj in matches_with_pos:
            try:
                m = m_obj['range']
                def clean_num(s):
                    s = s.lower().strip()
                    if 'k' in s:
                        s = s.replace('k', '000')
                    s = s.replace(' ', '').replace('.', '').replace(',', '.')
                    # Handle case like "60.000" (German dot as thousand separator)
                    if '.' in s and len(s.split('.')[-1]) == 3: 
                        s = s.replace('.', '')
                    # If after cleaning we have multiple dots (e.g. from float conversion), keep only first
                    if s.count('.') > 1:
                        parts = s.split('.')
                        s = parts[0] + '.' + "".join(parts[1:])
                    return float(re.sub(r'[^\d.]', '', s))

                val1 = clean_num(m[0])
                val2 = clean_num(m[1])
                if val1 > val2: val1, val2 = val2, val1

                # Validation: must be in realistic range for Salary
                is_hourly = 10 <= val1 <= 150 and 10 <= val2 <= 150
                is_monthly = 1500 <= val1 <= 15000 and 1500 <= val2 <= 15000
                is_annual = 15000 <= val1 <= 300000 and 15000 <= val2 <= 300000

                if not (is_hourly or is_monthly or is_annual):
                    continue
                
                # Check ratio: salaries usually have a spread < 2.5x (rejects IDs/Postcodes mixed with salaries)
                if val2 / val1 > 2.5:
                    continue

                # Scoring based on context
                context_before = text[max(0, m_obj['start']-40):m_obj['start']].lower()
                context_after = text[m_obj['end']:m_obj['end']+40].lower()
                
                score = 0
                if re.search(salary_markers, context_before) or re.search(salary_markers, context_after):
                    score += 30
                if '€' in context_before or '€' in context_after or '€' in text[m_obj['start']:m_obj['end']]:
                    score += 20
                
                candidates.append(((val1, val2, is_hourly, is_monthly, is_annual), score))
            except: continue
            
        if candidates:
            # Pick best score
            best = max(candidates, key=lambda x: x[1])
            v = best[0]
            if v[2]: return v[0] * 1700, v[1] * 1700
            if v[3]: return v[0] * 12, v[1] * 12
            return v[0], v[1]
            
        # 2. Single value matching (fallback)
        # Capture numbers with currency symbols before/after or certain keywords
        single_val_patterns = [
            re.compile(rf'(?:ab|bis|bis\szu|around|salary|gehalt|vergütung|от|до|ca\.|approx\.|{curr_part})\s?({num_part})', re.I),
            re.compile(rf'({num_part})\s?(?:€|EUR|EURO|USD|[$£]|k)', re.I)
        ]
        
        for pattern in single_val_patterns:
            matches = pattern.finditer(text)
            for m in matches:
                try:
                    val_raw = m.group(1).lower().replace('k', '000')
                    # Remove all non-digit characters
                    val_raw = re.sub(r'[^\d.,]', '', val_raw)
                    
                    def clean_single(s):
                        s = s.replace(',', '.')
                        if '.' in s and len(s.split('.')[-1]) == 3:
                            s = s.replace('.', '')
                        return float(re.sub(r'[^\d.]', '', s))

                    val = clean_single(val_raw)
                    
                    if 15000 <= val <= 300000:
                        return val, val
                    if 1500 <= val < 15000:
                        return val * 12, val * 12
                    if 10 <= val <= 250: # Hourly
                        return val * 1700, val * 1700
                except: continue
        
        # 3. Last resort fallback: look for any large numbers if everything else failed
        raw_nums = re.findall(r'\b\d{1,3}(?:[.,]\d{3})+\b', text)
        if raw_nums:
            try:
                vals = []
                for rn in raw_nums:
                    v = float(rn.replace(',', '').replace('.', ''))
                    if 15000 <= v <= 200000: vals.append(v)
                if vals:
                    return min(vals), max(vals)
            except: pass
            
        return None, None


if __name__ == "__main__":

    m = DescriptionManager()
