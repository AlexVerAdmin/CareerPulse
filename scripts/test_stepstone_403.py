import requests
import random
import time

def test_stepstone_detail():
    url = "https://www.stepstone.de/stellenangebote--Junior-Datenanalyst-Operations-Research-m-w-d-Ottobrunn-bei-Muenchen-Hamburg-IABG-Industrieanlagen-Betriebsgesellschaft-mbH--13619283-inline.html"
    
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36"
    ]
    
    headers = {
        "User-Agent": random.choice(user_agents),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept-Encoding": "gzip, deflate, br",
        "Referer": "https://www.google.com/",
        "Connection": "keep-alive"
    }
    
    print(f"Testing URL: {url}")
    session = requests.Session()
    try:
        # Step 1: Prime cookies with a home page hit?
        # print("Priming session...")
        # session.get("https://www.stepstone.de/", headers=headers, timeout=10)
        # time.sleep(1)
        
        # Step 2: Get job page
        print("Fetching job page...")
        res = session.get(url, headers=headers, timeout=15)
        print(f"Status: {res.status_code}")
        print(f"Content Length: {len(res.text)}")
        
        if res.status_code == 403:
             print("403 Forbidden. Trying simplified URL...")
             import re
             match = re.search(r'--(\d+)(?:-inline)?\.html', url)
             if match:
                 job_id = match.group(1)
                 alt_url = f"https://www.stepstone.de/stellenangebote--{job_id}.html"
                 print(f"Trying Alt URL: {alt_url}")
                 time.sleep(2)
                 res2 = session.get(alt_url, headers=headers, timeout=15)
                 print(f"Alt URL Status: {res2.status_code}")
                 print(f"Alt URL Content Length: {len(res2.text)}")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_stepstone_detail()
