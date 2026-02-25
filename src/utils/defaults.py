# Default settings for different specialties
SPECIALTY_DEFAULTS = {
    "Datenanalyst": {
        "roles": ["Datenanalyst", "Data Analyst", "Business Analyst", "BI Analyst", "Reporting Analyst"],
        "levels": ["Junior", "Entry Level", "Absolvent", "Trainee", "Internship", "Intern"],
        "sources": ["Adzuna", "StepStone", "Xing", "Arbeitsagentur"],
        "countries": ["DE"],
        "cities": [],
        "remote": ["On-site", "Hybrid", "Remote", "Remote preferred"],
        "exclude_keywords": ["Senior", "Lead", "Manager", "HR", "Sales"],
        "confirm_keywords": ["SQL", "Python", "Tableau", "Power BI", "Excel"]
    },
    "Python-Entwickler": {
        "roles": ["Python Developer", "Python-Entwickler", "Backend Developer", "Django Developer", "FastAPI"],
        "levels": ["Junior", "Entry Level", "Absolvent", "Trainee", "Internship", "Intern"],
        "sources": ["Adzuna", "StepStone", "Xing", "Arbeitsagentur"],
        "countries": ["DE"],
        "cities": [],
        "remote": ["On-site", "Hybrid", "Remote", "Remote preferred"],
        "exclude_keywords": ["Senior", "Lead", "Director", "Architect"],
        "confirm_keywords": ["Python", "Django", "FastAPI", "SQL", "Docker", "Git"]
    },
    "Webentwickler": {
        "roles": ["Webentwickler", "Frontend Developer", "Backend Developer", "Fullstack Developer", "JavaScript Developer"],
        "levels": ["Junior", "Entry Level", "Absolvent", "Trainee", "Internship", "Intern"],
        "sources": ["Adzuna", "StepStone", "Xing", "Arbeitsagentur"],
        "countries": ["DE"],
        "cities": [],
        "remote": ["On-site", "Hybrid", "Remote", "Remote preferred"],
        "exclude_keywords": ["Senior", "Lead", "C++", "Embedded"],
        "confirm_keywords": ["React", "JavaScript", "HTML", "CSS", "Node.js"]
    },
    "UX/UI-Designer": {
        "roles": ["UX Designer", "UI Designer", "UX/UI Designer", "Product Designer", "Webdesigner"],
        "levels": ["Junior", "Entry Level", "Absolvent", "Trainee", "Internship", "Intern"],
        "sources": ["Adzuna", "StepStone", "Xing", "Arbeitsagentur"],
        "countries": ["DE"],
        "cities": [],
        "remote": ["On-site", "Hybrid", "Remote", "Remote preferred"],
        "exclude_keywords": ["Senior", "Art Director", "Creative Lead"],
        "confirm_keywords": ["Figma", "Adobe XD", "Sketch", "Prototyping", "UX Research"]
    },
    "Marketplace Manager": {
        "roles": ["Marketplace Manager", "E-Commerce Manager", "Amazon Manager", "Shop Manager"],
        "levels": ["Junior", "Entry Level", "Absolvent", "Trainee", "Internship", "Intern"],
        "sources": ["Adzuna", "StepStone", "Xing", "Arbeitsagentur"],
        "countries": ["DE"],
        "cities": [],
        "remote": ["On-site", "Hybrid", "Remote", "Remote preferred"],
        "exclude_keywords": ["Senior", "Head of", "Retail Store Manager"],
        "confirm_keywords": ["Amazon", "eBay", "SEO", "Online Marketing", "Analysis", "E-Commerce"]
    },
    "Buchhaltung": {
        "roles": ["Buchhalter", "Finanzbuchhalter", "Bilanzbuchhalter", "Steuerfachangestellter", "Accountant"],
        "levels": ["Junior", "Entry Level", "Absolvent", "Trainee", "Internship", "Intern"],
        "sources": ["Adzuna", "StepStone", "Xing", "Arbeitsagentur"],
        "countries": ["DE"],
        "cities": [],
        "remote": ["On-site", "Hybrid", "Remote", "Remote preferred"],
        "exclude_keywords": ["Senior", "Leitung", "Head of", "Director", "Chief"],
        "confirm_keywords": ["DATEV", "SAP", "Excel", "Finanzen", "Buchhaltung", "Steuern"]
    }
}

# General lists for adding new items
ALL_SOURCES = ["Adzuna", "StepStone", "Xing", "Arbeitsagentur", "LinkedIn", "Indeed"]
ALL_COUNTRIES = ["DE", "AT", "CH", "UA", "PL", "GB", "US"]
ALL_REMOTE_OPTIONS = ["On-site", "Hybrid", "Remote", "Remote preferred"]

# Common cities in DACH region to help with search and normalization
ALL_CITIES = sorted([
    "Berlin", "München", "Hamburg", "Köln", "Frankfurt am Main", 
    "Stuttgart", "Düsseldorf", "Leipzig", "Dortmund", "Essen", 
    "Bremen", "Dresden", "Hannover", "Nürnberg", "Duisburg", 
    "Bochum", "Wuppertal", "Bielefeld", "Bonn", "Münster",
    "Karlsruhe", "Mannheim", "Augsburg", "Wiesbaden", "Gelsenkirchen",
    "Mönchengladbach", "Braunschweig", "Chemnitz", "Kiel", "Aachen",
    "Halle", "Magdeburg", "Freiburg im Breisgau", "Krefeld", "Lübeck",
    "Mainz", "Erfurt", "Oberhausen", "Rostock", "Kassel", "Hagen",
    "Hamm", "Saarbrücken", "Mülheim an der Ruhr", "Potsdam", "Ludwigshafen",
    "Oldenburg", "Leverkusen", "Osnabrück", "Solingen", "Heidelberg",
    "Herne", "Neuss", "Darmstadt", "Paderborn", "Regensburg", "Ingolstadt",
    "Würzburg", "Fürth", "Wolfsburg", "Offenbach am Main", "Ulm", "Heilbronn",
    "Pforzheim", "Göttingen", "Bottrop", "Recklinghausen", "Reutlingen",
    "Koblenz", "Bergisch Gladbach", "Erlangen", "Remscheid", "Jena", "Trier",
    "Salzburg", "Wien", "Graz", "Linz", "Innsbruck", "Zürich", "Bern", "Luzern", 
    "Basel", "Genève", "Lausanne", "Winterthur", "St. Gallen"
])
