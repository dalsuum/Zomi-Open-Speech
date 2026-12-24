"""Editorial prompt format. A target is one word, spoken in a whole sentence."""
import csv
import io
import re
import unicodedata

TOPICS = ("greetings", "home", "food", "time", "travel", "nature", "learning", "numbers", "other")
FIELDS = ["topic", "word", "text", "goal"]


def clean(value):
    if not isinstance(value, str):
        raise ValueError("Missing field")
    return unicodedata.normalize("NFC", " ".join(value.split()))


def parse_csv(content: str):
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), strict=True)
    if reader.fieldnames != FIELDS:
        raise ValueError("Required CSV header: topic,word,text,goal")
    result, words, scripts = [], set(), set()
    for line, row in enumerate(reader, start=2):
        try:
            topic, word, text, count = [clean(row[k]) for k in FIELDS]
            word = word.lower()
            goal = int(count)
            if None in row or topic not in TOPICS or not 1 <= goal <= 500:
                raise ValueError()
            if not 1 <= len(word) <= 35 or not 2 <= len(text) <= 125 or not text[0].isalpha():
                raise ValueError()
            for s, punct in [(word,"'-’"), (text," '-’.,?!“”")]:
                if any(x not in punct and not x.isalpha() and unicodedata.category(x) != "Mn" for x in s):
                    raise ValueError()
            if not word[0].isalpha() or word not in re.split(r'[ .,“”!?]+', text.lower()) or len(text.split()) > 18:
                raise ValueError()
            if word in words or text.lower() in scripts:
                raise ValueError()
            words.add(word)
            scripts.add(text.lower())
            result.append((topic, word, text, goal))
        except (TypeError, ValueError, KeyError) as e:
            raise ValueError(f"Row {line}: check topic, unique focus word, short sentence containing that word and goal (1–500).") from e
    if not 1 <= len(result) <= 400:
        raise ValueError("Supply 1–400 prompts in a batch.")
    return result
