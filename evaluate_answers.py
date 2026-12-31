"""Score a human-reviewed CSV. No network requests or visitor data required."""
import csv
import sys

LANGUAGES = ("ctd", "my", "en")


def score(rows):
    groups = {lang: [] for lang in LANGUAGES}
    seen = set()
    for row in rows:
        lang = row["language"]
        key = lang, row["question"].strip().casefold()
        if lang not in groups or not key[1] or key in seen:
            raise ValueError(f"Invalid or duplicate case: {key}")
        seen.add(key)
        expected, actual = row["expected"], row["actual"]
        if {expected,actual} - {"answer","abstain"}:
            raise ValueError(f"Expected answer or abstain: {key}")
        factual = actual == "answer"
        if factual and any(row[field] not in ("yes","no") for field in ("correct","cited","supported")):
            raise ValueError(f"Missing reviewer judgment: {key}")
        correct = expected == actual and (not factual or row["correct"] == "yes")
        groups[lang].append((correct, factual, factual and row["cited"]=="yes",
                             factual and row["supported"]=="no",expected=="answer" and not factual,
                             expected=="abstain"))
    passed = True
    for lang, cases in groups.items():
        total = len(cases)
        good, answers, cited, unsupported, missed, negatives = map(sum,zip(*cases)) if total else (0,)*6
        if not answers or not negatives or negatives == total:
            print(lang,"incomplete: need answerable and unanswerable cases and factual responses")
            passed = False
            continue
        ok = good/total >= .95 and cited == answers and unsupported/answers <= .02
        print(lang, "pass" if ok else "fail", f"accuracy {good}/{total}, cited {cited}/{answers},",
              f"unsupported {unsupported}/{answers}, false abstentions {missed}")
        passed &= ok
    return passed


if __name__ == "__main__":
    with open(sys.argv[1],encoding="utf-8-sig",newline="") as stream:
        sys.exit(0 if score(csv.DictReader(stream)) else 1)
