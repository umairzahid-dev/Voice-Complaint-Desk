from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str

    llm_provider_order: str = "groq,openrouter"
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-20b"
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str = "openrouter/free"

    gladia_api_key: SecretStr | None = None
    gladia_base_url: str = "https://us.api.gladia.io"

    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str = "https://jp.cloud.langfuse.com"

    support_jwt_secret: SecretStr | None = None
    support_token_expire_minutes: int = 60
    support_agent_1_name: str | None = None
    support_agent_1_email: str | None = None
    support_agent_1_password: SecretStr | None = None
    support_agent_2_name: str | None = None
    support_agent_2_email: str | None = None
    support_agent_2_password: SecretStr | None = None
    frontend_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("support_jwt_secret")
    @classmethod
    def validate_support_jwt_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        secret = value.get_secret_value().strip()
        if not secret:
            return None
        if len(secret) < 32 or secret.lower().startswith(("replace-", "change-me", "your-")):
            raise ValueError("SUPPORT_JWT_SECRET must be a private random value of at least 32 characters.")
        return SecretStr(secret)

    @property
    def allowed_frontend_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]


settings = Settings()
