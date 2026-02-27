import re
import hashlib

def clean_text(text):
    if not text:
        return ""
    # Фикс битой кодировки (MÃ¼nchen -> München)
    text = fix_mojibake(str(text))
    # Приводим к нижнему регистру
    text = text.lower()
    
    # Удаляем (m/w/d), (f/m/d), (gn) и прочие гендерные приписки
    text = re.sub(r'[\(\[/]*(m/w/d|f/m/d|w/m/d|m/f/d|gn|m/w/x|x/m/w|d/m/w|w/m/x|all genders|any gender)[\)\]/]*', '', text, flags=re.IGNORECASE)
    
    # Удаляем правовые формы компаний (GmbH, AG, SE и т.д.)
    text = re.sub(r'\b(gmbh|ag|se|kg|limited|ltd|inc|llc|gbr|co\.? kg|kgaa|mbh)\b', '', text)
    
    # Очищаем от ключевых слов "remote", "hybrid" и т.д. для более чистого сравнения
    text = re.sub(r'\b(remote|hybrid|homeoffice|home office|100%|on-site|onsite|work from home)\b', '', text)

    # Очищаем от спецсимволов и лишних пробелов
    text = re.sub(r'[^a-z0-9а-яё ]', ' ', text)
    return " ".join(text.split()).strip()

def fix_mojibake(text):
    if not text: return ""
    if not isinstance(text, str):
        text = str(text)
    # Common UTF-8 to Latin-1 mis-mappings
    substitutions = {
        'Ã¼': 'ü', 'Ã¶': 'ö', 'Ã¤': 'ä',
        'Ã\x9c': 'Ü', 'Ã\x96': 'Ö', 'Ã\x84': 'Ä',
        'Ã\x9f': 'ß', 'Ã\x81': 'Á', 'Ã©': 'é',
        'Ã': 'à', 'Ã\xa1': 'á', 'Ã\xad': 'í',
        'Ã³': 'ó', 'Ãº': 'ú', 'Ã±': 'ñ',
        'MÃ1/4nchen': 'München', 'ZÃ1rich': 'Zürich', # specific common ones
        'MÃ14nchen': 'München', # sometimes seen due to different interpretation
        'Ã«': 'ë', 'â\x80\x93': '-', 'â\x80\x94': '-',
        'â\x80\x99': "'", 'â\x80\x98': "'", 'â\x80\x9c': '"', 'â\x80\x9d': '"'
    }
    for old, new in substitutions.items():
        text = text.replace(old, new)
    
    # Double fix for very broken ones like MÃ1/4nchen -> MÃ¼nchen -> München
    # But usually just one pass is enough if we use standard mappings
    try:
        # If it's already UTF-8 masquerading as Latin-1
        return text.encode('latin-1').decode('utf-8')
    except:
        return text

def normalize_location(loc):
    if not loc or loc.lower() in ["deutschland", "germany", "de", "at", "ch", "remote", "nationwide", "home office", "homeoffice", "unknown"]:
        return "Remote/Deutschland"
    
    # Фикс кодировки
    loc = fix_mojibake(loc)
    
    # Если формат "City, State", берем City
    if "," in loc:
        loc = loc.split(",")[0]
    
    # Очистка от почтовых индексов и лишних слов (типа "Berlin city", "Frankfurt am Main (Hessen)")
    loc = re.sub(r'\d{5}', '', loc)
    loc = loc.replace(" - ", " ").replace("/", " ")
    
    # Маппинг для склейки разных названий одного города
    mapping = {
        'frankfurt': 'Frankfurt am Main',
        'ffm': 'Frankfurt am Main',
        'münchen': 'München',
        'munich': 'München',
        'köln': 'Köln',
        'cologne': 'Köln',
        'nürnberg': 'Nürnberg',
        'nuremberg': 'Nürnberg',
        'düsseldorf': 'Düsseldorf',
        'hannover': 'Hannover',
        'zürich': 'Zürich (CH)',
        'zurich': 'Zürich (CH)',
        'wien': 'Wien (AT)',
        'vienna': 'Wien (AT)',
        'berlin': 'Berlin',
        'hamburg': 'Hamburg'
    }
    
    loc_clean = loc.lower().strip()
    # Ищем точное вхождение названия города в строку
    for key, val in mapping.items():
        if key in loc_clean:
            return val
    
    # Добавим обработку умлаутов для поиска (Munchen -> München)
    umlaut_map = {
        'munchen': 'München',
        'koln': 'Köln',
        'nurnberg': 'Nürnberg',
        'dusseldorf': 'Düsseldorf',
        'zurich': 'Zürich'
    }
    if loc_clean in umlaut_map:
        return umlaut_map[loc_clean]
            
    return loc.strip().title()

def get_job_signature(title, company, location):
    """
    Создает уникальный хеш на основе названия вакансии, компании и города.
    """
    t = clean_text(title)
    
    # Если компания Unknown, игнорируем её в хеше, чтобы склеить с нормальной записью
    c = clean_text(company)
    if not c or c in ["unknown", "rheine"]: # "rheine" sometimes appears as parsed error
        c = "any"
        
    # Для локации используем нормализатор
    l = clean_text(normalize_location(location))
    
    # Создаем строку-сигнатуру
    sig_string = f"{t}|{c}|{l}"
    return hashlib.md5(sig_string.encode()).hexdigest()

def simplify_title(title, company=None, location=None):
    """
    Удаляет (m/w/d), (gn) и прочие гендерные приписки для чистоты отображения.
    Также исправляет кодировку и удаляет дублирование частей (например, от Adzuna).
    """
    if not title: return ""
    title = fix_mojibake(title)
    
    # 1. Broadly identify all gender suffixes including all separators and bracket styles
    # Covers: (m/w/d), / f/m/d, (m,w,d), (all genders), (gn), [m/w/d], (m|w|d)
    gender_pat = r'[\(\[/|]*\b(m/w/d|f/m/d|w/m/d|m/f/d|gn|m/w/x|x/m/w|d/m/w|w/m/x|all\s?genders|any\s?gender|m,w,d|f,m,d|m/w/diverse|m/w/x|m/f/h|divers|m\|w\|d|m/w/d/x|w/m/d/x)\b[\)\]/|]*'
    clean = re.sub(gender_pat, '', title, flags=re.IGNORECASE)
    
    # Also catch common variations like dots: m.w.d or simple (m/w)
    clean = re.sub(r'[\(\[/]*m\.\s?w\.\s?d[\)\]/]*', '', clean, flags=re.IGNORECASE)
    clean = re.sub(r'\s+[\(/][mwf/]+[\)/]', '', clean, flags=re.IGNORECASE) # Catch (m/w), (w/m)
    
    # Remove stand-alone (m/f/d) or similar residue with more flexible patterns
    clean = re.sub(r'\s+[\(/][mfwdgnx/|,\s]+[\)/]', '', clean, flags=re.IGNORECASE)

    # 2. Handle site-specific garbage (StepStone/Adzuna)
    # StepStone often has trailing site name or "Job in Berlin"
    if company and str(company).lower() in clean.lower():
        clean = clean.replace(str(company), "").replace(str(company).upper(), "")
    
    # Split by common site separators: . ; | -
    parts = [p.strip() for p in re.split(r'[\.\;\|]', clean) if p.strip()]
    if len(parts) > 1:
        unique_parts = []
        seen_norms = set()
        
        comp_norm = re.sub(r'[^a-zA-Z0-9]', '', str(company or "")).lower()
        loc_norm = re.sub(r'[^a-zA-Z0-9]', '', str(location or "")).lower()

        for p in parts:
            p_norm = re.sub(r'[^a-zA-Z0-9]', '', p).lower()
            if p_norm and p_norm not in seen_norms:
                if comp_norm and p_norm == comp_norm: continue
                if loc_norm and p_norm == loc_norm: continue
                unique_parts.append(p)
                seen_norms.add(p_norm)
        
        clean = " ".join(unique_parts) if unique_parts else parts[0]
    
    # 3. Final cleanup of leading/trailing separators
    clean = re.sub(r'^\s*[\-/|,.]+\s*', '', clean) # leading
    clean = re.sub(r'\s*[\-/|,.!]+\s*$', '', clean) # trailing
    
    # Remove double spaces
    return re.sub(r'\s+', ' ', clean).strip()

if __name__ == "__main__":
    # Тест
    print(f"Signature 1: {get_job_signature('Data Analyst (m/w/d)', 'Google GmbH', 'Berlin')}")
    print(f"Signature 2: {get_job_signature('Data Analyst', 'Google', 'Berlin city')}")
