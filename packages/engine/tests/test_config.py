from pathlib import Path

import pytest
from autopilot_engine.config import ConfigError, parse_config

EXAMPLE = Path(__file__).parents[3] / "autopilot.example.yaml"
MINIMAL = "version: 1\nproject: {name: a, repository: org/a}\n"


def test_shipped_example_is_valid() -> None:
    config = parse_config(EXAMPLE.read_text())
    assert config.project.repository == "organization/backend-api"
    assert config.agents.implementation == "codex"


def test_defaults_are_safe() -> None:
    config = parse_config(MINIMAL)
    assert config.pull_request.draft
    assert config.pull_request.require_human_merge
    assert not config.automation.enabled


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ("pull_request: {require_human_merge: false}", "require_human_merge"),
        ("pull_request: {branch_prefix: main}", "branch_prefix"),
        ("security: {protected_path: [x]}", "protected_path"),
        ("agents: {review: gpt}", "agents.review"),
        ("execution: {max_retries: 99}", "max_retries"),
        ("validation: {image: --privileged}", "validation.image"),
    ],
)
def test_unsafe_or_mistyped_settings_are_rejected(extra: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        parse_config(MINIMAL + extra)


@pytest.mark.parametrize("text", ["", "- a", "a: [", "x" * 70_000])
def test_malformed_documents(text: str) -> None:
    with pytest.raises(ConfigError):
        parse_config(text)


def test_yaml_tags_cannot_construct_objects() -> None:
    with pytest.raises(ConfigError):
        parse_config("version: !!python/object/apply:os.system ['true']")
