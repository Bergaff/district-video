"""Нормализация русских названий, ключи дедупликации, slug и транслит.

Правила из ТЗ (задача 1): убираем «район», «посёлок», кавычки,
приводим регистр, схлопываем пробелы. Для slug — ГОСТ-подобный транслит
без внешних зависимостей (скрипты должны работать в Colab).
"""

from __future__ import annotations

import re

_QUOTES = "«»\"'„“”‚‘’`"
_DASHES = "‐‑‒–—―−"

# Служебные слова, которые убираем из имени (уже после выделения kind)
_STRIP_PREFIX_WORDS = ["район", "р-н", "посёлок", "поселок", "п.", "мкр", "мкр.", "микрорайон"]

# Транслитерация ГОСТ 7.79-2000 (упрощённая, достаточная для slug)
_TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def clean_spaces(value: str) -> str:
    value = value.replace("\u00a0", " ").replace("\u2009", " ")
    return re.sub(r"\s+", " ", value).strip()


def strip_quotes(value: str) -> str:
    return "".join(ch for ch in value if ch not in _QUOTES)


def unify_dashes(value: str) -> str:
    for dash in _DASHES:
        value = value.replace(dash, "-")
    return value


def name_key(value: str) -> str:
    """Ключ для дедупликации: регистр, ё→е, кавычки, дефисы, пробелы."""
    value = strip_quotes(value).lower().replace("ё", "е")
    value = unify_dashes(value)
    value = re.sub(r"[^\w\s-]", " ", value, flags=re.UNICODE)
    value = re.sub(r"\s*-\s*", "-", value)
    return clean_spaces(value)


def _strip_service_words(value: str) -> str:
    words = value.split(" ")
    while words and words[0].lower().strip(",") in _STRIP_PREFIX_WORDS:
        words.pop(0)
    while words and words[-1].lower().strip(",") in _STRIP_PREFIX_WORDS:
        words.pop()
    return " ".join(words).strip(" ,")


def normalize_name(raw: str, kind: str = "auto") -> tuple[str, str]:
    """Возвращает (kind, name).

    kind: "district" | "micro" | "residential_complex" | "excluded" | "point".
    Для района «Тверской район» → «Тверской»; для микрорайона «СНТ «Речник»»
    имя сохраняется, а kind определяет классификация (см. classify_micro).
    """
    text = clean_spaces(unify_dashes(strip_quotes(raw)))
    lowered = text.lower()

    detected = kind
    if kind in ("auto", "district"):
        if re.match(r"^(район|р-н)\b", lowered) or re.search(r"\bрайон$", lowered):
            text = re.sub(r"^(район|р-н)\s+", "", text, flags=re.IGNORECASE)
            text = re.sub(r"\s+район$", "", text, flags=re.IGNORECASE)
            detected = "district"
        elif kind == "auto":
            detected = "micro"

    text = _strip_service_words(text)
    # «посёлок Внуково» / «п. Внуково» — служебное слово убираем только в начале
    text = re.sub(r"^(посёлок|поселок|п\.)\s+", "", text, flags=re.IGNORECASE)
    text = clean_spaces(text)
    return detected, text


def slugify(value: str) -> str:
    """Транслит в ascii-слаг: «Тверской» → «tverskoy»."""
    text = strip_quotes(value).lower().replace("ё", "е")
    out = []
    for ch in text:
        if ch in _TRANSLIT:
            out.append(_TRANSLIT[ch])
        elif ch.isalnum() and ch.isascii():
            out.append(ch)
        elif ch.isdigit():
            out.append(ch)
        else:
            out.append("-")
    slug = "".join(out)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug or "object"


def title_preserve(name: str) -> str:
    """Оставляем исходный регистр, только чистим пробелы."""
    return clean_spaces(name)
