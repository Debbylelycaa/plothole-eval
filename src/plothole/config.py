"""Memuat konfigurasi eksperimen. Semua path dihitung dari akar repositori."""
from pathlib import Path

import yaml

# File ini berada di src/plothole/, sehingga akar repositori berada dua folder di atasnya.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "experiment.yaml"


def load_config(path: Path = DEFAULT_CONFIG) -> dict:
    """Membaca file konfigurasi YAML dan mengubah setiap path relatif menjadi path absolut."""
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["paths"] = {name: PROJECT_ROOT / rel for name, rel in cfg["paths"].items()}
    return cfg