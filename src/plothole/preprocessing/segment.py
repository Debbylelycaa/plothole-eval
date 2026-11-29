"""
Membagi naskah menjadi unit (adegan atau blok) dan memberi label posisi serta babak.

Naskah yang memiliki cukup banyak judul adegan dibagi per adegan.
Naskah tanpa judul adegan (transkrip atau format khusus) dibagi per blok berukuran sekitar N token
pada batas paragraf.
Setiap unit adalah potongan persis dari teks, sehingga gabungan semua unit sama dengan teks aslinya.
"""
import re

from plothole.preprocessing.tokens import count_tokens

# Judul adegan: nomor adegan opsional di depan ("12", "12A"), diikuti INT, EXT, atau variannya.
# Contoh yang dikenali: "INT. RUMAH", "EXT RUMAH", "12 INT. RUMAH", "INT./EXT. MOBIL", "I/E MOBIL".
HEADING = re.compile(
    r"^(?:\d+[A-Z]?\s+)?(?:INT\.?\s?/\s?EXT|EXT\.?\s?/\s?INT|I/E|INT|EXT)\b[.\s]",
    re.MULTILINE,
)


def split_by_headings(text: str) -> list[str]:
    """Membagi naskah tepat di setiap judul adegan."""
    starts = [m.start() for m in HEADING.finditer(text)]
    if not starts or starts[0] != 0:
        # Bagian sebelum adegan pertama (judul, FADE IN) dijadikan unit pertama.
        starts = [0] + starts
    bounds = starts + [len(text)]
    return [text[a:b] for a, b in zip(bounds, bounds[1:]) if text[a:b].strip()]


def split_into_blocks(text: str, target_tokens: int, encoding: str) -> list[str]:
    """Membagi naskah menjadi blok berukuran sekitar target_tokens pada batas paragraf."""
    # Pola (?<=\n\n) memotong tepat setelah baris kosong tanpa membuang karakter apa pun.
    paragraphs = re.split(r"(?<=\n\n)", text)
    blocks, current, current_tokens = [], "", 0
    for p in paragraphs:
        n = count_tokens(p, encoding)
        if current and current_tokens + n > target_tokens:
            blocks.append(current)
            current, current_tokens = "", 0
        current += p
        current_tokens += n
    if current:
        blocks.append(current)
    return blocks


def assign_act(rel_position: float, proportions: list[float]) -> int:
    """Menentukan babak sebuah unit berdasarkan posisi relatifnya di dalam naskah."""
    cumulative = 0.0
    for act, share in enumerate(proportions, start=1):
        cumulative += share
        if rel_position < cumulative:
            return act
    return len(proportions)


def build_units(text: str, pcfg: dict) -> tuple[str, list[dict]]:
    """Membagi naskah menjadi unit dan mencatat posisi karakter, posisi token, posisi relatif, serta babaknya."""
    enc = pcfg["tokenizer"]
    if len(HEADING.findall(text)) >= pcfg["min_scene_headings"]:
        method, pieces = "scene", split_by_headings(text)
    else:
        method, pieces = "block", split_into_blocks(text, pcfg["block_target_tokens"], enc)

    units, char_pos, tok_pos = [], 0, 0
    for i, piece in enumerate(pieces, start=1):
        n_tok = count_tokens(piece, enc)
        units.append({
            "unit_id": i,
            "heading": piece.strip().split("\n", 1)[0][:80],
            "start_char": char_pos,
            "end_char": char_pos + len(piece),
            "start_token": tok_pos,
            "token_count": n_tok,
        })
        char_pos += len(piece)
        tok_pos += n_tok

    # Posisi relatif diukur dari titik tengah unit, dengan nilai 0 sampai 1 terhadap seluruh naskah.
    for u in units:
        mid = (u["start_token"] + u["token_count"] / 2) / tok_pos
        u["rel_position"] = round(mid, 4)
        u["act"] = assign_act(mid, pcfg["acts"])
    return method, units