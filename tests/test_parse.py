"""Tes untuk pembacaan jawaban model dan verifikasi kutipan."""
from plothole.evaluation.evidence import normalize, verify_quote
from plothole.evaluation.parse import extract_json, parse_quotes, parse_score, to_unit

NASKAH = normalize("ALICE\nHe was found in the river\ntwo days after he left.\n\nLUCIUS\nI understand.")


def test_json_bersih():
    obj, fmt = extract_json('{"score": 2, "reason": "x"}')
    assert fmt == "clean" and obj["score"] == 2


def test_json_dalam_markdown():
    obj, fmt = extract_json('Berikut hasilnya:\n```json\n{"score": 4, "reason": "x"}\n```')
    assert fmt == "extracted" and obj["score"] == 4


def test_json_rusak():
    assert extract_json('{"score": 3, "reason": "terpotong...')[1] == "broken"
    assert extract_json(None)[1] == "broken"


def test_skor_valid():
    assert parse_score({"score": 1}) == 1
    assert parse_score({"score": "5"}) == 5
    assert parse_score({"score": 3.0}) == 3


def test_skor_tidak_valid_menjadi_none():
    assert parse_score({"score": 0}) is None
    assert parse_score({"score": 6}) is None
    assert parse_score({"score": 2.5}) is None
    assert parse_score({"score": True}) is None
    assert parse_score({"reason": "tanpa skor"}) is None
    assert parse_score(None) is None


def test_unit_tidak_valid_menjadi_none():
    assert to_unit("12", 30) == 12
    assert to_unit(None, 30) is None
    assert to_unit(99, 30) is None
    assert to_unit("unit 5", 30) is None


def test_kutipan_dengan_dan_tanpa_unit():
    content = '<quote unit="45">If you will not bow</quote>\n<quote>tanpa nomor unit</quote>'
    quotes = parse_quotes(content, n_units=53)
    assert quotes == [{"unit": 45, "quote": "If you will not bow"},
                      {"unit": None, "quote": "tanpa nomor unit"}]


def test_tidak_ada_kutipan():
    assert parse_quotes("No relevant quotes found.", n_units=53) == []


def test_kutipan_lintas_baris_tetap_exact():
    assert verify_quote("found in the river two days", NASKAH, 90) == "exact"


def test_kutipan_typo_kecil_fuzzy():
    assert verify_quote("He was found in the rivr two days after he left", NASKAH, 90) == "fuzzy"


def test_kutipan_karangan_not_found():
    assert verify_quote("The spaceship landed on the roof at midnight", NASKAH, 90) == "not_found"
    assert verify_quote("", NASKAH, 90) == "empty"