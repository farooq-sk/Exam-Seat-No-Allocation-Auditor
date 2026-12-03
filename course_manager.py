import json, os, re
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config", "courses.json")

def normalize_text(value):
    return re.sub(r"[^A-Z0-9]", "", str(value).upper())

def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)

def save_config(config):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

def get_active_courses(config):
    return [c for c in config.get("courses", []) if c.get("active", True)]

def find_course(value, config):
    compact = normalize_text(value)
    found = []
    for course in get_active_courses(config):
        for alias in set(course.get("aliases", [])) | {course.get("code", "")}:
            key = normalize_text(alias)
            if key and key in compact:
                found.append((len(key), course))
    return sorted(found, key=lambda x: x[0], reverse=True)[0][1] if found else None

def detect_years(value, config):
    text, compact = str(value).upper(), normalize_text(value)
    found = []
    for year in config.get("academic_year_labels", ["FY", "SY", "TY"]):
        if re.search(rf"\\b{re.escape(year)}\\b", text) or any(
            (year + normalize_text(c.get("code", ""))) in compact
            for c in config.get("courses", [])
        ):
            found.append(year)
    return found

def add_course(config, name, code, duration, aliases=""):
    name, code = name.strip(), normalize_text(code)
    if not name or not code:
        raise ValueError("Course name and short code are required.")
    if any(normalize_text(c.get("code", "")) == code for c in config.get("courses", [])):
        raise ValueError(f"Course code {code} already exists.")
    alias_list = [code] + [a.strip() for a in aliases.split(",") if a.strip()]
    config.setdefault("courses", []).append({
        "name": name, "code": code, "aliases": alias_list,
        "duration": int(duration), "active": True
    })
    return config

def set_course_active(config, code, active):
    for course in config.get("courses", []):
        if normalize_text(course.get("code", "")) == normalize_text(code):
            course["active"] = bool(active)
            return config
    raise ValueError("Course not found.")
