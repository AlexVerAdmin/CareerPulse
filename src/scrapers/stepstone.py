import requests
from bs4 import BeautifulSoup
import time
import re

class StepStoneScraper:
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

    def fetch_jobs(self, query, page=1, country="DE", location=None):
        all_jobs = []
        # Сопоставляем домены и локации
        domain_map = {
            "DE": {"url": "https://www.stepstone.de", "loc": "in-deutschland"},
            "AT": {"url": "https://www.stepstone.at", "loc": "in-österreich"},
            "CH": {"url": "https://www.stepstone.ch", "loc": "in-schweiz"}
        }
        
        cfg = domain_map.get(country.upper(), domain_map["DE"])
        
        # If location is provided, we use it. Otherwise, use country default.
        if location:
            dest_loc = f"in-{location.replace(' ', '-')}"
        else:
            dest_loc = cfg['loc']
        
        search_query = query.replace(' ', '-')
        url = f"{cfg['url']}/jobs/{search_query}/{dest_loc}?page={page}"
        try:
            response = requests.get(url, headers=self.headers, timeout=15)
            if response.status_code != 200: return []
            
            soup = BeautifulSoup(response.text, "html.parser")
            for item in soup.find_all("article"):
                # New selectors based on recent StepStone HTML structure
                link_elem = item.find("a", href=re.compile(r"/stellenangebote--"))
                if not link_elem: continue
                
                title = link_elem.get_text(strip=True)
                job_url = link_elem["href"]
                if not job_url.startswith("http"): job_url = cfg['url'] + job_url
                
                # Извлечение ID
                id_match = re.search(r"-(\d+)\.html", job_url)
                job_id = id_match.group(1) if id_match else str(hash(job_url))
                
                # Попытка найти компанию через современные классы или data-test
                company_elem = item.find("div", class_="res-2rr2wk") or \
                               item.find("span", class_=re.compile(r"res-1bl90s9|res-dhwsg9")) or \
                               item.find("div", {"data-test": "job-item-company-name"})
                
                company = company_elem.get_text(strip=True) if company_elem else "Unknown"
                
                # Попытка найти локацию
                location_elem = item.find("div", class_="res-12jlzgf") or \
                                item.find("span", class_=re.compile(r"res-skl634")) or \
                                item.find("div", {"data-test": "job-item-location"})
                
                location_val = location_elem.get_text(strip=True) if location_elem else ("Germany" if country=="DE" else country)
                
                # Если компания Unknown, попробуем вытащить из URL
                if company == "Unknown" and "--" in job_url:
                    url_parts = job_url.split("--")[1].split("-")
                    if len(url_parts) > 2:
                        company = " ".join(url_parts[-3:-1]).replace("-", " ").title()

                all_jobs.append({
                    "id": job_id,
                    "title": title,
                    "company": company,
                    "location": location_val,
                    "url": job_url,
                    "source": "stepstone",
                    "country_search": country.upper()
                })
            time.sleep(1)
        except Exception as e:
            from utils.logger import logger
            logger.log(f"StepStone error: {e}", "ERROR")
            
        return all_jobs
