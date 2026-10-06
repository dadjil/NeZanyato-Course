from nezanyato_common.config import BaseServiceSettings
from pydantic import AliasChoices, Field, PostgresDsn


class Settings(BaseServiceSettings):
    service_name: str = "catalog"
    service_version: str = "0.1.0"
    api_prefix: str = "/api/catalog"
    database_url: PostgresDsn = Field(
        validation_alias=AliasChoices("DATABASE_URL", "CATALOG_DATABASE_URL"),
    )
