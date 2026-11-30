"""Search the Open Library catalogue without storing local book records."""
import hashlib
import json
import os
import re
from datetime import date
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django import forms
from django.core.cache import cache

SEARCH_URL = "https://openlibrary.org/search.json"
PAGE_SIZE = 12
MAX_PAGE = 100
LANGUAGES = {
    "spa": "Español", "eng": "Inglés", "fre": "Francés", "por": "Portugués",
    "ger": "Alemán", "ita": "Italiano", "cat": "Catalán", "ara": "Árabe",
    "chi": "Chino", "jpn": "Japonés", "rus": "Ruso",
}


class BookSearchForm(forms.Form):
    title = forms.CharField(label="Título", max_length=150, required=False)
    author = forms.CharField(label="Autor", max_length=150, required=False)
    subject = forms.CharField(label="Temática", max_length=150, required=False)
    isbn = forms.CharField(label="ISBN", max_length=30, required=False)
    language = forms.ChoiceField(label="Idioma", choices=[("", "Cualquiera"), *LANGUAGES.items()], required=False)
    publish_year = forms.IntegerField(
        label="Año de publicación", min_value=1, max_value=date.today().year, required=False,
    )
    page = forms.IntegerField(min_value=1, max_value=MAX_PAGE, required=False)

    def clean_isbn(self):
        isbn = re.sub(r"[\s-]", "", self.cleaned_data["isbn"]).upper()
        if isbn and not re.fullmatch(r"(?:[0-9]{9}[0-9X]|[0-9]{13})", isbn):
            raise forms.ValidationError("Introduce un ISBN de 10 o 13 caracteres.")
        return isbn

    def clean(self):
        data = super().clean()
        if not self.errors and not any(value for key, value in data.items() if key != "page"):
            raise forms.ValidationError("Introduce al menos un criterio de búsqueda.")
        return data


class LibraryUnavailable(Exception):
    pass


def _strings(doc, key, limit):
    values = doc.get(key)
    return [value for value in values if isinstance(value, str) and value][:limit] if isinstance(values, list) else []


def _book(doc):
    key = doc.get("key")
    match = re.fullmatch(r"(?:/works/)?(OL[0-9]+W)", key) if isinstance(key, str) else None
    cover = doc.get("cover_i")
    year = doc.get("first_publish_year")
    title = doc.get("title")
    availability = doc.get("availability")
    access_url = access_label = ""
    if isinstance(availability, dict):
        item = availability.get("identifier")
        if item in _strings(doc, "ia", 1) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,149}", item):
            if availability.get("is_readable") is True:
                access_url, access_label = f"https://archive.org/details/{item}", "Leer"
            elif availability.get("is_lendable") is True and availability.get("available_to_borrow") is True:
                access_url, access_label = f"https://archive.org/details/{item}", "Solicitar préstamo"
            elif availability.get("is_previewable") is True and availability.get("available_to_browse") is True:
                access_url, access_label = f"https://archive.org/details/{item}", "Vista previa"
    languages = _strings(doc, "language", 8)
    return {
        "title": title if isinstance(title, str) else "",
        "authors": _strings(doc, "author_name", 12),
        "year": year if type(year) is int else None,
        "languages": [LANGUAGES[code] for code in languages if code in LANGUAGES],
        "other_languages": any(code not in LANGUAGES for code in languages),
        "subjects": _strings(doc, "subject", 4),
        "isbns": _strings(doc, "isbn", 4),
        "url": f"https://openlibrary.org/works/{match[1]}" if match else "",
        "cover": f"https://covers.openlibrary.org/b/id/{cover}-M.jpg" if type(cover) is int and cover > 0 else "",
        "access_url": access_url,
        "access_label": access_label,
    }


def search_books(filters):
    page = filters.get("page") or 1
    clauses = []
    for field, value in filters.items():
        if field != "page" and value:
            literal = str(value).replace("\\", "\\\\").replace('"', '\\"')
            clauses.append(f'{field}:"{literal}"')
    query = urlencode({
        "q": " AND ".join(clauses), "page": page, "limit": PAGE_SIZE,
        "fields": "key,title,author_name,first_publish_year,language,subject,isbn,cover_i,ia,availability",
    })
    key = "sidino:openlibrary:" + hashlib.sha256(query.encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    if cache.get("sidino:openlibrary:cooldown") or not cache.add("sidino:openlibrary:slot", True, 1):
        raise LibraryUnavailable("La biblioteca está recibiendo muchas consultas. Intenta de nuevo en unos segundos.")

    contact = os.environ.get("OPEN_LIBRARY_CONTACT_EMAIL", "").strip()
    agent = "SIDINO/1.0 (+https://github.com/nosvemos71-oss/SIDINO)"
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact):
        agent += f" ({contact})"
    request = Request(f"{SEARCH_URL}?{query}", headers={"User-Agent": agent, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=5) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError
        docs = payload.get("docs")
        total = payload.get("numFound", payload.get("num_found"))
        if not isinstance(docs, list) or type(total) is not int or total < 0:
            raise ValueError
    except HTTPError as error:
        if error.code == 429:
            retry = error.headers.get("Retry-After", "") if error.headers else ""
            cache.set("sidino:openlibrary:cooldown", True, min(3600, max(30, int(retry))) if retry.isascii() and retry.isdecimal() and len(retry) <= 6 else 60)
            raise LibraryUnavailable("Open Library limitó temporalmente las consultas. Intenta más tarde.") from error
        raise LibraryUnavailable("Open Library no está disponible en este momento. Intenta más tarde.") from error
    except (OSError, HTTPException, ValueError, RecursionError) as error:
        raise LibraryUnavailable("No fue posible consultar Open Library. Intenta más tarde.") from error

    result = {
        "books": [_book(doc) for doc in docs[:PAGE_SIZE] if isinstance(doc, dict)],
        "page": page,
        "previous": page - 1 if page > 1 else None,
        "next": page + 1 if page < MAX_PAGE and total > page * PAGE_SIZE else None,
    }
    cache.set(key, result, 300)
    return result
