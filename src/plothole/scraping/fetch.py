"""Mengunduh halaman web dengan cache sehingga halaman yang sudah tersimpan tidak diunduh ulang."""
import time
from pathlib import Path

import requests


def _download(url: str, scfg: dict) -> bytes:
    """Mengunduh sebuah URL dan mencoba ulang beberapa kali jika gagal."""
    headers = {"User-Agent": scfg["user_agent"]}
    last_error = None
    for attempt in range(1, scfg["max_retries"] + 1):
        try:
            resp = requests.get(url, headers=headers, timeout=scfg["timeout_seconds"])
            resp.raise_for_status()
            return resp.content
        except requests.RequestException as e:
            last_error = e
            # Jeda diperpanjang setiap kali percobaan gagal.
            time.sleep(scfg["delay_seconds"] * attempt)
    raise RuntimeError(f"Gagal mengunduh {url}: {last_error}")


def _decode(data: bytes) -> str:
    """
    Mengubah data biner menjadi teks dengan aturan yang sama di semua sistem operasi.

    Data dibaca sebagai UTF-8; jika gagal, dibaca sebagai cp1252 yang umum dipakai halaman lama.
    Semua akhir baris (\\r\\n atau \\r) diseragamkan menjadi \\n.
    """
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def fetch_cached(url: str, cache_file: Path, scfg: dict) -> str:
    """Mengambil isi halaman dari cache, dan mengunduhnya terlebih dahulu jika belum tersimpan."""
    if not cache_file.exists():
        data = _download(url, scfg)
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        # Data disimpan apa adanya tanpa konversi.
        cache_file.write_bytes(data)
        time.sleep(scfg["delay_seconds"])
    # Halaman selalu dibaca dari cache agar unduhan pertama dan berikutnya melewati jalur yang sama.
    return _decode(cache_file.read_bytes())