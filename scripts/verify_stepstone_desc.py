from src.description_manager import DescriptionManager
import os

def test():
    # Ensure we are in the right folder or use absolute path for DB
    db_path = os.path.join(os.getcwd(), "data", "career_pulse.sqlite")
    dm = DescriptionManager(db_path=db_path)
    
    url = "https://www.stepstone.de/stellenangebote--Junior-Datenanalyst-Operations-Research-m-w-d-Ottobrunn-bei-Muenchen-Hamburg-IABG-Industrieanlagen-Betriebsgesellschaft-mbH--13619283-inline.html"
    
    print(f"Fetching description for: {url}")
    desc = dm.fetch_description(url)
    
    if desc and not desc.startswith("ERROR"):
        print(f"Successfully fetched description! Length: {len(desc)}")
        print("\nPreview:")
        print(desc[:300] + "...")
    else:
        print(f"Failed to fetch: {desc}")

if __name__ == "__main__":
    test()
