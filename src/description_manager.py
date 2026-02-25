import sqlite3
import requests
from bs4 import BeautifulSoup
import time
import random
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

class DescriptionManager:
    def __init__(self, db_path="data/jobs_database.sqlite"):
        self.db_path = db_path
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        ]

    def get_headers(self, url=None):
        ua = random.choice(self.user_agents)
        headers = {
            "User-Agent": ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Sec-Ch-Ua": '"Google Chrome";v="125", "Chromium";v="125", "Not.A/Brand";v="24"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Pragma": "no-cache",
            "Cache-Control": "no-cache"
        }
        if url:
             domain = url.split('/')[2] if '//' in url else url
             if 'stepstone' in url:
                 # Stepstone is VERY sensitive. Using a "neutral" referer or no referer.
                 headers["Referer"] = "https://www.google.com/"
                 headers["Sec-Fetch-Site"] = "cross-site"
             else:
                 headers["Referer"] = f"https://{domain}/"
        return headers

    def get_pending_vacancies(self, limit=100):
        # Ищем вакансии, где описание слишком короткое (< 600 символов) 
        # или совпадает с заголовком (что часто бывает у агрегаторов)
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
        """
        Универсальный помощник для извлечения данных из JSON-LD.
        Возвращает словарь с найденными полями.
        """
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
                            # 1. Описание
                            if 'description' in item:
                                content_html = item['description']
                                clean_soup = BeautifulSoup(content_html, 'html.parser')
                                results["description"] = clean_soup.get_text(" ", strip=True)
                            
                            # 2. Зарплата (baseSalary)
                            salary = item.get('baseSalary')
                            if isinstance(salary, dict):
                                value = salary.get('value')
                                if isinstance(value, dict):
                                    results["salary_min"] = value.get('minValue') or value.get('value')
                                    results["salary_max"] = value.get('maxValue') or value.get('value')
                            
                            # Если нашли главные данные, можно выходить (обычно JobPosting один на странице)
                            if results["description"]:
                                return results
                except:
                    continue
        except:
            pass
        return results if results["description"] else None

    def extract_salary_from_text(self, text):
        """
        Regex-based fallback for extracting salary from raw text.
        Supports patterns like '30.000 € - 45.000 €', '50000 EUR/Jahr', etc.
        """
        if not text: return None, None
        
        # Normalize text: remove non-breaking spaces and common noise
        text = text.replace('\u00a0', ' ').replace('&nbsp;', ' ')
        
        # Regex for German/European salary formats
        # Matches: 30.000, 30 000, 30000 followed by symbol or code
        salary_pattern = r'(\d{2}[.,\s]?\d{3})\s?(?:€|EUR|Euro)'
        
        matches = re.findall(salary_pattern, text)
        if not matches:
             return None, None
             
        def clean_num(s):
            return float(re.sub(r'[.,\s]', '', s))
            
        try:
            nums = sorted([clean_num(m) for m in matches])
            if len(nums) >= 2:
                # If we have multiple numbers, assume the first 2 are min/max
                # Check if they are actually in the "salary range" (e.g. > 15000 but < 300000)
                valid_nums = [n for n in nums if 15000 < n < 300000]
                if len(valid_nums) >= 2:
                    return valid_nums[0], valid_nums[-1]
                elif len(valid_nums) == 1:
                    return valid_nums[0], None
            elif len(nums) == 1:
                val = nums[0]
                if 15000 < val < 300000:
                    return val, None
        except:
            pass
            
        return None, None

    def scrape_stepstone(self, html):
        """
        Извлекает данные вакансии с сайта StepStone.
        """
        # 1. Сначала пробуем JSON-LD (самый надежный способ)
        data = self.scrape_json_ld(html)
        if data: return data

        # 2. Fallback: Современные и старые CSS селекторы
        try:
             soup = BeautifulSoup(html, 'html.parser')
             # Разные варианты контейнеров StepStone
             content = soup.find('div', {'data-testid': 'job-description'}) or \
                       soup.find('div', class_=lambda x: x and 'JobDescription' in x) or \
                       soup.find('div', class_='js-app-ld-ContentBlock') or \
                       soup.find('div', class_=re.compile(r'job-description-content|jobDescription'))
             
             if content:
                 # Clear redundant elements inside description if any
                 for noise in content.find_all(['button', 'script', 'style']):
                     noise.decompose()
                 return {"description": content.get_text(" ", strip=True), "salary_min": None, "salary_max": None}
             
             # Last try: if "JobPosting" type is missing but text is there
             all_text = soup.get_text(" ", strip=True)
             if "Zusammenfassung" in all_text and "Profil" in all_text:
                 # This looks like a valid job page text
                 return {"description": all_text, "salary_min": None, "salary_max": None}

        except:
            pass
        return None

    def scrape_adzuna_redirect(self, url):
        try:
            session = requests.Session()
            # If StepStone, prime the session by hitting the homepage first to get cookies
            if 'stepstone' in url:
                try:
                    domain = "https://www.stepstone.de" if ".de" in url else "https://www.stepstone.at"
                    session.get(domain, headers=self.get_headers(domain), timeout=5)
                    time.sleep(0.5)
                except:
                    pass

            session.headers.update(self.get_headers(url))
            res = session.get(url, timeout=15, allow_redirects=True)
            
            # If 403, try again with a delay and a different context
            if res.status_code == 403:
                time.sleep(1.5 + random.random())
                headers = self.get_headers(url)
                # Try masquerading as a mobile device for StepStone
                if 'stepstone' in url:
                    headers["User-Agent"] = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
                    headers["Sec-Ch-Ua-Mobile"] = "?1"
                    headers["Sec-Ch-Ua-Platform"] = '"iOS"'
                    
                res = session.get(url, headers=headers, timeout=15, allow_redirects=True)

            if res.status_code == 403:
                # One last "Desperation" try: use a very simple browser header
                time.sleep(1.0)
                headers = { "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36" }
                res = session.get(url, headers=headers, timeout=15, allow_redirects=True)

            # --- EXPERIMENTAL StepStone 403 Bypass: try simplified URL if ID exists ---
            if res.status_code == 403 and 'stepstone' in url:
                # Extract ID from urls like ...--some-title--12345-inline.html
                # Match a sequence of digits before '.html' or '-inline'
                match = re.search(r'--(\d+)(?:-inline)?\.html', url)
                if match:
                    job_id = match.group(1)
                    domain = "www.stepstone.de" if "stepstone.de" in url else "www.stepstone.at"
                    alt_url = f"https://{domain}/stellenangebote--{job_id}.html"
                    # Try a fresh request to the normalized URL
                    time.sleep(1.0)
                    res = session.get(alt_url, headers=self.get_headers(alt_url), timeout=15, allow_redirects=True)
            # --------------------------------------------------------------------------

            if res.status_code == 403:
                return res.url, "ERR_403"
            if res.status_code == 404:
                return res.url, "ERR_404"
            
            # Проверка на капчу в тексте
            text_lc = res.text.lower()
            if "captcha" in text_lc or "blocked" in text_lc or "suspicious activity" in text_lc or "access denied" in text_lc:
                return res.url, "ERR_403"
                
            return res.url, res.text
        except Exception:
            return url, None

    def update_vacancy_fields(self, signature, data):
        """
        Обновляет описание и зарплату в базе, только если новые данные "лучше".
        """
        desc = data.get('description')
        s_min = data.get('salary_min')
        s_max = data.get('salary_max')

        if not desc or len(desc) < 300:
            return False
            
        # Защита от мусора (страниц блокировки, капчи, списков стран)
        garbage_markers = [
            "verdächtiges Verhalten", "suspicious behavior", "captcha",
            "bitte das richtige land auswählen", "choose the correct country",
            "united kingdom australia österreich", "systeme haben ungewöhnliches verhalten"
        ]
        if any(marker in desc.lower() for marker in garbage_markers):
            return False

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Обновляем описание, если оно длиннее текущего
        cursor.execute('''
            UPDATE vacancies SET 
                description = CASE 
                    WHEN length(?) > length(description) THEN ? 
                    ELSE description 
                END,
                salary_min = COALESCE(salary_min, ?),
                salary_max = COALESCE(salary_max, ?)
            WHERE signature = ?
        ''', (desc, desc, s_min, s_max, signature))
        
        updated = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return updated

    def scrape_xing(self, html):
        # 1. Пробуем JSON-LD
        data = self.scrape_json_ld(html)
        if data: return data

        # 2. Fallback: Селекторы
        soup = BeautifulSoup(html, 'html.parser')
        content = soup.find('div', class_=re.compile(r'job-description|description'))
        if not content:
            content = soup.find('main')
        
        if content:
            return {"description": content.get_text(" ", strip=True), "salary_min": None, "salary_max": None}
        return None

    def scrape_arbeitsagentur(self, html):
        """
        Извлекает описание с сайта Arbeitsagentur (обычно через JSON-LD).
        """
        return self.scrape_json_ld(html)

    def _process_one(self, row):
        sig, url, source, title = row
        try:
            # Рандомная пауза перед запросом, чтобы не "долбить" сервер
            time.sleep(random.uniform(0.5, 2.5))
            final_url, html = self.scrape_adzuna_redirect(url)
            
            if html == "ERR_403": return "403_forbidden"
            if html == "ERR_404": return "404_not_found"
            if not html: return "connection_error"
            
            data = None
            if 'stepstone.de' in final_url:
                data = self.scrape_stepstone(html)
            elif 'xing.com' in final_url:
                data = self.scrape_xing(html)
            elif 'arbeitsagentur.de' in final_url:
                data = self.scrape_arbeitsagentur(html)
            else:
                data = self.scrape_json_ld(html)
                if not data:
                    soup = BeautifulSoup(html, 'html.parser')
                    for tag in ['script', 'style', 'nav', 'footer', 'header', 'aside']:
                        for match in soup.find_all(tag): match.decompose()
                    paragraphs = soup.find_all(['p', 'div', 'li'])
                    text_blocks = [p.get_text(" ", strip=True) for p in paragraphs if len(p.get_text()) > 100]
                    desc = "\n".join(text_blocks)
                    if desc:
                        data = {"description": desc, "salary_min": None, "salary_max": None}
            
            if not data or not data.get('description'):
                # Добавим в лог домен, который не смогли распарсить (информативно)
                domain = final_url.split('/')[2] if '//' in final_url else final_url
                # return f"parsing_failed_{domain}" 
                return "parsing_failed"
                
            if len(data['description']) < 500:
                return "too_short"

            if self.update_vacancy_fields(sig, data):
                return "ok"
            
            return "ok_no_change" # Описание уже было длинным
        except Exception as e:
            return f"error_{type(e).__name__}"

    def run_parallel(self, limit=50, max_workers=5):
        pending = self.get_pending_vacancies(limit)
        total_pending = len(pending)
        print(f"[Desc] Обработка {total_pending} вакансий в {max_workers} потоках...")
        
        stats = {
            "ok": 0, "ok_no_change": 0, "403_forbidden": 0, "404_not_found": 0, 
            "parsing_failed": 0, "too_short": 0, "connection_error": 0
        }
        
        last_reported = 0
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_url = {executor.submit(self._process_one, row): row for row in pending}
            for future in as_completed(future_to_url):
                res = future.result()
                if res in stats:
                    stats[res] += 1
                elif str(res).startswith("error"):
                    stats["error"] = stats.get("error", 0) + 1
                else:
                    stats["other"] = stats.get("other", 0) + 1
                
                # Печатаем прогресс каждые 50 штук
                processed = sum(stats.values())
                current_milestone = (processed // 50) * 50
                if current_milestone > last_reported:
                    print(f"  [Progress] Обработано: {processed}/{total_pending}...")
                    last_reported = current_milestone
        
        print("\n[Desc] Завершено. Результаты:")
        print(f"  [+] Успешно обновлено: {stats['ok']}")
        if stats['ok_no_change'] > 0: print(f"  [~] Уже актуально: {stats['ok_no_change']}")
        if stats['403_forbidden'] > 0: print(f"  [!] Заблокировано (403): {stats['403_forbidden']}")
        if stats['404_not_found'] > 0: print(f"  [!] Не найдено (404): {stats['404_not_found']}")
        if stats['too_short'] > 0: print(f"  [-] Слишком короткие: {stats['too_short']}")
        if stats['parsing_failed'] > 0: print(f"  [-] Не удалось извлечь: {stats['parsing_failed']}")
        if stats['connection_error'] > 0: print(f"  [?] Ошибка сети: {stats['connection_error']}")
        if stats.get('error', 0) > 0: print(f"  [!] Ошибок скрипта: {stats['error']}")
        
        return stats['ok']

    def fetch_description(self, url):
        """Used by GUI to fetch description for a single URL."""
        try:
            final_url, html = self.scrape_adzuna_redirect(url)
            if not html or html in ["ERR_403", "ERR_404"]:
                return f"ERROR_CODE: {html}\nURL: {url}\nFinal URL: {final_url if final_url else 'N/A'}\nStatus: Access Denied or Not Found."
            
            data = None
            if 'stepstone.de' in final_url:
                data = self.scrape_stepstone(html)
            elif 'xing.com' in final_url:
                data = self.scrape_xing(html)
            elif 'arbeitsagentur.de' in final_url:
                data = self.scrape_arbeitsagentur(html)
            else:
                # Universal fallback for any other site
                soup = BeautifulSoup(html, 'html.parser')
                
                # Try to find JSON-LD first even on unknown sites
                data = self.scrape_json_ld(html)
                if not data:
                    # Clean the soup from noise
                    for tag in ['script', 'style', 'nav', 'footer', 'header', 'aside', 'form', 'button', 'svg']:
                        for match in soup.find_all(tag): 
                            match.decompose()
                    
                    # Look for the largest text container
                    potential_containers = soup.find_all(['div', 'article', 'section', 'main'])
                    best_content = ""
                    for cont in potential_containers:
                        text = cont.get_text(" ", strip=True)
                        if len(text) > len(best_content):
                            best_content = text
                    
                    if len(best_content) > 200:
                        data = {"description": best_content}

            if data and data.get('description'):
                return data['description']
            
            # Last resort: just give me anything with text
            # Ensure soup is available even if we took a specific path above
            if 'soup' not in locals():
                soup = BeautifulSoup(html, 'html.parser')

            raw_text = soup.get_text(" ", strip=True)
            if len(raw_text) > 200:
                return raw_text
            
            return f"Could not extract description content. (HTML Length: {len(html)})"
        except Exception as e:
            return f"Error: {e}"

if __name__ == "__main__":
    manager = DescriptionManager()
    manager.run_parallel(limit=20, max_workers=5)
