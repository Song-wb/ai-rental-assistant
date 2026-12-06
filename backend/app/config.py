import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PROMPT_VERSION = "2026-12-05"
RULE_VERSION = "1.0.0"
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
        self.ai_base_url = os.environ.get("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.ai_api_key = os.environ.get("AI_API_KEY", "").strip()
        self.ai_model = os.environ.get("AI_MODEL", "gpt-4o-mini").strip()
        mode = os.environ.get("AI_MODE", "auto").strip().lower()
        if mode == "auto":
            mode = "live" if self.ai_api_key else "sample"
        if mode not in ("live", "sample"):
            mode = "sample"
        self.ai_mode = mode

    @property
    def ai_public(self) -> dict:
        return {
            "mode": self.ai_mode,
            "model": self.ai_model if self.ai_mode == "live" else "rules-v1",
            "provider": "openai-compatible" if self.ai_mode == "live" else "sample",
            "prompt_version": PROMPT_VERSION,
            "rule_version": RULE_VERSION,
        }
