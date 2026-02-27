import requests
from bs4 import BeautifulSoup
import time
import re

class XingScraper:
    def __init__(self):
        self.base_url = "https://www.xing.com/jobs/search"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7"
        }

    def _parse_salary(self, salary_str):
        if not salary_str: return None, None
        matches = re.findall(r'(\d{1,3}[\.\s]?\d{3})', salary_str)
        if matches:
            values = [float(m.replace('.', '').replace(' ', '')) for m in matches]
            values = [v for v in values if 20000 <= v <= 300000]
            if len(values) >= 2: return min(values), max(values)
            elif len(values) == 1: return values[0], values[0]
        return None, None

    def fetch_jobs(self, query, page=1, country="DE", location=None):
        all_jobs = []
        if not location:
            loc_map = {"DE": "Germany", "AT": "Austria", "CH": "Switzerland"}
            location = loc_map.get(country.upper(), "Germany")
        
        # page starts from 1 in search_tab, but XING uses offset based on 0, 20, 40...
        offset = (page - 1) * 20
        params = {
            "keywords": query, 
            "location": location,
            "offset": offset
        }
        try:
            response = requests.get(self.base_url, params=params, headers=self.headers, timeout=15)
            if response.status_code != 200: return []
            
            soup = BeautifulSoup(response.text, 'html.parser')
            job_links = soup.find_all('a', href=re.compile(r'/jobs/.*-\d+$'))
            
            for link in job_links:
                container = link.find_parent('article') or link
                full_text = container.get_text("|", strip=True)
                if "Jobs gefunden" in full_text[:20]: continue
                
                title_elem = container.find(['h2', 'h3'])
                title = title_elem.get_text(strip=True) if title_elem else link.get_text(strip=True).split("|")[0]
                
                # Пытаемся найти компанию более надежно
                company = "Unknown"
                company_elem = container.find('p', class_=re.compile(r'CompanyLine|company_line')) or \
                               container.find('span', class_=re.compile(r'CompanyName|company_name')) or \
                               container.find('div', class_=re.compile(r'companyName'))
                
                parts = [p.strip() for p in full_text.split("|") if p.strip()]
                if company_elem:
                    company = company_elem.get_text(strip=True)
                else:
                    # Попытка найти во второй части
                    if len(parts) > 1 and parts[1].lower() != title.lower():
                        company = parts[1]
                
                # Локация
                job_location = location
                loc_elem = container.find('p', class_=re.compile(r'LocationLine|location_line')) or \
                           container.find('span', class_=re.compile(r'LocationName|location_name')) or \
                           container.find('div', class_=re.compile(r'locationName|location_name'))
                
                if loc_elem:
                    job_location = loc_elem.get_text(strip=True)
                elif len(parts) > 2:
                    # Если компания нашлась в parts[1], то тут город
                    candidate = parts[2]
                    if any(char.isdigit() for char in candidate) or "," in candidate or len(candidate) < 20:
                        job_location = candidate

                # Санитарность полей (XING иногда мешает компанию и локацию)
                job_location = job_location.split("•")[0].strip()
                if company.lower() == title.lower() and len(parts) > 2:
                    company = parts[1] # fallback
                
                # Зарплата
                salary_text = re.search(r'(\d[\d\.\s]*€|\d[\d\.\s]*\s*Euro|от\s*[\d\.\s]+)', full_text, re.I)
                salary_min, salary_max = self._parse_salary(salary_text.group(0) if salary_text else "")
                
                url = link['href']
                if url.startswith('/'): url = "https://www.xing.com" + url
                
                all_jobs.append({
                    'id': url.split('-')[-1],
                    'title': title,
                    'company': company,
                    'location': job_location,
                    'url': url,
                    'salary_min': salary_min,
                    'salary_max': salary_max,
                    'source': 'xing',
                    'country_search': country.upper()
                })
            time.sleep(1)
        except Exception as e:
            print(f"  [!] Xing error: {e}")
            
        return all_jobs
