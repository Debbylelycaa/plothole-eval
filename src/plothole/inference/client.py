"""Satu fungsi pemanggil untuk semua penyedia model melalui endpoint yang kompatibel dengan OpenAI."""
import os
import time

from openai import OpenAI


def make_client(mcfg: dict) -> OpenAI:
    """Membuat klien API untuk satu model berdasarkan API key di file .env."""
    key = os.getenv(mcfg["api_key_env"])
    if not key:
        raise RuntimeError(f"{mcfg['api_key_env']} kosong di .env")
    # Batas waktu dibuat panjang karena prompt dapat mencapai sekitar 50 ribu token.
    # SDK OpenAI sudah mencoba ulang secara otomatis jika permintaan gagal.
    return OpenAI(api_key=key, base_url=mcfg.get("base_url"), timeout=600, max_retries=3)


def call_model(client, mcfg: dict, messages: list[dict]) -> dict:
    """Mengirim pesan ke model dan mengembalikan jawaban beserta jumlah token, waktu, dan biayanya."""
    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=mcfg["model_id"], messages=messages, **mcfg.get("params", {})
    )
    latency = time.perf_counter() - t0

    choice = resp.choices[0]
    usage = resp.usage
    details = getattr(usage, "completion_tokens_details", None)
    reasoning = getattr(details, "reasoning_tokens", None) if details else None
    hidden = usage.total_tokens - usage.prompt_tokens - usage.completion_tokens
    # Sebagian penyedia (misalnya Gemini) tidak melaporkan token penalaran dan tidak memasukkannya
    # ke completion_tokens. Pada kasus itu, token penalaran dihitung dari selisih total_tokens.
    if reasoning is None and hidden > 0:
        reasoning = hidden
    output_tokens = usage.completion_tokens + (hidden if hidden > 0 else 0)

    price = mcfg["price_per_mtok"]
    cost = (usage.prompt_tokens * price["input"] + output_tokens * price["output"]) / 1e6

    return {
        # Versi model yang memproses permintaan, sesuai respons API.
        "model_returned": resp.model,
        "content": choice.message.content,
        "reasoning_content": getattr(choice.message, "reasoning_content", None),
        # Nilai "length" berarti jawaban terpotong karena melebihi batas token.
        "finish_reason": choice.finish_reason,
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "reasoning_tokens": reasoning,
        "total_tokens": usage.total_tokens,
        "latency_s": round(latency, 2),
        "cost_usd": round(cost, 6),
    }