"""A thin client for `/api/v1`, plus where its settings are kept on this machine."""

from autopilot_client.api import ApiClient, ApiError, Unreachable
from autopilot_client.local import DEFAULT_API_URL, home, load_json, save_secret_json

__all__ = [
    "DEFAULT_API_URL",
    "ApiClient",
    "ApiError",
    "Unreachable",
    "home",
    "load_json",
    "save_secret_json",
]
