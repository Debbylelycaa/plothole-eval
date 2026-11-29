"""Mengambil teks naskah dari halaman IMSDb."""
from bs4 import BeautifulSoup

# Naskah film utuh umumnya berisi 100-300 ribu karakter.
# Hasil yang lebih pendek dari batas ini hampir pasti berasal dari halaman kosong atau halaman yang salah.
MIN_CHARS = 10_000


def extract_screenplay(html: str) -> str:
    """
    Mengambil teks naskah dari halaman IMSDb.

    Format halaman IMSDb tidak seragam:
    1. Sebagian besar naskah berada di dalam tag <pre>; yang diambil adalah tag terpanjang.
    2. Sebagian lainnya berada langsung di <td class="scrtext"> tanpa tag <pre>.
    """
    soup = BeautifulSoup(html, "lxml")

    # Pertama, cari tag <pre> yang paling panjang.
    pre_tags = soup.find_all("pre")
    if pre_tags:
        text = max(pre_tags, key=lambda tag: len(tag.get_text())).get_text()
        if len(text.strip()) >= MIN_CHARS:
            return text

    # Jika tidak ada, ambil isi <td class="scrtext"> tanpa tabel informasi (penulis, genre) di bagian bawah.
    td = soup.find("td", class_="scrtext")
    if td is not None:
        for table in td.find_all("table"):
            table.decompose()
        text = td.get_text()
        if len(text.strip()) >= MIN_CHARS:
            return text

    raise ValueError(f"Naskah tidak ditemukan atau lebih pendek dari {MIN_CHARS:,} karakter.")