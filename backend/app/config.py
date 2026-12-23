"""Settings, read from backend/.env or environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_ignore_empty=True, extra="ignore"
    )

    database_url: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    # Tried in order. Groq counts the daily limit separately for each model.
    groq_models: list[str] = [
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-20b",
    ]
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    # Optional: A1 then chooses a song through YouTube itself. Free, see docs/HOW-TO-USE.md.
    youtube_api_key: SecretStr | None = None
    # Where the browser reaches this backend when it returns from Google's sign-in.
    backend_url: str = "http://127.0.0.1:8000"
    groq_speech_model: str = "whisper-large-v3-turbo"
    # Daily limits, counted from midnight. The money limit matters only for a paid AI service.
    daily_call_limit: int = 1000
    daily_usd_limit: float = 1.0
    # Sends the code for a forgotten password. Without it, the code goes to a file in data/.
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    # Web addresses allowed to use the backend.
    allowed_origins: list[str] = [
        "http://localhost:8000", "http://127.0.0.1:8000",
        "http://localhost:5173", "http://127.0.0.1:5173",  # npm run dev
    ]
    # Supabase Storage for uploaded files, so that they survive a restart of the server.
    # The address is found from DATABASE_URL if it is not set. The key: Supabase > Project
    # Settings > API Keys > secret key (or the legacy service_role key). Never share it.
    supabase_url: str | None = None
    supabase_service_key: SecretStr | None = None
    # For a server with little memory, such as Render's free plan (512 MB): no memory search
    # model (about 240 MB); memories and files are then found by their words.
    small_server: bool = False
    # The address when A1 runs on a server, such as a1.onrender.com (Render sets it by itself).
    # Then A1 also accepts https://<that address>, and its cookies go only over https.
    public_host: str | None = Field(None, validation_alias=AliasChoices("public_host", "render_external_hostname"))

    @property
    def origins(self) -> list[str]:
        return [*self.allowed_origins, *([f"https://{self.public_host}"] if self.public_host else [])]

    @property
    def hosts(self) -> list[str]:
        return ["localhost", "127.0.0.1", "testserver", *([self.public_host] if self.public_host else [])]


@lru_cache
def get_settings() -> Settings:
    return Settings()
