"""Menyusun pesan (messages) untuk setiap strategi prompting."""
import json

# Nama jenis plot hole yang ditampilkan di prompt, sesuai label ph_category di claim_labels.csv.
CATEGORY_NAMES = {
    "continuity": "continuity error",
    "out_of_character": "out-of-character behavior",
}

# Strategi satu tahap: pasangan nama template system prompt dan template user prompt.
# Role-based memakai template user yang sama dengan zero-shot; yang berbeda hanya system prompt.
SINGLE_STEP = {
    "zero_shot": ("system", "zero_shot"),
    "role_based": ("system_role", "zero_shot"),
    "cot": ("system", "cot"),
}


def load_processed(cfg: dict, film_id: str) -> tuple[str, list[dict]]:
    """Membaca naskah bersih dan daftar unit satu film."""
    film_dir = cfg["paths"]["processed"] / film_id
    text = (film_dir / "screenplay_clean.txt").read_text(encoding="utf-8")
    units = json.loads((film_dir / "units.json").read_text(encoding="utf-8"))["units"]
    return text, units


def format_units(text: str, units: list[dict]) -> str:
    """Menyusun naskah dengan penanda [UNIT n] di awal setiap unit."""
    return "\n\n".join(
        f"[UNIT {u['unit_id']}]\n{text[u['start_char']:u['end_char']].strip()}" for u in units
    )


def fill(template: str, **values) -> str:
    """Mengganti setiap penanda {nama} di template dengan nilainya, sesuai urutan argumen."""
    for key, value in values.items():
        template = template.replace("{" + key + "}", str(value))
    return template


def load_template(cfg: dict, name: str) -> str:
    """Membaca template prompt dari folder prompts."""
    return (cfg["paths"]["prompts"] / f"{name}.txt").read_text(encoding="utf-8")


def screenplay_for(cfg: dict, film_id: str) -> str:
    """Menyusun naskah lengkap satu film dengan penanda unit."""
    text, units = load_processed(cfg, film_id)
    return format_units(text, units)


def build_criteria(cfg: dict, claim: dict) -> str:
    """Menyusun definisi, rubrik, dan klaim yang sama untuk semua strategi."""
    return fill(load_template(cfg, "criteria"),
                category=CATEGORY_NAMES[claim["ph_category"]],
                claim=claim["description"])


def build_messages(cfg: dict, strategy: str, claim: dict) -> list[dict]:
    """Menyusun pesan untuk strategi satu tahap: zero-shot, role-based, dan CoT."""
    if strategy not in SINGLE_STEP:
        raise ValueError(f"Strategi tidak dikenal: {strategy}")
    system_name, user_name = SINGLE_STEP[strategy]
    # Kriteria diisi lebih dulu agar teks naskah yang disisipkan sesudahnya tidak ikut diganti.
    user = fill(load_template(cfg, user_name),
                criteria=build_criteria(cfg, claim),
                screenplay=screenplay_for(cfg, claim["film_id"]))
    return [{"role": "system", "content": load_template(cfg, system_name)},
            {"role": "user", "content": user}]


def build_extract_messages(cfg: dict, claim: dict) -> list[dict]:
    """Menyusun pesan tahap 1 prompt chaining: mencari kutipan naskah yang relevan dengan klaim."""
    user = fill(load_template(cfg, "chaining_extract"),
                category=CATEGORY_NAMES[claim["ph_category"]],
                claim=claim["description"],
                screenplay=screenplay_for(cfg, claim["film_id"]))
    return [{"role": "system", "content": load_template(cfg, "system")},
            {"role": "user", "content": user}]


def build_judge_messages(cfg: dict, claim: dict, quotes: str) -> list[dict]:
    """Menyusun pesan tahap 2 prompt chaining: menilai klaim berdasarkan kutipan dari tahap 1."""
    user = fill(load_template(cfg, "chaining_judge"),
                criteria=build_criteria(cfg, claim),
                quotes=quotes)
    return [{"role": "system", "content": load_template(cfg, "system")},
            {"role": "user", "content": user}]