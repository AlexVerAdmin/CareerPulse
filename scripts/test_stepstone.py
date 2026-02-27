import requests
from bs4 import BeautifulSoup
import sys
import os

def test_stepstone_direct():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.google.com/"
    }
    
    query = "analyst"
    domain_map = {
        "DE": {"url": "https://www.stepstone.de", "loc": "in-deutschland"}
    }
    cfg = domain_map["DE"]
    search_query = query.replace(' ', '-')
    dest_loc = cfg['loc']
    url = f"{cfg['url']}/jobs/{search_query}/{dest_loc}?page=1"
    
    print(f"Testing StepStone URL: {url}")
    try:
        response = requests.get(url, headers=headers, timeout=15)
        print(f"Status Code: {response.status_code}")
        print(f"Final URL: {response.url}")
        print(f"Response Headers: {response.headers}")
        print(f"Content Length: {len(response.text)}")
        
        with open("stepstone_debug.html", "w", encoding="utf-8") as f:
            f.write(response.text)
        print("HTML saved to stepstone_debug.html")
        
        soup = BeautifulSoup(response.text, "html.parser")
        articles = soup.find_all("article")
        print(f"Found {len(articles)} <article> tags")
        
        if len(articles) == 0:
            # Check for generic job-item classes or data-test attributes
            items = soup.find_all(attrs={"data-test": "job-item"})
            print(f"Found {len(items)} items with data-test='job-item'")
            
            # Check for typical StepStone selectors
            links = soup.find_all("a", href=lambda x: x and "/stellenangebote--" in x)
            print(f"Found {len(links)} links with '/stellenangebote--'")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_stepstone_direct()
