"""Tes untuk penyusunan prompt keempat strategi."""
import pytest

from plothole.config import load_config
from plothole.inference.prompts import (
    build_extract_messages, build_judge_messages, build_messages, load_processed,
)
from plothole.manifest import load_claims

CFG = load_config()
CLAIM = load_claims(CFG).set_index("id").loc["L01"].to_dict() | {"id": "L01"}
PLACEHOLDERS = ("{screenplay}", "{criteria}", "{claim}", "{category}", "{quotes}")

pytestmark = pytest.mark.skipif(
    not (CFG["paths"]["processed"] / CLAIM["film_id"] / "units.json").exists(),
    reason="data film belum ada (jalankan scrape dan preprocess terlebih dahulu)",
)


def tanpa_penanda(text: str) -> bool:
    """Memastikan tidak ada penanda template yang tertinggal di prompt."""
    return not any(p in text for p in PLACEHOLDERS)


def test_zero_shot_berisi_naskah_lengkap_dan_klaim():
    _, units = load_processed(CFG, CLAIM["film_id"])
    user = build_messages(CFG, "zero_shot", CLAIM)[1]["content"]
    assert "[UNIT 1]\n" in user and f"[UNIT {len(units)}]\n" in user
    assert CLAIM["description"] in user and 'type="out-of-character behavior"' in user
    assert tanpa_penanda(user)


def test_role_based_hanya_berbeda_di_system_prompt():
    zs = build_messages(CFG, "zero_shot", CLAIM)
    rb = build_messages(CFG, "role_based", CLAIM)
    assert zs[1] == rb[1]
    assert zs[0] != rb[0] and "screenplay analyst" in rb[0]["content"]


def test_cot_meminta_penalaran_bertahap():
    zs = build_messages(CFG, "zero_shot", CLAIM)
    cot = build_messages(CFG, "cot", CLAIM)
    assert "step by step" in cot[1]["content"] and '"reasoning"' in cot[1]["content"]
    assert "step by step" not in zs[1]["content"]
    assert zs[0] == cot[0]


def test_prompt_chaining_dua_tahap():
    extract = build_extract_messages(CFG, CLAIM)[1]["content"]
    judge = build_judge_messages(CFG, CLAIM, '<quote unit="45">contoh</quote>')[1]["content"]
    # Tahap 1 membaca naskah lengkap; tahap 2 hanya membaca kutipan, tanpa naskah.
    assert "[UNIT 1]\n" in extract and "<rubric>" not in extract
    assert "[UNIT" not in judge and '<quote unit="45">contoh</quote>' in judge and "<rubric>" in judge
    assert tanpa_penanda(extract) and tanpa_penanda(judge)


def test_strategi_tidak_dikenal_ditolak():
    with pytest.raises(ValueError):
        build_messages(CFG, "chunking", CLAIM)