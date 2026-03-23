from pydantic import field_validator
from pydantic_settings import BaseSettings, EnvSettingsSource, PydanticBaseSettingsSource


class CsvEnvSettingsSource(EnvSettingsSource):
    def prepare_field_value(self, field_name, field, value, value_is_complex):
        if field_name == "service_urls" and isinstance(value, str):
            return value
        return super().prepare_field_value(field_name, field, value, value_is_complex)


class Settings(BaseSettings):
    database_url: str
    anthropic_api_key: str
    voyageai_api_key: str = ""
    service_urls: list[str] = []
    caddy_domain: str = "localhost"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @field_validator("service_urls", mode="before")
    @classmethod
    def parse_service_urls(cls, v):
        if isinstance(v, str):
            return [u.strip() for u in v.split(",") if u.strip()]
        return v

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            CsvEnvSettingsSource(settings_cls),
            dotenv_settings,
            file_secret_settings,
        )
