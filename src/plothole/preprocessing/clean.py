"""Membersihkan naskah. Hanya spasi dan baris yang diubah; kata-kata tidak pernah diubah."""
import re


def restore_line_breaks(text: str, min_avg_line: int, gap: int) -> str:
    """
    Mengembalikan baris baru pada naskah yang seluruh isinya tergabung menjadi satu baris.

    Beberapa halaman IMSDb (contohnya Training Day) tidak memiliki baris baru sama sekali,
    dan batas baris aslinya hanya tersisa sebagai deretan spasi panjang.
    Deretan spasi itu diubah kembali menjadi baris baru. Naskah dengan panjang baris normal tidak diubah.
    """
    avg_line = len(text) / (text.count("\n") + 1)
    if avg_line < min_avg_line:
        return text
    return re.sub(rf" {{{gap},}}", "\n", text)


def clean_screenplay(text: str, pcfg: dict) -> str:
    """Merapikan spasi dan baris kosong pada naskah tanpa mengubah kata-katanya."""
    text = restore_line_breaks(
        text, pcfg["restore_lines_if_avg_line_over"], pcfg["restore_lines_space_gap"]
    )
    # Mengganti tab dan spasi tak-putus (non-breaking space) dengan spasi biasa.
    text = text.replace("\t", " ").replace("\xa0", " ")
    lines = [re.sub(r" {2,}", " ", line.strip()) for line in text.split("\n")]
    text = "\n".join(lines)
    # Baris kosong berturut-turut diringkas menjadi satu baris kosong.
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def word_count(text: str) -> int:
    """Menghitung jumlah kata untuk memastikan pembersihan tidak mengubah isi naskah."""
    return len(text.split())