"""Checks String Catalogs, so no reviewer has to read them.

Usage: python3 -I check-catalogs.py [--languages en,uk] <file.xcstrings>...

For every key: a comment for the translator, a translated value in every language, and every plural form the
language needs. Without `--languages` they are all the languages found in the given catalogs. Keys marked
"don't translate" are skipped. Exits non-zero when something is missing.

It can't tell whether a translation is good, only whether it is there.
"""
import argparse
import json
import pathlib
import sys

# What CLDR asks for. A language that isn't here is only checked for `other`.
PLURALS = {
    "en": {"one", "other"},
    "de": {"one", "other"},
    "uk": {"one", "few", "many", "other"},
    "pl": {"one", "few", "many", "other"},
}


def plural_forms(value: object) -> list[set[str]]:
    """The categories of every plural variation inside a localization, however deep it is."""
    if not isinstance(value, dict):
        return []
    found = [set(value["plural"])] if isinstance(value.get("plural"), dict) else []
    return found + [forms for child in value.values() for forms in plural_forms(child)]


def units(value: object) -> list[dict]:
    if not isinstance(value, dict):
        return []
    found = [value["stringUnit"]] if isinstance(value.get("stringUnit"), dict) else []
    return found + [unit for child in value.values() for unit in units(child)]


def problems(entry: dict, languages: list[str]) -> list[str]:
    if entry.get("shouldTranslate") is False:
        return []
    found = [] if entry.get("comment", "").strip() else ["no comment for the translator"]
    localizations = entry.get("localizations", {})
    has_plural = any(plural_forms(localization) for localization in localizations.values())
    for language in languages:
        texts = units(localizations.get(language))
        if not texts:
            found.append(f"no {language} translation")
            continue
        if any(text.get("state") != "translated" or not text.get("value", "").strip() for text in texts):
            found.append(f"{language} isn't finished")
        forms = plural_forms(localizations[language])
        if has_plural and not forms:
            found.append(f"{language} has no plural forms")
        for categories in forms:
            missing = PLURALS.get(language.split("-")[0], {"other"}) - categories
            if missing:
                found.append(f"{language} lacks the plural form {', '.join(sorted(missing))}")
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--languages", default="")
    parser.add_argument("catalogs", type=pathlib.Path, nargs="*")
    options = parser.parse_args()

    catalogs = {path: json.loads(path.read_text()) for path in options.catalogs}
    languages = [language for language in options.languages.split(",") if language] or sorted(
        {catalog["sourceLanguage"] for catalog in catalogs.values()}
        | {
            language
            for catalog in catalogs.values()
            for entry in catalog["strings"].values()
            for language in entry.get("localizations", {})
        }
    )
    count = 0
    for path, catalog in catalogs.items():
        for key, entry in catalog["strings"].items():
            for problem in problems(entry, languages):
                count += 1
                print(f"{path}: `{key}`: {problem}")
    print(f"{len(catalogs)} catalogs, languages {', '.join(languages) or 'none'}: {count} problems")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
