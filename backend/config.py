from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str = f"sqlite+aiosqlite:///{ROOT / 'data' / 'codal.db'}"
    chroma_path: str = str(ROOT / "data" / "chroma")
    upload_dir: str = str(ROOT / "data" / "uploads")
    tesseract_cmd: str | None = None
    embedding_model: str = "paraphrase-multilingual-MiniLM-L12-v2"
    api_host: str = "0.0.0.0"
    api_port: int = 8000


settings = Settings()

Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
Path(settings.chroma_path).mkdir(parents=True, exist_ok=True)
(ROOT / "data").mkdir(parents=True, exist_ok=True)
