"""Antarmuka baris perintah. Cara pakai: python -m plothole <perintah>."""
import argparse
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from plothole.config import DEFAULT_CONFIG, PROJECT_ROOT, load_config
from plothole.evaluation.collect import collect_outputs, summarize
from plothole.inference.runner import run_grid
from plothole.manifest import films_csv_path, load_films
from plothole.preprocessing.pipeline import preprocess_film
from plothole.scraping.checksums import update_checksums
from plothole.scraping.pipeline import scrape_film
from plothole.scraping.wayback import find_snapshot, raw_snapshot_url


def cmd_info(cfg: dict) -> None:
    """Menampilkan konfigurasi eksperimen, status folder, dan ketersediaan API key."""
    exp = cfg["experiment"]
    print(f"Eksperimen : {exp['name']}")
    print(f"Strategi   : {', '.join(exp['strategies'])}")
    print(f"Repeats    : {exp['repeats']}")
    print(f"Model      : {', '.join(m['name'] + ' (' + m['model_id'] + ')' for m in cfg['models'])}")

    print("\nFolder:")
    for name, path in cfg["paths"].items():
        status = "ok" if path.exists() else "TIDAK ADA"
        print(f"  [{status:^9}] {name:<10} {path}")

    load_dotenv(PROJECT_ROOT / ".env")
    print("\nAPI key (.env):")
    for key in [m["api_key_env"] for m in cfg["models"]]:
        print(f"  [{'ada' if os.getenv(key) else 'kosong':^6}] {key}")


def cmd_find_snapshots(cfg: dict) -> None:
    """Mencari snapshot Wayback untuk film yang kolom wayback_timestamp-nya masih kosong."""
    films = load_films(cfg, include_excluded=True)
    for i, row in films.iterrows():
        if row["status"] == "excluded" or row["wayback_timestamp"] or not row["mph_url"]:
            continue
        ts = find_snapshot(row["mph_url"], cfg["scraping"])
        if ts:
            films.at[i, "wayback_timestamp"] = ts
            print(f"[ketemu]    {row['film_id']}: {raw_snapshot_url(row['mph_url'], ts)}")
        else:
            print(f"[tidak ada] {row['film_id']}")
    films.to_csv(films_csv_path(cfg), index=False)


def cmd_scrape(cfg: dict) -> None:
    """Mengunduh naskah dan daftar klaim plot hole untuk semua film yang tidak dikecualikan."""
    films = load_films(cfg)
    films = films[films["wayback_timestamp"] != ""]

    results = []
    for _, row in films.iterrows():
        try:
            info = scrape_film(row, cfg)
            results.append(info)
            print(f"[ok]    {info['film_id']}: {info['screenplay_chars']:,} karakter, "
                  f"{info['gt_count']} klaim")
        except Exception as e:
            print(f"[GAGAL] {row['film_id']}: {e}")

    # Checksum hanya ditulis jika ada film yang berhasil diunduh.
    if results:
        update_checksums(results, cfg["paths"]["manifest"] / "checksums.csv")


def cmd_preprocess(cfg: dict) -> None:
    """Membersihkan dan membagi setiap naskah menjadi unit, lalu menyimpan statistik dataset."""
    rows = []
    for film_id in load_films(cfg)["film_id"]:
        try:
            s = preprocess_film(film_id, cfg)
            rows.append(s)
            print(f"[ok]    {film_id}: {s['tokens']:,} token, {s['units']} unit ({s['segmentation']})")
        except Exception as e:
            print(f"[GAGAL] {film_id}: {e}")

    if rows:
        out = cfg["paths"]["results"] / "dataset_stats.csv"
        pd.DataFrame(rows).to_csv(out, index=False)
        print(f"\nStatistik dataset disimpan di {out}")


def cmd_run(cfg: dict, args) -> None:
    """Menjalankan inferensi. Dengan --dry-run, hanya menghitung jumlah panggilan dan estimasi biaya."""
    planned = run_grid(cfg, models=args.models, strategies=args.strategies,
                       items=args.items, dry_run=args.dry_run)
    if args.dry_run:
        if not planned:
            print("Tidak ada panggilan yang perlu dijalankan karena semuanya sudah selesai.")
            return
        df = pd.DataFrame(planned)
        summary = df.groupby(["model", "strategy"])[
            ["calls", "est_input_tokens", "est_input_cost_usd"]].sum()
        print(summary.to_string())
        print(f"\nTotal: {df['calls'].sum()} panggilan, "
              f"~{df['est_input_tokens'].sum():,} token input, "
              f"~${df['est_input_cost_usd'].sum():.2f} biaya input.")
        print("Biaya output belum termasuk (biasanya menambah 20-60%, tergantung panjang jawaban).")


def cmd_parse(cfg: dict, args) -> None:
    """Membaca semua output model, memverifikasi kutipan, lalu menyimpan skor dan ringkasannya."""
    scores, quotes = collect_outputs(cfg, items=args.items)
    if not scores:
        print("Belum ada output penilaian berstatus ok.")
        return

    # Alasan dan kutipan model dapat memuat teks naskah, sehingga hanya disimpan lokal dan tidak di-commit.
    exp_dir = cfg["paths"]["outputs"] / cfg["experiment"]["name"]
    pd.DataFrame(scores).to_csv(exp_dir / "scores_detail.csv", index=False)
    pd.DataFrame(quotes).to_csv(exp_dir / "quotes.csv", index=False)

    # Skor dan ringkasan hanya berisi ID dan angka, sehingga aman di-commit.
    results = cfg["paths"]["results"]
    pd.DataFrame(scores).drop(columns=["reason"]).to_csv(results / "llm_scores.csv", index=False)
    summary = summarize(scores, quotes)
    summary.to_csv(results / "parse_stats.csv", index=False)
    print(summary.to_string(index=False))
    print(f"\n{len(scores)} penilaian dan {len(quotes)} kutipan dibaca. "
          f"Skor disimpan di {results / 'llm_scores.csv'}.")

def main() -> None:
    """Membaca perintah dari terminal dan menjalankan fungsi yang sesuai."""
    parser = argparse.ArgumentParser(prog="plothole")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="menampilkan konfigurasi dan status setup")
    sub.add_parser("find-snapshots", help="mencari snapshot Wayback untuk film yang belum memilikinya")
    sub.add_parser("scrape", help="mengunduh naskah dan daftar klaim semua film")
    sub.add_parser("preprocess", help="membersihkan dan membagi naskah, lalu menyimpan statistik dataset")

    p_run = sub.add_parser("run", help="menjalankan inferensi untuk semua kombinasi model dan strategi")
    p_run.add_argument("--models", nargs="+", help="contoh: --models deepseek gemini (bawaan: semua)")
    p_run.add_argument("--strategies", nargs="+", help="contoh: --strategies zero_shot (bawaan: semua)")
    p_run.add_argument("--items", nargs="+", help="contoh: --items the_village (bawaan: semua)")
    p_run.add_argument("--dry-run", action="store_true", help="hanya menghitung panggilan dan estimasi biaya")

    p_parse = sub.add_parser("parse", help="membaca output model, memverifikasi kutipan, dan menyimpan skor")
    p_parse.add_argument("--items", nargs="+", help="contoh: --items L01 L02 (bawaan: semua item)")
    
    args = parser.parse_args()
    cfg = load_config(args.config)

    if args.command == "info":
        cmd_info(cfg)
    elif args.command == "find-snapshots":
        cmd_find_snapshots(cfg)
    elif args.command == "scrape":
        cmd_scrape(cfg)
    elif args.command == "preprocess":
        cmd_preprocess(cfg)
    elif args.command == "run":
        cmd_run(cfg, args)
    elif args.command == "parse":
        cmd_parse(cfg, args)


if __name__ == "__main__":
    main()