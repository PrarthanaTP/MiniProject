from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    data_dir: str = "./data"
    database_url: str = "sqlite:///./data/app.db"
    cors_origins: str = "http://localhost:5173"

    max_zip_mb: int = 100
    max_extracted_mb: int = 500
    max_files: int = 5000
    max_file_kb: int = 512

    gemini_api_key: str | None = None
    llm_model: str = "claude-sonnet-5-5"

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"

    use_vectors: bool = True
    embedding_model: str = "all-MiniLM-L6-v2"
    github_token: str | None = None

    @property
    def repos_dir(self) -> Path:
        return Path(self.data_dir) / "repos"

    @property
    def index_dir(self) -> Path:
        return Path(self.data_dir) / "index"


settings = Settings()
