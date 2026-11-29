"""Mengubah respons mentah model menjadi data terstruktur: skor penilaian dan kutipan naskah."""
import json
import re

FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)
# Kutipan tahap 1 prompt chaining berbentuk <quote unit="n">teks</quote>; atribut unit boleh tidak ada.
QUOTE = re.compile(r'<quote(?:\s+unit\s*=\s*"?(\d+)"?)?\s*>(.*?)</quote>', re.S | re.I)


def extract_json(content: str | None) -> tuple[dict | None, str]:
    """
    Mengambil objek JSON dari jawaban model beserta status formatnya.

    Status 'clean' berarti jawaban berupa JSON murni.
    Status 'extracted' berarti JSON terbungkus teks lain (misalnya blok ```json) dan berhasil diambil.
    Status 'broken' berarti tidak ada JSON yang dapat dibaca.
    """
    if not content:
        return None, "broken"
    try:
        return json.loads(content), "clean"
    except json.JSONDecodeError:
        pass

    candidates = FENCE.findall(content)
    start, end = content.find("{"), content.rfind("}")
    if start != -1 and end > start:
        candidates.append(content[start:end + 1])
    for candidate in candidates:
        try:
            return json.loads(candidate), "extracted"
        except json.JSONDecodeError:
            continue
    return None, "broken"


def to_unit(value, n_units: int) -> int | None:
    """Mengembalikan nomor unit jika berada di rentang 1 sampai n_units; selain itu None."""
    try:
        unit = int(value)
    except (TypeError, ValueError):
        return None
    return unit if 1 <= unit <= n_units else None


def parse_score(obj) -> int | None:
    """Mengambil skor bilangan bulat 1-5 dari objek JSON; mengembalikan None jika skor tidak valid."""
    if not isinstance(obj, dict):
        return None
    value = obj.get("score")
    # Nilai boolean dan pecahan (misalnya 2.5) tidak diterima sebagai skor.
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not number.is_integer() or not 1 <= number <= 5:
        return None
    return int(number)


def parse_quotes(content: str | None, n_units: int) -> list[dict]:
    """Mengambil semua kutipan beserta nomor unitnya dari jawaban tahap 1 prompt chaining."""
    if not content:
        return []
    return [{"unit": to_unit(unit, n_units), "quote": text.strip()}
            for unit, text in QUOTE.findall(content) if text.strip()]