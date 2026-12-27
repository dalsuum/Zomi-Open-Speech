"""Editorial prompt format. A target is one word, spoken in a whole sentence."""
import csv
import io
import re
import unicodedata

TOPICS = ("greetings", "home", "food", "time", "travel", "nature", "learning", "numbers", "other")
FIELDS = ["topic", "word", "text", "goal"]
MAX_ACTIVE = 10_000
MAX_BATCH = 400


def clean(value):
    if not isinstance(value, str):
        raise ValueError("Missing field")
    return unicodedata.normalize("NFC", " ".join(value.split()))


def wording(word, text):
    """Apply the same spelling and token boundaries to imports and individual corrections."""
    word, text = clean(word).lower(), clean(text)
    if not 1 <= len(word) <= 35 or not word[0].isalpha():
        raise ValueError("Enter one focus word of 1–35 characters, starting with a letter.")
    if not 2 <= len(text) <= 125 or not text[0].isalpha() or len(text.split()) > 18:
        raise ValueError("Start with a letter and use 2–125 characters and at most 18 words.")
    for s, punct in [(word,"'-’"), (text," '-’.,?!“”")]:
        if any(x not in punct and not x.isalpha() and unicodedata.category(x) != "Mn" for x in s):
            raise ValueError("Use a single focus word, letters and simple punctuation. Spell out numbers.")
    if word not in re.split(r'[ .,“”!?]+', text.lower()):
        raise ValueError("Include the focus word as a whole word in the sentence.")
    return word, text


def prompt_row(topic, word, text, goal):
    """Validate a new recording prompt from either the single form or a CSV row."""
    topic = clean(topic)
    if topic not in TOPICS:
        raise ValueError("Choose a topic from the list.")
    if type(goal) is not int or not 1 <= goal <= 500:
        raise ValueError("Enter a whole number from 1 to 500 for the speaker goal.")
    word, text = wording(word, text)
    return topic, word, text, goal


def script_key(text):
    """Keep word boundaries and spelling, ignoring case and sentence punctuation."""
    return " ".join(re.findall(r"[^ .,\u201c\u201d!?]+", clean(text).casefold().replace("’", "'")))


def parse_csv(content: str):
    reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), strict=True)
    if reader.fieldnames != FIELDS:
        raise ValueError("Required CSV header: topic,word,text,goal")
    result, scripts = [], set()
    for line, row in enumerate(reader, start=2):
        try:
            if None in row:
                raise ValueError()
            topic, word, text, goal = prompt_row(row["topic"], row["word"], row["text"], int(clean(row["goal"])))
            key = script_key(text)
            if key in scripts:
                raise ValueError("Repeated sentence")
            scripts.add(key)
            result.append((topic, word, text, goal))
        except (TypeError, ValueError, KeyError) as e:
            raise ValueError(f"Row {line}: check topic, focus word, unique sentence containing that word and goal (1–500).") from e
    if not 1 <= len(result) <= MAX_BATCH:
        raise ValueError(f"Supply 1–{MAX_BATCH} prompts in a batch.")
    return result
