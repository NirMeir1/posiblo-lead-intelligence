from pathlib import Path

import pytest

from posiblo.config import load_config


@pytest.fixture
def root():
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def configuration(root):
    settings, scoring = load_config(root)
    return settings.model_copy(update={"retries": 0, "domain_delay": 0, "javascript": False}), scoring
