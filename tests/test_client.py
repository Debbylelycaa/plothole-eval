"""Tes untuk pemanggil model: penerusan parameter, pencatatan token, dan perhitungan biaya."""
from types import SimpleNamespace

from plothole.inference.client import call_model

MCFG = {
    "model_id": "model-x",
    "price_per_mtok": {"input": 2.0, "output": 10.0},
    "params": {"reasoning_effort": "low", "max_tokens": 100},
}


class FakeCompletions:
    """Pengganti API yang mengembalikan respons tetap dan mencatat argumen yang dikirim."""

    def __init__(self, completion_tokens: int, total_tokens: int):
        self.completion_tokens = completion_tokens
        self.total_tokens = total_tokens

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            model="model-x-2026-10-01",
            choices=[SimpleNamespace(
                message=SimpleNamespace(content='{"score": 1, "reason": "x"}'), finish_reason="stop")],
            usage=SimpleNamespace(prompt_tokens=1_000_000, completion_tokens=self.completion_tokens,
                                  total_tokens=self.total_tokens, completion_tokens_details=None),
        )


def make_client(completions: FakeCompletions):
    """Membungkus pengganti API agar bentuknya sama dengan klien OpenAI."""
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def test_parameter_diteruskan_dan_biaya_dihitung():
    completions = FakeCompletions(completion_tokens=100_000, total_tokens=1_100_000)
    out = call_model(make_client(completions), MCFG, [{"role": "user", "content": "hai"}])

    # Parameter dari konfigurasi diteruskan ke API tanpa diubah.
    assert completions.kwargs["reasoning_effort"] == "low"
    assert completions.kwargs["model"] == "model-x"
    assert out["model_returned"] == "model-x-2026-10-01"
    # Biaya: 1 juta token input x $2 ditambah 100 ribu token output x $10.
    assert out["cost_usd"] == 2.0 + 1.0
    assert out["reasoning_tokens"] is None
    assert out["finish_reason"] == "stop"


def test_token_penalaran_tersembunyi_ikut_dihitung():
    # Kasus seperti Gemini: 50 ribu token penalaran hanya terlihat dari selisih total_tokens.
    completions = FakeCompletions(completion_tokens=100_000, total_tokens=1_150_000)
    out = call_model(make_client(completions), MCFG, [{"role": "user", "content": "hai"}])

    assert out["reasoning_tokens"] == 50_000
    assert out["total_tokens"] == 1_150_000
    # Biaya output mencakup 100 ribu token jawaban dan 50 ribu token penalaran.
    assert out["cost_usd"] == 2.0 + 1.5