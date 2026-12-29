"""Refresh approved English Wikipedia topics during deployment, never per visitor."""
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CACHE = Path(__file__).resolve().parent / "guide-cache" / "references.json"
# Only these reviewed terms can enter the model prompt. Never pass wiki markup.
PAGES = {
    "Tedim language": ("language", ["Zopau", "Tedim", "Kuki-Chin", "Latin script", "Paite"]),
    "Tedim": ("town", ["Tedim", "town", "Chin State", "Myanmar"]),
    "Zomi people": ("identity", ["Zomi", "identity", "Myanmar", "India"]),
    "Chin people": ("identity", ["Chin", "Myanmar", "Kuki-Chin"]),
    "Tedim people": ("identity", ["Tedim", "Zomi", "Chin State"]),
}


def extract(pages):
    result = {}
    for page in pages:
        name = page.get("title")
        rev = page.get("lastrevid")
        if name not in PAGES or type(rev) is not int or rev <= 0:
            continue
        topic, terms = PAGES[name]
        lead = page.get("extract", "").casefold()
        matches = [word for word in terms if word.casefold() in lead]
        if len(matches) >= 2:
            result.setdefault(topic, []).append([name, rev, matches])
    return result


def refresh():
    params = dict(action="query", prop="info|extracts", titles="|".join(PAGES),
                  exintro=1, explaintext=1, exlimit=len(PAGES), format="json", formatversion=2)
    req = Request("https://en.wikipedia.org/w/api.php?" + urlencode(params),
                  headers={"User-Agent":"ZomiOpenSpeech/1.0 (https://github.com/dalsuum/Zomi-Open-Speech)"})
    with urlopen(req, timeout=12) as response:
        data = extract(json.loads(response.read(512000))["query"]["pages"])
    if not data.get("language"):
        raise ValueError("No Tedim language reference returned")
    CACHE.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=CACHE.parent, delete=False) as tmp:
        json.dump(data, tmp)
    os.chmod(tmp.name, 0o644)
    os.replace(tmp.name, CACHE)
    print("Wikipedia references refreshed:", ", ".join(sorted(data)))


def read():
    try:
        return json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return {}


if __name__ == "__main__":
    refresh()
