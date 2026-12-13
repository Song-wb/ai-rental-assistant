import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PROMPT_VERSION = "2026-12-13-needs"
RULE_VERSION = "2.0.0"
SCHEMA_VERSION = "1"


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


class Settings:
    def __init__(self) -> None:
        load_dotenv(ROOT / ".env")
        load_dotenv(ROOT / "backend" / ".env")
        self.data_dir = Path(os.environ.get("DATA_DIR", str(ROOT / "data")))
        self.upload_dir = self.data_dir / "uploads"
        self.database_url = "sqlite:///" + str(self.data_dir / "app.db")
        self.ai_base_url = os.environ.get("AI_BASE_URL", "https://api.deepseek.com").rstrip("/")
        self.ai_api_key = os.environ.get("AI_API_KEY", "").strip()
        self.ai_model = os.environ.get("AI_MODEL", "deepseek-flash").strip()
        self.ai_input_price_per_1m_cny = float(os.environ.get("AI_INPUT_PRICE_PER_1M_CNY", "2.0"))
        self.ai_output_price_per_1m_cny = float(os.environ.get("AI_OUTPUT_PRICE_PER_1M_CNY", "8.0"))
        mode = os.environ.get("AI_MODE", "auto").strip().lower()
        if mode == "auto":
            mode = "live" if self.ai_api_key else "sample"
        if mode not in ("live", "sample"):
            mode = "sample"
        self.ai_mode = mode

    def as_sample(self) -> "Settings":
        copy = Settings.__new__(Settings)
        copy.__dict__.update(self.__dict__)
        copy.ai_mode = "sample"
        return copy

    @property
    def ai_public(self) -> dict:
        return {
            "mode": self.ai_mode,
            "model": self.ai_model if self.ai_mode == "live" else "rules-v1",
            "provider": "openai-compatible" if self.ai_mode == "live" else "sample",
            "prompt_version": PROMPT_VERSION,
            "rule_version": RULE_VERSION,
        }


def estimate_cny(model: str, usage: dict, settings) -> float:
    """Preserve historical pricing. Flash uses peak tariffs as an upper estimate."""
    rates = {"gpt-6.1-sol": (14.4, 72.0), "deepseek-flash": (2.0, 8.0)}
    input_rate, output_rate = rates.get(model, (1.0, 4.0))
    if model == getattr(settings, "ai_model", None):
        input_rate = getattr(settings, "ai_input_price_per_1m_cny", input_rate)
        output_rate = getattr(settings, "ai_output_price_per_1m_cny", output_rate)
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    hit = min(prompt, max(0, int(usage.get("prompt_cache_hit_tokens") or 0))) if model == "deepseek-flash" else 0
    return ((prompt - hit) * input_rate + hit * 0.04 + completion * output_rate) / 1_000_000
