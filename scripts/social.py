"""Portable Reels/Shorts production. Raw reviews never enter the render props."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

from lib import overpass, registry, portrait
from render_one import npm_bin, remotion_browser_args

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".studio"
EUROPE = ROOT / "data/europe.json"
CENTRAL = {"Бары": 'amenity=bar', "Кафе": 'amenity=cafe',
           "Рестораны": 'amenity=restaurant', "Бутики": 'shop=boutique'}
RESIDENTIAL = {"Парки": 'leisure=park', "Аптеки": 'amenity=pharmacy',
               "Продукты": 'shop~"^(supermarket|convenience)$"'}
TRANSIT = {"Остановки": 'public_transport=platform', "Станции": 'railway=station'}
TOPICS = {
    "транспорт": "метро|транспорт|автобус|трамва|останов|поезд|tram|bus|subway|metro|bahn|öpnv|haltestell",
    "зелень": r"парк(?!овк)|сквер|деревь|зелен|зелён|\bparks?\b|green|grün",
    "шум": "шум|громк|nois|laut|lärm",
    "тишина": "тих|тишин|спокой|quiet|ruhig",
    "магазины": "магазин|маркет|shop|einkauf|geschäfte|läden",
    "кафе и рестораны": "кафе|ресторан|кофе|café|cafe|restaurant",
    "пробки": "пробк|затор|traffic|stau",
    "парковка": "парковк|паркинг|parking|parkplatz",
    "жильё": "аренд|квартир|жиль|rent|miete",
    "безопасность": "безопас|опасн|safe|sicher",
}


def read(path, default=None):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else default


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def places():
    result = {}
    for group in ("districts", "micros"):
        for i in read(ROOT / f"data/catalog/{group}.json")["items"]:
            if i["status"] not in ("geometry_ok", "rendered") or i["category"] == "excluded":
                continue
            key = i["id"]
            d = read(ROOT / f"data/props/{key}.json", {}).get("district", {})
            result[key] = dict(d, id=key, name=i["name"], city="Москва", country="Россия",
                               category=i["category"], slug=i["slug"], polygon=d.get("polygon", []),
                               profile="mixed")
    result.update(read(EUROPE, {}))
    result.update(read(ROOT / "data/berlin.json", {}))
    result.update(read(ROOT / "data/west.json", {}))
    stats = read(ROOT / "data/portraits.json", {})
    for key, item in result.items():
        report = stats.get(key, {})
        tags = report.get("tags", [])
        item.update(profile=tags[0][0] if tags else "mixed", tags=tags, scores=report.get("scores", {}),
                    snapshot=report.get("date"), total=report.get("total"))
        item["level"] = ("Район" if item.get("parent") else "Округ") if item["city"]=="Берлин" else (
            {"district":"Район","micro":"Микрорайон","residential_complex":"ЖК","point":"Точка"}.get(item["category"],"Район"))
        if item["city"]=="Париж":
            item["level"]="Округ"
        if item.get("parent"):
            item["parentName"] = result[item["parent"]]["name"]
    return result


EN_TOPICS = {
    "транспорт":"public transport", "зелень":"green spaces", "шум":"noise",
    "тишина":"peace and quiet", "магазины":"shops", "кафе и рестораны":"cafés and restaurants",
    "пробки":"traffic", "парковка":"parking", "жильё":"housing", "безопасность":"safety",
}
EN_TRANSIT = {"Остановки":"Transit stops", "Станции":"Stations"}


def english_summary(text):
    # Upgrade summaries cached by the Russian studio without changing the raw reviews.
    if text.startswith("Частые темы — "):
        return "Common themes — " + ", ".join(EN_TOPICS.get(t,t) for t in text.split(" — ",1)[1].split(", "))
    return text


DE_TOPICS = {
    "транспорт":"ÖPNV", "зелень":"Grünflächen", "шум":"Lärm", "тишина":"Ruhe",
    "магазины":"Einkaufsmöglichkeiten", "кафе и рестораны":"Cafés und Restaurants",
    "пробки":"Staus", "парковка":"Parkplätze", "жильё":"Wohnen", "безопасность":"Sicherheit",
}
DE_LABELS = {
    "Dining":"Gastronomie","Education":"Bildung","Healthcare":"Gesundheit",
    "Groceries":"Lebensmittel","Sports":"Sport",
    "Бары":"Bars","Кафе":"Cafés","Рестораны":"Restaurants","Бутики":"Boutiquen",
    "Музеи":"Museen","Отели":"Hotels","Парки":"Parks","Аптеки":"Apotheken",
    "Продукты":"Lebensmittel","Школы":"Schulen","Зелень, %":"Grünfläche (%)",
    "Площадки":"Spielplätze","Спорт":"Sport","Промзоны, %":"Industrie (%)",
    "Склады":"Lager","Производства":"Fabriken","Сервисы":"Werkstätten",
    "Офисы":"Büros","Банки":"Banken","Памятники":"Denkmäler","Галереи":"Galerien",
    "Театры":"Theater","Вузы":"Hochschulen","Библиотеки":"Bibliotheken",
    "Детсады":"Kitas","Вода, %":"Wasser (%)","Магазины":"Geschäfte",
    "Торговые центры":"Einkaufszentren","Клубы":"Clubs","Остановки":"Haltestellen","Станции":"Bahnhöfe",
}
DE_CITIES = {"Берлин":"Berlin","Вена":"Wien","Москва":"Moskau","Париж":"Paris","Мадрид":"Madrid"}


def default_language(item):
    return "de" if item.get("country")=="Германия" else "en"


def switch_language(data, language):
    if language not in ("de","en"):
        raise ValueError("Неизвестный язык")
    old=data.get("language","en")
    if old!=language:
        texts=data.setdefault("texts",{})
        texts[old]={k:data.get(k,"") for k in ("summary","load","source")}
        for key in ("summary","load","source"):
            data[key]=texts.get(language,{}).get(key,"")
    data["language"]=language
    return data


def summarize(raw, language="en"):
    ratings, topics, lines = [], Counter(), []
    for line in raw.splitlines():
        if not line.strip():
            continue
        match = re.match(r'^([1-5])\s*\|\s*(.*)$', line.strip())
        if match:
            ratings.append(int(match[1]))
        text = match[2] if match else line.strip()
        lines.append(text)
        for label, pattern in TOPICS.items():
            if re.search(pattern, text.lower()):
                topics[label] += 1
    summary = ""
    if topics:
        prefix, words = ("Häufige Themen – ",DE_TOPICS) if language=="de" else ("Common themes — ",EN_TOPICS)
        summary = prefix + ", ".join(words[k] for k, _ in topics.most_common(3))

    return dict(reviewCount=len(lines), summary=summary, ratingCount=len(ratings),
                rating=round(sum(ratings)/len(ratings), 1) if ratings else None)


def counts(key):
    if not re.fullmatch(r"rel_\d+", key):
        raise ValueError("Для автоматического подсчёта нужна граница района.")
    filters = CENTRAL | RESIDENTIAL | TRANSIT
    query = f'[out:json][timeout:22];rel({int(key[4:])});map_to_area->.a;.a out count;'
    query += "".join(f'nwr(area.a)[{tag}];out count;' for tag in filters.values())
    data = overpass.query_overpass(query, retries=1, timeout=25)
    values = [int(e["tags"]["total"]) for e in data["elements"] if e["type"] == "count"]
    if data.get("remark") or len(values) != len(filters)+1 or values[0] != 1:
        raise ValueError("Нет полных данных по границе. Сохранены предыдущие значения.")
    return {k:v for k,v in zip(filters, values[1:]) if v > 0}


def details(key):
    cached = read(ROOT / "data/portraits.json", {}).get(key, {}).get("counts")
    if cached is None:
        cached = read(ROOT / "data/poi" / (key+".json"), {})
    local = read(LOCAL / (key+".json"), {})
    if "music" in local and "track" not in local:
        local["track"]="city-pulse"
    if local.get("schema") != 2:
        # Old versions persisted their guessed profile even if the user never chose one.
        local["profile"] = "auto"
        local["counts"] = {**{k:v for k,v in cached.items() if v}, **local.get("counts", {})}
    if local.get("summary"):
        local["summary"] = english_summary(local["summary"])
    return local


CITIES = {"Берлин":"Berlin","Вена":"Vienna","Москва":"Moscow","Париж":"Paris","Мадрид":"Madrid"}
TRACKS = {
    'city-pulse': 'City Pulse · лёгкий хаус',
    'night-tram': 'Night Tram · электро-хаус',
    'cafe-loop': 'Café Loop · джаз-хоп',
    'sunny-plaza': 'Sunny Plaza · латинский фанк',
    'park-walk': 'Park Walk · инди-поп',
    'metro-dash': 'Metro Dash · драм-н-бейс',
    'old-town': 'Old Town · вальс',
    'coastline': 'Coastline · афро-хаус',
    'blue-hour': 'Blue Hour · синтвейв',
    'river-lights': 'River Lights · UK garage',
}


def auto_track(key, offset=0):
    seed = int(hashlib.sha256(key.encode()).hexdigest()[:8],16)
    return list(TRACKS)[(seed+offset) % len(TRACKS)]


THEMES = ["navy","plum","forest","ember"]
PATTERNS = ["dots","grid","diagonal","rings"]


def layers(item):
    rows = read(ROOT / "data/layers" / (item.get("id","")+".json"), [])
    if rows and (rows[0]["title"]!="Dining" or any(len(r["points"])!=r["count"] for r in rows)):
        raise ValueError("Обновите data/layers из архива студии")
    # Density index: 50 at the category benchmark. It is not a review rating.
    for row, benchmark in zip(rows,[3,4,5,6,5]):
        density = row["count"] / max(.1,item["areaKm2"])
        row["score"] = round(100*density/(density+benchmark))
    return rows


def make_props(item, data):
    profile = data.get("profile", "auto")
    if profile == "auto":
        profile = item["profile"]
    title, labels = portrait.PROFILES[profile]
    if not item.get("tags") and data.get("profile", "auto") == "auto":
        title = ""
    language=data.get("language",default_language(item))
    de=language=="de"
    transit=DE_LABELS if de else EN_TRANSIT
    review = summarize(data.get("reviews", ""), language)
    if data.get("summary"):
        review["summary"] = english_summary(data["summary"])
    if re.search("[А-Яа-яЁё]", review["summary"] + data.get("load","")):
        raise ValueError("Введите сводку и загруженность на языке видео или пересоберите сводку.")
    if review["reviewCount"] and not review["summary"]:
        raise ValueError("Введите сводку вручную — темы не распознаны")
    values = data.get("counts", {})
    slides = layers(item)
    if de:
        for slide in slides:
            slide["title"]=DE_LABELS[slide["title"]]
    seed = int(hashlib.sha256(item.get('id','').encode()).hexdigest()[:8],16)
    track = data.get("track") or auto_track(item.get("id",""))
    if track not in TRACKS:
        raise ValueError("Неизвестная дорожка")
    # Omit the default track and ignore track choice in silent renders.
    audio = {"track":track} if data.get("music",True) and track!="city-pulse" else {}
    return dict(district=item, profile=profile, **review, **audio,
                slides=slides, dotPercent=data.get('dotPercent',65), dotSize=data.get('dotSize',5),
                theme=data.get('theme') or THEMES[seed%4], pattern=data.get('pattern') or PATTERNS[seed//4%4],
                average=round(sum(x['score'] for x in slides)/len(slides)) if slides else None,
                profileName=title, index=item.get("scores",{}).get("Индекс"),
                cards=[[DE_LABELS[k] if de else k, values[k]] for k in labels if k in values][:4],
                transport="  ·  ".join(f"{transit[k]} {values[k]}" for k in TRANSIT if k in values),
                load=data.get("load", ""), music=data.get("music",True), templateVersion=7, language=language)


def ensure_cover(video, props, embedded=False):
    """Reuse the versioned JPEG, including when restoring a missing cover."""
    dest = video.with_suffix(".jpg")
    if dest.is_symlink():
        raise ValueError("Недопустимая ссылка на обложку")
    if dest.is_file() and dest.stat().st_size:
        return dest
    tmp = dest.with_suffix(".partial.jpg")
    if tmp.is_symlink():
        raise ValueError("Недопустимая ссылка на временный файл")
    # Prefer the local Remotion FFmpeg to avoid a second browser launch in batches.
    package = ROOT/"remotion/node_modules/@remotion"
    exe = {"win32":"compositor-win32-x64-msvc/ffmpeg.exe",
           "linux":"compositor-linux-x64-gnu/ffmpeg"}.get(sys.platform)
    if embedded and exe and (package/exe).is_file():
        try:
            subprocess.run([str(package/exe), "-loglevel", "error", "-y", "-i", str(video),
                            "-frames:v", "1", "-q:v", "2", str(tmp)], check=True)
            if tmp.stat().st_size:
                tmp.replace(dest)
                return dest
        except (OSError, subprocess.CalledProcessError):
            pass
    propfile = LOCAL/"covers"/(video.stem+".json")
    save(propfile,dict(district=props["district"],theme=props["theme"],music=False))
    subprocess.run([npm_bin("npx"), "remotion", "still", "src/index.ts", "Social", str(tmp),
                    "--frame=0", "--jpeg-quality=95", f"--props={propfile}", *remotion_browser_args()],
                   cwd=ROOT/"remotion", check=True)
    if not tmp.stat().st_size:
        raise ValueError("Пустая обложка")
    tmp.replace(dest)
    return dest


def produce(key):
    item = places()[key]
    data = details(key)
    switch_language(data,data.get("language",default_language(item)))
    if data.get("auto", True) and not data.get("counts") and key.startswith("rel_"):
        print("Запрос статистики района…", flush=True)
        try:
            values = counts(key)
        except Exception as exc:
            raise RuntimeError("Статистика недоступна. Введите числа или отключите автозагрузку в студии.") from exc
        data["counts"] = values
        save(LOCAL / (key+".json"), data)
    props = make_props(item, data)
    digest = "sha1:" + hashlib.sha1(json.dumps(props, sort_keys=True).encode()).hexdigest()
    reg = registry.load()
    same = next((r for r in registry.renders(reg, key) if r.get("format") == "social"
                 and r["dataHash"] == digest), None)
    version = same["version"] if same else registry.next_version(reg, key, "social")
    out = ROOT / "output" / f'{item["slug"]}_social_v{version}.mp4'
    out.parent.mkdir(exist_ok=True)
    if not same and out.exists():
        raise ValueError("Файл уже существует вне реестра. Проверьте output.")
    if not out.exists() or not out.stat().st_size:
        propfile = LOCAL / "renders" / f"{key}.json"
        save(propfile, props)
        tmp = out.with_suffix(".partial.mp4")
        subprocess.run([npm_bin("npx"), "remotion", "render", "src/index.ts", "Social",
                        str(tmp), f"--props={propfile}", "--codec=h264", *remotion_browser_args()],
                       cwd=ROOT / "remotion", check=True)
        if not tmp.stat().st_size:
            raise ValueError("Пустой MP4")
        tmp.replace(out)
        registry.register_render(reg, key, item["name"], "output/"+out.name, digest,
                                 datetime.now(timezone.utc).isoformat(), version, fmt="social")
        registry.save(reg)
    caption = make_caption(item,props,data)
    out.with_suffix(".txt").write_text(caption, encoding="utf8")
    ensure_cover(out,props,embedded=True)
    return out


def make_caption(item,props,data):
    de=props["language"]=="de"
    city=(DE_CITIES if de else CITIES).get(item["city"],item["city"])
    name=item["name"] if item["city"]!="Москва" else item["slug"].replace("-"," ").title()
    caption=" · ".join(dict.fromkeys(x for x in [name,item.get("parentName"),city] if x))
    if props["slides"]:
        best=max(props["slides"],key=lambda x:x["score"])
        if de:
            density=("%.1f" % (best["count"]/max(0.1,item["areaKm2"]))).replace(".",",")
            caption += f'\n\n{best["title"]} erreicht {best["score"]} von 100 Punkten. Auf der Karte sind dafür {best["count"]} Orte erfasst, rund {density} pro km².'
            caption += f'\nGesamtwertung über fünf Kategorien: {props["average"]}/100. Die Werte beruhen auf der Dichte der erfassten Orte.'
        else:
            caption += f'\n\n{best["title"]} leads here with {best["count"]} mapped places. Five-category average: {props["average"]}/100.'
            caption += "\nScores reflect mapped places per km², not user ratings."
    if data.get("source"):
        caption += ("\nQuelle: " if de else "\nSource: ") + data["source"]
    if de:
        area="Bezirk" if item.get("level")=="Округ" else "Stadtteil"
        caption += f"\n\nWelchen {area} sollen wir als Nächstes zeigen? Schreib es in die Kommentare!\ncityportrait.app\n#{city} #CityPortrait #Stadtviertel"
    else:
        caption += f"\n\nWhich district should we explore next? Tell us in the comments!\ncityportrait.app\n#{city} #CityPortrait #Neighborhoods"
    return caption+"\n© OpenStreetMap contributors https://www.openstreetmap.org/copyright"



if __name__ == "__main__":
    print(produce(sys.argv[1]))
