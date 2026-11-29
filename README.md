# plothole-eval

Kode penelitian tugas akhir *Deteksi Plot Hole pada Naskah Film Menggunakan Large Language Models Berbasis Long-Context Window*.

Penelitian ini menilai validitas klaim plot hole dari movieplotholes.com terhadap naskah film dari IMSDb. Tiga LLM (Gemini, GPT, dan DeepSeek) memberi skor 1–5 untuk setiap klaim dengan empat strategi prompting: zero-shot, role-based, chain-of-thought, dan prompt chaining. Skor LLM kemudian dibandingkan dengan skor dua anotator manusia.

## Persiapan

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy .env.example .env
python -m plothole info
```

Setelah menyalin `.env.example`, isi API key setiap model di `.env`.

## Alur kerja

| Langkah | Perintah | Hasil |
|---|---|---|
| 1. Mencari snapshot Wayback | `python -m plothole find-snapshots` | Kolom `wayback_timestamp` di `films.csv` |
| 2. Mengunduh naskah dan klaim | `python -m plothole scrape` | `data/processed/<film>/screenplay_raw.txt`, `gt_raw.json` |
| 3. Prapemrosesan | `python -m plothole preprocess` | `screenplay_clean.txt`, `units.json`, `results/dataset_stats.csv` |
| 4. Memperkirakan biaya | `python -m plothole run --dry-run` | Jumlah panggilan dan perkiraan biaya input |
| 5. Menjalankan model | `python -m plothole run` | `data/outputs/<eksperimen>/`, `results/runs_log.csv` |
| 6. Membaca hasil | `python -m plothole parse` | `results/llm_scores.csv`, `results/parse_stats.csv` |

Perintah `run` dan `parse` dapat dibatasi dengan `--models`, `--strategies`, dan `--items`, misalnya `--items L01 L02`.

## Struktur data

- `configs/experiment.yaml`: seluruh parameter eksperimen.
- `prompts/`: template prompt setiap strategi.
- `data/manifest/films.csv`: daftar film beserta URL sumbernya.
- `data/manifest/claim_labels.csv`: jenis plot hole setiap klaim hasil pelabelan peneliti.
- `data/manifest/items.csv`: daftar item penilaian (P01–P29) dan item latihan (L01–L02).
- `results/`: hasil berupa angka yang aman dibagikan.

## Data dan hak cipta

Naskah dan teks klaim tidak disimpan di repositori. Repositori hanya menyimpan URL sumber, timestamp snapshot Wayback, dan hash SHA-256 (`data/manifest/checksums.csv`), sehingga data dapat dibuat ulang dengan scraper dan diverifikasi kesamaannya.