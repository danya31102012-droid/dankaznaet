
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from pathlib import Path

RSS_FILE = Path("data/new.xml")
OUTPUT_FILE = Path("data/steam.json")

MAX_SEARCHES = 20
COUNTRY = "ru"
LANGUAGE = "english"

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", value).strip()

def similarity(a, b):
    a = re.sub(r"[^a-zа-яё0-9]", "", a.lower())
    b = re.sub(r"[^a-zа-яё0-9]", "", b.lower())
    if not a or not b:
        return 0
    return SequenceMatcher(None, a, b).ratio()

def fetch_json(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "DankaZnaetAI/1.0"}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))

def main():
    if not RSS_FILE.exists():
        raise FileNotFoundError("Не найден data/new.xml")

    root = ET.parse(RSS_FILE).getroot()
    items = root.findall(".//item")

    results = []
    seen = set()

    for item in items:
        title = clean(item.findtext("title", ""))

        if not title or title.lower() in seen:
            continue

        seen.add(title.lower())

        # Ограничиваем поиск, чтобы не создавать лишнюю нагрузку.
        if len(results) >= MAX_SEARCHES:
            break

        params = urllib.parse.urlencode({
            "term": title,
            "l": LANGUAGE,
            "cc": COUNTRY
        })

        url = (
            "https://store.steampowered.com/api/storesearch/?"
            + params
        )

        record = {
            "itch_title": title,
            "steam_match": None,
            "similarity": None,
            "steam_price": None,
            "currency": None,
            "steam_url": None,
            "status": "not_found"
        }

        try:
            data = fetch_json(url)
            candidates = data.get("items", [])

            best = None
            best_score = 0

            for candidate in candidates:
                name = candidate.get("name", "")
                score = similarity(title, name)

                if score > best_score:
                    best_score = score
                    best = candidate

            if best and best_score >= 0.78:
                price = best.get("price") or {}
                final = price.get("final")
                currency = price.get("currency")

                record.update({
                    "steam_match": best.get("name"),
                    "similarity": round(best_score, 3),
                    "steam_price": (
                        final / 100
                        if isinstance(final, (int, float))
                        else None
                    ),
                    "currency": currency,
                    "steam_url": (
                        "https://store.steampowered.com/app/"
                        + str(best.get("id", ""))
                        + "/"
                    ),
                    "status": "possible_match"
                })

        except Exception as error:
            record["status"] = "search_error"
            record["error"] = str(error)[:200]

        results.append(record)
        print("Processed:", title)

        time.sleep(1.2)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("Steam records:", len(results))

if __name__ == "__main__":
    main()
