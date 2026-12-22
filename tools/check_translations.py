#!/usr/bin/env python3
"""Check every translation of the integration and of its panel against English."""

from __future__ import annotations

import json
from pathlib import Path
import re
import string
import sys

ROOT = Path(__file__).resolve().parent.parent
INTEGRATION = ROOT / "custom_components" / "espsomfy_rts_enhanced"
LANGUAGES = ("en", "fr", "de", "es", "it", "nl", "pl", "pt", "cs", "da", "hu", "sv", "tr", "uk")
COPIES = {"pt-BR": "pt", "es-419": "es"}

RE_KEY = re.compile(r"^(?!.+[_-]{2})(?![_-])[a-z0-9-_]+(?<![_-])$")
RE_COMBINED_REFERENCE = re.compile(r"(.+\[%)|(%\].+)")
RE_PLACEHOLDER_IN_SINGLE_QUOTES = re.compile(r"'{\w+}'")
RE_URL = re.compile(
    r"(((ftp|ftps|scp|http|https|mqtt|mqtts|socket|socks5):\/\/|www\.)"
    r"[a-z0-9]+([\-\.]{1}[a-z0-9]+)*\.[a-z]{2,5}(:[0-9]{1,5})?(\/.*)?)",
    re.IGNORECASE,
)
RE_HTML = re.compile(r"<[a-z].*?>", re.IGNORECASE)
RE_PANEL_VAR = re.compile(r"{(\w+)}")


def flatten(data: dict, prefix: str = "") -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            out.update(flatten(value, path))
        else:
            out[path] = value
    return out


def placeholders(value: str) -> set[str]:
    return {field for _, field, _, _ in string.Formatter().parse(value) if field is not None}


def load(path: Path, errors: list[str]) -> dict | None:
    if not path.is_file():
        errors.append(f"{path.relative_to(ROOT)}: missing")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as err:
        errors.append(f"{path.relative_to(ROOT)}: invalid JSON: {err}")
        return None


def check_ha_value(name: str, key: str, value: object, errors: list[str]) -> None:
    if not isinstance(value, str):
        errors.append(f"{name}: {key}: not a string")
        return
    if RE_HTML.search(value):
        errors.append(f"{name}: {key}: contains HTML")
    if RE_PLACEHOLDER_IN_SINGLE_QUOTES.search(value):
        errors.append(f"{name}: {key}: placeholder inside single quotes")
    if RE_COMBINED_REFERENCE.search(value):
        errors.append(f"{name}: {key}: combined translations")
    if value != value.strip():
        errors.append(f"{name}: {key}: leading or trailing spaces")
    if RE_URL.search(value):
        errors.append(f"{name}: {key}: contains a URL")
    try:
        fields = placeholders(value)
    except ValueError as err:
        errors.append(f"{name}: {key}: unbalanced braces ({err})")
        return
    if any(field and not field.isidentifier() for field in fields):
        errors.append(f"{name}: {key}: placeholder is not an identifier {sorted(fields)}")
    for part in key.split("."):
        if not RE_KEY.match(part):
            errors.append(f"{name}: {key}: invalid key '{part}'")
            break


def compare(name: str, data: dict[str, object], ref: dict[str, object], vars_of, errors: list[str]) -> None:
    for key in sorted(set(ref) - set(data)):
        errors.append(f"{name}: missing key {key}")
    for key in sorted(set(data) - set(ref)):
        errors.append(f"{name}: key not in English {key}")
    for key in sorted(set(data) & set(ref)):
        value, base = data[key], ref[key]
        if not isinstance(value, str) or not isinstance(base, str):
            continue
        try:
            mine, theirs = vars_of(value), vars_of(base)
        except ValueError:
            continue
        if mine != theirs:
            errors.append(f"{name}: {key}: placeholders {sorted(mine)} != English {sorted(theirs)}")


def check_ha(errors: list[str]) -> None:
    folder = INTEGRATION / "translations"
    english = load(folder / "en.json", errors)
    strings = load(INTEGRATION / "strings.json", errors)
    if english is None:
        return
    if strings is not None and strings != english:
        errors.append("strings.json: differs from translations/en.json")
    ref = flatten(english)
    for lang in LANGUAGES:
        name = f"translations/{lang}.json"
        data = load(folder / f"{lang}.json", errors)
        if data is None:
            continue
        flat = flatten(data)
        for key, value in flat.items():
            check_ha_value(name, key, value, errors)
        if lang != "en":
            compare(name, flat, ref, placeholders, errors)
    for copy, source in COPIES.items():
        copied, original = folder / f"{copy}.json", folder / f"{source}.json"
        if not copied.is_file() or not original.is_file():
            errors.append(f"translations/{copy}.json: missing, or {source}.json missing")
        elif copied.read_bytes() != original.read_bytes():
            errors.append(f"translations/{copy}.json: differs from {source}.json")
    known = {path.stem for path in folder.glob("*.json")}
    for extra in sorted(known - set(LANGUAGES) - set(COPIES)):
        errors.append(f"translations/{extra}.json: language not in the list")


def check_panel(errors: list[str]) -> None:
    folder = INTEGRATION / "frontend" / "i18n"
    english = load(folder / "en.json", errors)
    if english is None:
        return
    for lang in LANGUAGES:
        name = f"frontend/i18n/{lang}.json"
        data = load(folder / f"{lang}.json", errors)
        if data is None:
            continue
        for key, value in data.items():
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{name}: {key}: empty or not a string")
        if lang != "en":
            compare(name, data, english, lambda v: set(RE_PANEL_VAR.findall(v)), errors)
    known = {path.stem for path in folder.glob("*.json")}
    for extra in sorted(known - set(LANGUAGES)):
        errors.append(f"frontend/i18n/{extra}.json: language not in the list")


def main() -> int:
    errors: list[str] = []
    check_ha(errors)
    check_panel(errors)
    for error in errors:
        print(error)
    print(f"{len(errors)} problem(s), {len(LANGUAGES)} languages checked")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
