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
