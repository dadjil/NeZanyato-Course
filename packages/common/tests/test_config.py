import pytest
from nezanyato_common.config import BaseServiceSettings


def test_cors_origins_are_parsed_from_comma_separated_string() -> None:
    settings = BaseServiceSettings(
        service_name="test",
        cors_origins="http://localhost:5173, https://nezanyato.example",
    )

    assert settings.cors_origins == [
        "http://localhost:5173",
        "https://nezanyato.example",
    ]


def test_environment_is_local_by_default() -> None:
    settings = BaseServiceSettings(service_name="test")

    assert settings.is_local is True


def test_production_environment_is_not_local() -> None:
    settings = BaseServiceSettings(service_name="test", environment="production")

    assert settings.is_local is False


def test_invalid_environment_is_rejected() -> None:
    with pytest.raises(ValueError, match="somewhere"):
        BaseServiceSettings(service_name="test", environment="somewhere")
