"""Tes untuk konfigurasi eksperimen."""
from plothole.config import PROJECT_ROOT, load_config


def test_config_valid():
    cfg = load_config()
    assert set(cfg["experiment"]["strategies"]) == {"zero_shot", "role_based", "cot", "prompt_chaining"}
    assert cfg["experiment"]["repeats"] == 1
    for key in ("films_csv", "claims_csv", "items_csv"):
        assert (cfg["paths"]["manifest"] / cfg["dataset"][key]).exists()


def test_semua_path_di_dalam_project():
    cfg = load_config()
    for path in cfg["paths"].values():
        assert PROJECT_ROOT in path.parents