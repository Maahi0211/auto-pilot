"""Re-export of the parser, which lives in contracts so the API can use it too."""

from autopilot_contracts.config_file import MAX_CONFIG_BYTES, ConfigError, parse_config

__all__ = ["MAX_CONFIG_BYTES", "ConfigError", "parse_config"]
