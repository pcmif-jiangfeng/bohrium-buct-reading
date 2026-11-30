"""Check a scientific translation alignment ledger."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata


NUMBERS = re.compile(r"(?:(?:<=|>=|[<>≤≥])\s*)?[+−-]?[0-9]+(?:[.,][0-9]+)*(?:[eE][+−-]?[0-9]+)?(?:\s*[%‰])?")
MEASUREMENTS = re.compile(
    rf"(?<![A-Za-z0-9_.])({NUMBERS.pattern})\s*"
    r"(°[CF]|mAh|mV|kV|V|mA|A|MHz|kHz|Hz|mmol|mol|nM|[µμ]M|mM|"
    r"nm|[µμ]m|mm|cm|kg|mg|g|[µμ]L|mL|L|kPa|MPa|Pa)(?![A-Za-z0-9_])"
)


def normalized(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("a nonempty text field was expected")
    return " ".join(unicodedata.normalize("NFC", text).split())


def numbers(text):
    return Counter(numeric_key(token) for token in NUMBERS.findall(text))


def numeric_key(token):
    return token.replace("≤", "<=").replace("≥", ">=").replace("−", "-").replace(" ", "").lower()


def measurements(text):
    return Counter((numeric_key(value), unit.replace("µ", "μ")) for value, unit in MEASUREMENTS.findall(text))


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
    issues = []
    for passage_id, original, translated in zip(source_ids, source, target):
        text = normalized(original["source"])
        translation = normalized(translated["target"])
        source_numbers, target_numbers = numbers(text), numbers(translation)
        for token, difference in (source_numbers - target_numbers).items():
            issues.append({"id": passage_id, "kind": "missing_number", "text": token, "count": difference})
        for token, difference in (target_numbers - source_numbers).items():
            issues.append({"id": passage_id, "kind": "added_number", "text": token, "count": difference})
        if source_numbers == target_numbers:
            source_measures, target_measures = measurements(text), measurements(translation)
            for (value, unit), difference in (source_measures - target_measures).items():
                issues.append({"id": passage_id, "kind": "measurement_mismatch",
                               "text": f"{value} {unit}", "count": difference})
        for token in map(normalized, original.get("protected", [])):
            if not text.count(token) or text.count(token) != translation.count(token):
                issues.append({"id": passage_id, "kind": "protected_token", "text": token})
        for term_source, term_target in glossary:
            pattern = rf"(?<![A-Za-z0-9]){re.escape(term_source)}(?![A-Za-z0-9])"
            if len(re.findall(pattern, text, re.IGNORECASE)) > translation.count(term_target):
                issues.append({"id": passage_id, "kind": "glossary_drift", "text": term_source})
    return {"checked": len(source), "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--aligned-out", type=Path, help="write the editable bilingual passage pairs")
    args = parser.parse_args()
    try:
        if args.aligned_out and args.aligned_out.resolve() == args.ledger.resolve():
            raise ValueError("aligned output must differ from the input ledger")
        ledger = json.loads(args.ledger.read_text(encoding="utf-8-sig"))
        result = check(ledger)
        if args.aligned_out:
            issues_by_id = {}
            for issue in result["issues"]:
                if "id" in issue:
                    issues_by_id.setdefault(issue["id"], []).append(issue["kind"])
            targets = {normalized(row["id"]): row["target"] for row in ledger["translations"]}
            passages = []
            for row in ledger["segments"]:
                identifier = normalized(row["id"])
                target = targets.pop(identifier, None)
                reasons = issues_by_id.get(identifier, [])
                status = "missing" if target is None else "needs_review" if reasons or not result["checked"] else "checked"
                passages.append({"id": identifier, "source": row["source"], "target": target,
                                 "status": status, "issues": reasons})
            export = {"status": "partial" if result["issues"] else "checked", "passages": passages,
                      "unmatched_translations": targets, "issues": result["issues"]}
            args.aligned_out.parent.mkdir(parents=True, exist_ok=True)
            args.aligned_out.write_text(json.dumps(export, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return bool(result["issues"])


if __name__ == "__main__":
    raise SystemExit(main())
