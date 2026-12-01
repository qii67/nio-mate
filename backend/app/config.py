from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "nio-mate"
    database_url: str = "sqlite+aiosqlite:///./data/nio_mate.db"
    auto_seed_demo: bool = False
    enable_scheduler: bool = True
    cors_origins: str = "http://localhost:5173,http://localhost:8080,http://127.0.0.1:5173,http://127.0.0.1:8080"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def ensure_sqlite_dir(self) -> None:
        if self.database_url.startswith("sqlite"):
            # Extract file path after /// (works for both relative ./data/... and absolute /app/data/...)
            idx = self.database_url.find("///")
            if idx != -1:
                raw_path = self.database_url[idx + 3 :]
                if raw_path and raw_path != ":memory:":
                    Path(raw_path).parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
