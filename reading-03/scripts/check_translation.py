"""Check a scientific translation alignment ledger."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata


NUMBERS = re.compile(r"(?:(?:<=|>=|[<>≤≥])\s*)?[+−-]?[0-9]+(?:[.,][0-9]+)*(?:[eE][+−-]?[0-9]+)?(?:\s*[%‰])?")


def normalized(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("a nonempty text field was expected")
    return " ".join(unicodedata.normalize("NFC", text).split())


def numbers(text):
    return Counter(token.replace("≤", "<=").replace("≥", ">=").replace("−", "-").replace(" ", "").lower() for token in NUMBERS.findall(text))


def ordered_ids(rows):
    ids = [normalized(row["id"]) for row in rows]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("passage IDs must be present and unique")
    return ids


def check(ledger):
    source = ledger["segments"]
    target = ledger["translations"]
    source_ids = ordered_ids(source)
    if source_ids != ordered_ids(target):
        return {"checked": 0, "issues": [{"kind": "passage_order_or_coverage"}]}
    glossary = [(normalized(term["source"]), normalized(term["target"])) for term in ledger.get("glossary", [])]
    by_source = {source.casefold(): (source, target) for source, target in glossary}
    if len(by_source) != len(glossary):
        raise ValueError("glossary source terms must be unique")
    terms = sorted(by_source, key=len, reverse=True)
    term_pattern = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(map(re.escape, terms))
                              + r")(?![A-Za-z0-9])", re.IGNORECASE) if terms else None
    issues = []
    for passage_id, original, translated in zip(source_ids, source, target):
        text = normalized(original["source"])
        translation = normalized(translated["target"])
        for token, difference in (numbers(text) - numbers(translation)).items():
            issues.append({"id": passage_id, "kind": "missing_number", "text": token, "count": difference})
        for token, difference in (numbers(translation) - numbers(text)).items():
            issues.append({"id": passage_id, "kind": "added_number", "text": token, "count": difference})
        for token in map(normalized, original.get("protected", [])):
            if not text.count(token) or text.count(token) != translation.count(token):
                issues.append({"id": passage_id, "kind": "protected_token", "text": token})
        occurrences = Counter(match[0].casefold() for match in term_pattern.finditer(text)) if term_pattern else {}
        for source_key, count in occurrences.items():
            if source_key not in by_source:
                continue
            term_source, term_target = by_source[source_key]
            if count > translation.count(term_target):
                issues.append({"id": passage_id, "kind": "glossary_drift", "text": term_source})
    return {"checked": len(source), "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    args = parser.parse_args()
    try:
        result = check(json.loads(args.ledger.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return bool(result["issues"])


if __name__ == "__main__":
    raise SystemExit(main())
