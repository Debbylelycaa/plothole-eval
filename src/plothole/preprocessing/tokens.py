"""Memperkirakan jumlah token. Jumlah token sebenarnya untuk setiap model dicatat dari respons API."""
from functools import lru_cache

import tiktoken


@lru_cache(maxsize=None)
def _encoder(name: str):
    """Memuat tokenizer satu kali, lalu memakainya ulang pada pemanggilan berikutnya."""
    return tiktoken.get_encoding(name)


def count_tokens(text: str, encoding: str) -> int:
    """Menghitung jumlah token sebuah teks dengan tokenizer acuan."""
    return len(_encoder(encoding).encode(text))