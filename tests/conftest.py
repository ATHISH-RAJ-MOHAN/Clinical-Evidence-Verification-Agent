"""Unit tests never make live provider requests, even with a local .env."""
import pytest
from app import config


@pytest.fixture(autouse=True)
def no_live_llm(monkeypatch):
    monkeypatch.setattr(config, 'llm_config', lambda: {
        'endpoint': 'https://api.openai.com/v1/chat/completions', 'key': '',
        'model': 'mock-model', 'timeout': 1, 'retries': 1,
    })
