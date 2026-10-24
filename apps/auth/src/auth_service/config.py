from nezanyato_common.config import BaseServiceSettings
from pydantic import AliasChoices, EmailStr, Field, PostgresDsn, SecretStr


class Settings(BaseServiceSettings):
    service_name: str = "auth"
    service_version: str = "0.1.0"
    api_prefix: str = "/api/auth"

    database_url: PostgresDsn = Field(
        validation_alias=AliasChoices("DATABASE_URL", "AUTH_DATABASE_URL"),
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        validation_alias=AliasChoices("REDIS_URL", "AUTH_REDIS_URL"),
    )

    jwt_secret: SecretStr = Field(validation_alias="JWT_SECRET", min_length=32)
    jwt_issuer: str = Field(default="nezanyato-auth", validation_alias="JWT_ISSUER")
    access_token_ttl_seconds: int = Field(
        default=900,
        validation_alias="ACCESS_TOKEN_TTL_SECONDS",
        ge=60,
        le=3600,
    )
    refresh_token_ttl_days: int = Field(
        default=30,
        validation_alias="REFRESH_TOKEN_TTL_DAYS",
        ge=1,
        le=90,
    )

    cookie_domain: str | None = None
    cookie_secure: bool | None = None

    kafka_bootstrap_servers: str = Field(
        default="localhost:9092",
        validation_alias="KAFKA_BOOTSTRAP_SERVERS",
    )
    rate_limit_enabled: bool = True

    seed_admin_email: EmailStr | None = None
    seed_admin_password: SecretStr | None = None

    @property
    def secure_cookies(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return not self.is_local
