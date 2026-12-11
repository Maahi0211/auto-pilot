"""Parse `autopilot.yaml`. Callers must pass a copy the agent could not have edited."""

import yaml
from pydantic import ValidationError

from autopilot_contracts.config import RepositoryConfig

MAX_CONFIG_BYTES = 64 * 1024


class ConfigError(ValueError):
    pass


def parse_config(text: str) -> RepositoryConfig:
    if len(text.encode()) > MAX_CONFIG_BYTES:
        raise ConfigError("autopilot.yaml is larger than 64 KiB")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"autopilot.yaml is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError("autopilot.yaml must contain a mapping")
    try:
        return RepositoryConfig.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(map(str, error['loc']))}: {error['msg']}" for error in exc.errors()
        )
        raise ConfigError(f"invalid autopilot.yaml: {problems}") from exc
