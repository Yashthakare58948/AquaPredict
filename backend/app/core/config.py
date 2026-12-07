from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    database_url: str = (
        "postgresql+psycopg2://aquapredict:aquapredict@localhost:55432/aquapredict"
    )
    app_name: str = "AquaPredict"
    app_version: str = "0.1.0"
    app_env: str = "development"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    data_dir: str = "data"
    local_pg_dir: str = ".local/pgsql"
    local_pgdata_dir: str = ".local/pgdata"
    local_pg_port: int = 55432
    data_gov_in_key: str = ""
    enable_wris_live: bool = False
    risk_method_version: str = "1.0"

    model_config = SettingsConfigDict(env_file=str(PROJECT_ROOT / ".env"), extra="ignore")

    @property
    def data_path(self) -> Path:
        path = Path(self.data_dir)
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def geojson_path(self) -> Path:
        return self.data_path / "geojson"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
