"""Membaca semua output model, mengambil skor dan kutipan, lalu memverifikasi kutipan terhadap naskah."""
import json

import pandas as pd

from rapidfuzz import fuzz
from plothole.evaluation.evidence import normalize, verify_quote
from plothole.evaluation.parse import extract_json, parse_quotes, parse_score
from plothole.inference.prompts import load_processed

KEY = ("model", "strategy", "item_id", "gt_id", "film_id", "run")


def screenplay_info(cfg: dict, film_id: str, cache: dict) -> tuple[str, list[dict], list[str]]:
    """Mengembalikan naskah ternormalisasi, daftar unit, dan teks ternormalisasi setiap unit; setiap film cukup dibaca sekali."""
    if film_id not in cache:
        text, units = load_processed(cfg, film_id)
        unit_texts = [normalize(text[u["start_char"]:u["end_char"]]) for u in units]
        cache[film_id] = (normalize(text), units, unit_texts)
    return cache[film_id]

def locate_unit(quote: str, unit_texts: list[str], fuzzy_threshold: int) -> int | None:
    """Mencari nomor unit tempat kutipan benar-benar berada, tanpa bergantung pada nomor unit dari model."""
    # Potongan awal kutipan dipakai agar kutipan yang memotong batas unit tetap ditemukan.
    probe = normalize(quote)[:60]
    if not probe:
        return None
    for i, text in enumerate(unit_texts, start=1):
        if probe in text:
            return i
    # Kutipan yang tidak persis sama dicari dengan pencocokan mirip; dipilih unit dengan kemiripan tertinggi.
    similarity = [fuzz.partial_ratio(probe, text) for text in unit_texts]
    best = max(range(len(similarity)), key=similarity.__getitem__)
    return best + 1 if similarity[best] >= fuzzy_threshold else None

def collect_outputs(cfg: dict, items=None) -> tuple[list[dict], list[dict]]:
    """Mengembalikan daftar skor (satu baris per penilaian) dan daftar kutipan tahap 1 prompt chaining."""
    root = cfg["paths"]["outputs"] / cfg["experiment"]["name"]
    threshold = cfg["evaluation"]["quote_fuzzy_threshold"]
    scores, quotes, cache = [], [], {}

    for path in sorted(root.glob("*/*/*_run*_*.json")):
        rec = json.loads(path.read_text(encoding="utf-8"))
        if rec["status"] != "ok" or (items and rec["item_id"] not in items):
            continue
        key = {k: rec[k] for k in KEY}

        if rec["part"] == "extract":
            norm_text, units, unit_texts = screenplay_info(cfg, rec["film_id"], cache)
            found = parse_quotes(rec["content"], len(units))
            if not found:
                # Jawaban tanpa kutipan tetap dicatat agar terhitung dalam statistik.
                quotes.append({**key, "quote_no": 0, "unit_claimed": None, "unit_found": None, "rel_position": None, "quote": "", "evidence": "none"})
            for i, q in enumerate(found, start=1):
                unit_found = locate_unit(q["quote"], unit_texts, threshold)
                quotes.append({
                    **key, "quote_no": i,
                    # Nomor unit menurut model, dan nomor unit tempat kutipan benar-benar ditemukan.
                    "unit_claimed": q["unit"],
                    "unit_found": unit_found,
                    "rel_position": units[unit_found - 1]["rel_position"] if unit_found else None,
                    "quote": q["quote"],
                    "evidence": verify_quote(q["quote"], norm_text, threshold),
                })
            continue

        obj, fmt = extract_json(rec["content"])
        scores.append({
            **key,
            "score": parse_score(obj),
            "format": fmt,
            "finish_reason": rec["finish_reason"],
            "has_reasoning": isinstance(obj, dict) and bool(str(obj.get("reasoning", "")).strip()),
            "reason": str(obj.get("reason", "")) if isinstance(obj, dict) else "",
        })
    return scores, quotes


def summarize(scores: list[dict], quotes: list[dict]) -> pd.DataFrame:
    """Menyusun statistik per model dan strategi: kepatuhan format, skor tidak valid, penalaran tertulis, dan status kutipan."""
    s = pd.DataFrame(scores)
    g = s.groupby(["model", "strategy"])
    summary = pd.DataFrame({
        "calls": g.size(),
        "format_clean": g["format"].apply(lambda x: (x == "clean").mean()),
        "format_extracted": g["format"].apply(lambda x: (x == "extracted").mean()),
        "format_broken": g["format"].apply(lambda x: (x == "broken").mean()),
        "truncated": g["finish_reason"].apply(lambda x: (x == "length").mean()),
        "invalid_score": g["score"].apply(lambda x: x.isna().mean()),
        "reasoning_rate": g["has_reasoning"].mean(),
        "mean_score": g["score"].mean(),
    })
    if quotes:
        q = pd.DataFrame(quotes)
        status = (q.groupby(["model", "strategy"])["evidence"]
                  .value_counts(normalize=True).unstack(fill_value=0))
        summary = summary.join(status.add_prefix("quote_"))
    # Kolom quote_* kosong untuk strategi tanpa tahap kutipan, karena tidak ada kutipan yang dinilai.
    return summary.round(3).reset_index()