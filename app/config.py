from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str = f"sqlite:///{ROOT / 'data' / 'codal_demo.db'}"
    chroma_path: str = str(ROOT / "data" / "chroma")
    upload_dir: str = str(ROOT / "data" / "uploads")
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    use_llm_qa: bool = False
    chunk_size: int = 800
    chunk_overlap: int = 120
    top_k: int = 6


settings = Settings()

for path in (ROOT / "data", ROOT / "data" / "uploads", ROOT / "data" / "chroma"):
    path.mkdir(parents=True, exist_ok=True)
