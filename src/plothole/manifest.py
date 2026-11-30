"""Membaca data manifest: daftar film dan daftar klaim plot hole."""
from pathlib import Path

import pandas as pd
import json


def films_csv_path(cfg: dict) -> Path:
    """Mengembalikan lokasi file daftar film."""
    return cfg["paths"]["manifest"] / cfg["dataset"]["films_csv"]


def load_films(cfg: dict, include_excluded: bool = False) -> pd.DataFrame:
    """Membaca daftar film. Film berstatus excluded tidak diikutkan kecuali diminta."""
    # Semua kolom dibaca sebagai teks agar timestamp tidak berubah menjadi angka,
    # dan sel kosong dibaca sebagai string kosong, bukan NaN.
    df = pd.read_csv(films_csv_path(cfg), dtype=str, keep_default_na=False)
    if not include_excluded:
        df = df[df["status"] != "excluded"]
    return df

def claim_text(cfg: dict, film_id: str, gt_id: str) -> str:
    """Membaca teks satu klaim dari gt_raw.json hasil scraping."""
    path = cfg["paths"]["processed"] / film_id / "gt_raw.json"
    for entry in json.loads(path.read_text(encoding="utf-8")):
        if entry["gt_id"] == gt_id:
            return entry["description"]
    raise ValueError(f"{gt_id} tidak ditemukan di {path}")


def load_claims(cfg: dict, tipe: tuple[str, ...] = ("item", "latihan")) -> pd.DataFrame:
    """Membaca item penilaian dan item latihan beserta jenis dan teks klaimnya."""
    manifest = cfg["paths"]["manifest"]
    items = pd.read_csv(manifest / cfg["dataset"]["items_csv"], dtype=str, keep_default_na=False)
    labels = pd.read_csv(manifest / cfg["dataset"]["claims_csv"], dtype=str,
                         keep_default_na=False, encoding="utf-8-sig")
    merged = items[items["tipe"].isin(tipe)].merge(
        labels[["gt_id", "film_id", "ph_category"]], on="gt_id", how="left")
    # Setiap item harus memiliki pasangan di daftar label; jika tidak, ada gt_id yang salah ketik.
    missing = merged[merged["film_id"].isna()]["gt_id"].tolist()
    if missing:
        raise ValueError(f"gt_id berikut tidak ditemukan di {cfg['dataset']['claims_csv']}: {missing}")
    # Teks klaim berhak cipta sehingga tidak disimpan di repositori; teks dibaca dari hasil scraping lokal.
    merged["description"] = [claim_text(cfg, f, g) for f, g in zip(merged["film_id"], merged["gt_id"])]
    return merged