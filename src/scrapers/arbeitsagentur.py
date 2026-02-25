import requests
import time

class ArbeitsagenturScraper:
    def __init__(self):
        self.api_url = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobs"
        self.headers = {
            "X-API-Key": "jobboerse-jobsuche",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
            "Origin": "https://www.arbeitsagentur.de",
            "Referer": "https://www.arbeitsagentur.de/",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site"
        }

    def fetch_jobs(self, query, page=1, size=50, country="DE", location="Deutschland"):
        params = {"was": query, "wo": location, "page": page, "size": size}
        all_jobs = []
        try:
            response = requests.get(self.api_url, params=params, headers=self.headers, timeout=15)
            if response.status_code != 200: return []
            
            items = response.json().get('stellenangebote', [])
            for item in items:
                ref_nr = item.get('refnr')
                all_jobs.append({
                    'id': ref_nr,
                    'title': item.get('titel'),
                    'company': item.get('arbeitgeber', 'Unknown'),
                    'location': item.get('arbeitsort', {}).get('ort', 'Deutschland'),
                    'url': f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref_nr}",
                    'created': item.get('aktuelleVeroeffentlichungsdatum'),
                    'source': 'arbeitsagentur',
                    'country_search': country.upper()
                })
            time.sleep(1)
        except Exception as e:
            from utils.logger import logger
            logger.log(f"Arbeitsagentur error: {e}", "ERROR")
            
        return all_jobs

    def get_job_description(self, job_id):
        # 1. First try: API (Fast, but prone to 403)
        urls = [
            f"https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobdetail/{job_id}",
            f"https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobs/{job_id}"
        ]
        
        for url in urls:
            try:
                response = requests.get(url, headers=self.headers, timeout=8)
                if response.status_code == 200:
                    data = response.json()
                    desc = data.get('stellenbeschreibung') or data.get('beschreibung')
                    if desc: return desc
            except:
                continue

        # 2. Second try: Scrape public Web Page (Fallback)
        # Often contains JSON-LD which we can parse
        web_url = f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{job_id}"
        try:
            from description_manager import DescriptionManager
            dm = DescriptionManager()
            # Reuse the browser-imitation logic
            final_url, html = dm.scrape_adzuna_redirect(web_url)
            if html and not html.startswith("ERR_"):
                data = dm.scrape_arbeitsagentur(html)
                if data and data.get('description'):
                    return data['description']
                
                # Fallback to general text extraction if JSON-LD missing
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, 'html.parser')
                # AA uses specific IDs or classes for description
                content = soup.find(id='ba-job-detail-description') or \
                          soup.find(class_='job-detail-description') or \
                          soup.find('main')
                
                if content:
                    return content.get_text(" ", strip=True)
            
            # 3. Third try: if we have raw HTML but parsing failed, return text anyway
            if html and len(html) > 500:
                from bs4 import BeautifulSoup
                return BeautifulSoup(html, 'html.parser').get_text(" ", strip=True)

            return f"FAILED TO FETCH DESCRIPTION (403/Blocked).\n\nDetails: The server blocked API access and the web-page fallback couldn't find the text.\nURL: {web_url}"
        except Exception as e:
            return f"Error during fallback scrape: {e}"

