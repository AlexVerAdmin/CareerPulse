import requests
import time
import os
from dotenv import load_dotenv
from datetime import datetime
from scrapers.api_usage_tracker import ApiUsageTracker
from utils.config_manager import ConfigManager

load_dotenv()

class AdzunaScraper:
    def __init__(self):
        self.app_id = os.getenv("ADZUNA_APP_ID")
        self.app_key = os.getenv("ADZUNA_APP_KEY")
        self.base_url = "https://api.adzuna.com/v1/api/jobs"
        self.usage = ApiUsageTracker(service="adzuna")
        self.config = ConfigManager()
        
        # Load user limits or defaults
        app_settings = self.config.get_app_settings()
        try:
            daily = int(app_settings.get("adzuna_daily_limit", 250))
        except:
            daily = 250
            
        try:
            monthly = int(app_settings.get("adzuna_monthly_limit", 2500))
        except:
            monthly = 2500

        self.LIMITS = {
            "minute": 25,
            "daily": daily,
            "weekly": 1000,
            "monthly": monthly
        }

    def fetch_jobs(self, country="de", query="Data Analyst", location=None, page=1, results_per_page=50):
        status = self.usage.get_status()
        over_limit = False
        for period, count in status.items():
            limit = self.LIMITS.get(period, 999999)
            if count >= limit:
                from utils.logger import logger
                logger.log(f"Adzuna limit reached for {period}: {count}/{limit}", "WARNING")
                over_limit = True
                break
        if over_limit: return []

        url = f"{self.base_url}/{country.lower()}/search/{page}"
        params = {
            "app_id": self.app_id,
            "app_key": self.app_key,
            "results_per_page": results_per_page,
            "what": query,
            "content-type": "application/json"
        }
        if location:
            params["where"] = location

        all_jobs = []
        try:
            self.usage.track_hit()
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 404: return []
            response.raise_for_status()
            
            results = response.json().get('results', [])
            for job in results:
                # Try to preserve the original source name (e.g. LinkedIn, Indeed, etc.)
                # Adzuna usually provides it in job['source']['display_name']
                orig_source = job.get('source', {})
                if isinstance(orig_source, dict):
                    job['source'] = orig_source.get('display_name', 'Adzuna')
                else:
                    job['source'] = 'Adzuna'
                
                job['country_search'] = country.upper()
            
            all_jobs.extend(results)
        except Exception as e:
            from utils.logger import logger
            logger.log(f"Adzuna API error ({country}): {e}", "ERROR")
            
        return all_jobs
    def fetch_salary_history(self, country="de", query="Data Analyst"):
        """
        Получает исторические данные о зарплатах (тренды) для указанной роли и страны.
        Использует эндпоинт /history.
        """
        status = self.usage.get_status()
        for period, count in status.items():
            limit = self.LIMITS.get(period, 999999)
            if count >= limit:
                from utils.logger import logger
                logger.log(f"Adzuna History limit reached: {period.capitalize()} hits = {count}/{limit}", "WARNING")
                return {}

        url = f"{self.base_url}/{country.lower()}/history"
        params = {
            "app_id": self.app_id,
            "app_key": self.app_key, 
            "what": query,
            "content-type": "application/json"
        }
        try:
            self.usage.track_hit()
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                month_data = data.get('month', {})
                if not month_data:
                    print(f"    [!] Adzuna History: No data found for '{query}' in {country.upper()}")
                return month_data
            else:
                print(f"    [!] Adzuna History Error: Status {response.status_code} for '{query}' in {country.upper()}")
                return {}
        except Exception as e:
            print(f"    [!] Adzuna History Exception ({query}, {country}): {e}")
            return {}
