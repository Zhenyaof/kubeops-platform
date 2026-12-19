from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def split_list(value: str):
    # Comma separated values from an environment variable, e.g. "a, b"
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    # Every setting can be overridden with a KUBEOPS_ environment variable,
    # e.g. KUBEOPS_KUBERNETES_READ_TIMEOUT=10
    model_config = SettingsConfigDict(env_prefix="KUBEOPS_")

    project_name: str = "KubeOps Platform"
    project_description: str = "Kubernetes Cluster Management API"
    version: str = "1.0.1"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # "json" gives one JSON object per line for Loki, "text" is easier to
    # read during local development
    log_format: Literal["json", "text"] = "json"

    # Seconds to wait for a connection to, and a response from, the API server
    kubernetes_connect_timeout: float = Field(default=5, gt=0)
    kubernetes_read_timeout: float = Field(default=20, gt=0)
    # How many times a failed connection is retried before giving up
    kubernetes_retries: int = Field(default=1, ge=0, le=5)
    # Shorter timeout for the readiness check, so the probe answers quickly
    readiness_timeout: float = Field(default=3, gt=0)

    # API key authentication for the /api/v1/cluster endpoints
    auth_enabled: bool = False
    api_keys: str = Field(default="", repr=False)

    # Browser origins allowed to call the API, comma separated
    cors_origins: str = ""

    @property
    def api_key_list(self):
        return split_list(self.api_keys)

    @property
    def cors_origin_list(self):
        return split_list(self.cors_origins)

    @model_validator(mode="after")
    def check_api_keys(self):
        if not self.auth_enabled:
            return self

        if not self.api_key_list:
            raise ValueError(
                "KUBEOPS_AUTH_ENABLED is true but KUBEOPS_API_KEYS is empty"
            )

        if any(len(key) < 16 for key in self.api_key_list):
            raise ValueError("Every API key must be at least 16 characters")

        return self


@lru_cache(maxsize=1)
def get_settings():
    return Settings()


settings = get_settings()

# Kept for code that imports the old constants
PROJECT_NAME = settings.project_name
PROJECT_DESCRIPTION = settings.project_description
VERSION = settings.version
