"""Menjalankan semua kombinasi model, strategi, dan item, serta melewati panggilan yang sudah berhasil."""
import json
from datetime import datetime

import pandas as pd
from dotenv import load_dotenv

from plothole.config import PROJECT_ROOT
from plothole.inference.client import call_model, make_client
from plothole.inference.prompts import build_extract_messages, build_judge_messages, build_messages
from plothole.manifest import load_claims
from plothole.preprocessing.tokens import count_tokens
from plothole.scraping.checksums import sha256_text

LOG_COLUMNS = [
    "experiment", "model", "model_id", "model_returned", "strategy", "item_id", "gt_id",
    "film_id", "part", "run", "status", "finish_reason", "prompt_tokens", "completion_tokens",
    "reasoning_tokens", "total_tokens", "latency_s", "cost_usd", "prompt_sha256", "started_at", "error",
]


def output_path(cfg: dict, model: str, strategy: str, item_id: str, run: int, part: str):
    """Menentukan lokasi file output untuk satu panggilan model."""
    exp = cfg["experiment"]["name"]
    return cfg["paths"]["outputs"] / exp / model / strategy / f"{item_id}_run{run}_{part}.json"


def load_output(path) -> dict | None:
    """Membaca output yang sudah tersimpan; mengembalikan None jika belum ada atau belum berhasil."""
    if not path.exists():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    return record if record["status"] == "ok" else None


def append_log(cfg: dict, record: dict) -> None:
    """Menambah satu baris log. Log hanya berisi angka tanpa teks naskah maupun respons, sehingga aman di-commit."""
    path = cfg["paths"]["results"] / "runs_log.csv"
    row = pd.DataFrame([{c: record.get(c) for c in LOG_COLUMNS}])
    row.to_csv(path, mode="a", header=not path.exists(), index=False)


def estimate(ctx: dict, strategy: str, messages: list[dict]) -> None:
    """Mencatat perkiraan jumlah token input dan biaya satu panggilan untuk dry-run."""
    mcfg = ctx["mcfg"]
    n_in = sum(count_tokens(m["content"], ctx["encoding"]) for m in messages)
    ctx["planned"].append({
        "model": mcfg["name"], "strategy": strategy, "calls": 1,
        "est_input_tokens": n_in,
        "est_input_cost_usd": n_in * mcfg["price_per_mtok"]["input"] / 1e6,
    })


def call_and_save(ctx: dict, strategy: str, claim: dict, run: int, part: str,
                  messages: list[dict]) -> dict:
    """Memanggil model satu kali, menyimpan hasilnya, mencatat log, dan menampilkan ringkasannya."""
    cfg, mcfg = ctx["cfg"], ctx["mcfg"]
    record = {
        "experiment": cfg["experiment"]["name"], "model": mcfg["name"],
        "model_id": mcfg["model_id"], "params": mcfg.get("params", {}),
        "strategy": strategy, "item_id": claim["id"], "gt_id": claim["gt_id"],
        "film_id": claim["film_id"], "part": part, "run": run,
        "prompt_sha256": sha256_text(json.dumps(messages, ensure_ascii=False)),
        "started_at": datetime.now().isoformat(timespec="seconds"),
    }
    try:
        record.update(call_model(ctx["client"], mcfg, messages))
        record["status"] = "ok"
    except Exception as e:
        record.update(status="error", error=f"{type(e).__name__}: {e}")

    path = output_path(cfg, mcfg["name"], strategy, claim["id"], run, part)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    append_log(cfg, record)
    ctx["counts"][record["status"]] += 1

    label = f"{mcfg['name']} | {strategy} | {claim['id']} | {part} | run{run}"
    if record["status"] == "ok":
        print(f"[ok]    {label} | {record['prompt_tokens']:,}+{record['completion_tokens']:,} token | "
              f"{record['latency_s']} detik | ${record['cost_usd']:.4f}")
    else:
        print(f"[GAGAL] {label} | {record['error'][:120]}")
    return record


def run_single(ctx: dict, strategy: str, claim: dict, run: int) -> None:
    """Menjalankan strategi satu tahap (zero-shot, role-based, atau CoT) untuk satu item."""
    path = output_path(ctx["cfg"], ctx["mcfg"]["name"], strategy, claim["id"], run, "full")
    if load_output(path):
        return
    messages = build_messages(ctx["cfg"], strategy, claim)
    if ctx["dry_run"]:
        estimate(ctx, strategy, messages)
    else:
        call_and_save(ctx, strategy, claim, run, "full", messages)


def run_chaining(ctx: dict, claim: dict, run: int) -> None:
    """Menjalankan prompt chaining untuk satu item: tahap 1 mengutip naskah, tahap 2 menilai klaim."""
    cfg, name, strategy = ctx["cfg"], ctx["mcfg"]["name"], "prompt_chaining"
    if load_output(output_path(cfg, name, strategy, claim["id"], run, "judge")):
        return

    extract = load_output(output_path(cfg, name, strategy, claim["id"], run, "extract"))
    if extract is None:
        messages = build_extract_messages(cfg, claim)
        if ctx["dry_run"]:
            estimate(ctx, strategy, messages)
        else:
            extract = call_and_save(ctx, strategy, claim, run, "extract", messages)
            if extract["status"] != "ok":
                return

    if ctx["dry_run"]:
        # Kutipan belum tersedia saat dry-run, sehingga estimasi tahap 2 belum mencakup panjang kutipan.
        estimate(ctx, strategy, build_judge_messages(cfg, claim, ""))
        return
    quotes = extract.get("content") or ""
    call_and_save(ctx, strategy, claim, run, "judge", build_judge_messages(cfg, claim, quotes))


def run_grid(cfg: dict, models=None, strategies=None, items=None, dry_run=False) -> list[dict]:
    """Menjalankan setiap kombinasi model, strategi, dan item; dengan dry_run hanya menghitung perkiraan biaya."""
    load_dotenv(PROJECT_ROOT / ".env")
    exp = cfg["experiment"]
    claims = load_claims(cfg)
    if items:
        claims = claims[claims["id"].isin(items)]

    ctx = {"cfg": cfg, "dry_run": dry_run, "encoding": cfg["preprocessing"]["tokenizer"],
           "planned": [], "counts": {"ok": 0, "error": 0}}

    for mcfg in cfg["models"]:
        if models and mcfg["name"] not in models:
            continue
        ctx["mcfg"] = mcfg
        ctx["client"] = None if dry_run else make_client(mcfg)

        for strategy in strategies or exp["strategies"]:
            for claim in claims.to_dict("records"):
                for run in range(1, exp["repeats"] + 1):
                    if strategy == "prompt_chaining":
                        run_chaining(ctx, claim, run)
                    else:
                        run_single(ctx, strategy, claim, run)

    if not dry_run:
        print(f"\nSelesai: {ctx['counts']['ok']} berhasil, {ctx['counts']['error']} gagal "
              f"(panggilan yang sudah berhasil sebelumnya dilewati).")
    return ctx["planned"]