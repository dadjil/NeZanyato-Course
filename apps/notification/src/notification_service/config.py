from nezanyato_common.config import BaseServiceSettings
from pydantic import AliasChoices, Field, SecretStr


class Settings(BaseServiceSettings):
    service_name: str = "notification"
    service_version: str = "0.1.0"
    api_prefix: str = "/api/notifications"
    database_url: str = Field(
        validation_alias=AliasChoices(
            "DATABASE_URL",
            "NOTIFICATION_DATABASE_URL",
        ),
    )
    kafka_bootstrap_servers: str = Field(
        default="localhost:9092",
        validation_alias="KAFKA_BOOTSTRAP_SERVERS",
    )
    jwt_secret: SecretStr = Field(validation_alias="JWT_SECRET", min_length=32)
    jwt_issuer: str = Field(default="nezanyato-auth", validation_alias="JWT_ISSUER")
    smtp_host: str = Field(default="localhost", validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=1025, validation_alias="SMTP_PORT")
    smtp_from: str = Field(default="no-reply@nezanyato.local", validation_alias="SMTP_FROM")
    smtp_starttls: bool = Field(default=False, validation_alias="SMTP_STARTTLS")
    auth_database_url: str | None = Field(
        default=None,
        validation_alias="AUTH_DATABASE_URL",
    )
