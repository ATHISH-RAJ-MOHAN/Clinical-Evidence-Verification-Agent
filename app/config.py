"""Server-only configuration. Never serialize environment variables or secrets."""
import json
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env', override=False)


def llm_config():
    return {
        'endpoint': os.getenv('LLM_CHAT_URL') or 'https://api.openai.com/v1/chat/completions',
        'key': os.getenv('LLM_API_KEY') or os.getenv('OPENAI_API_KEY', ''),
        'model': os.getenv('LLM_MODEL') or os.getenv('OPENAI_MODEL', 'gpt-4o-mini'),
        'timeout': min(30, max(1, float(os.getenv('LLM_TIMEOUT_SECONDS', '12')))),
        'retries': min(2, max(0, int(os.getenv('LLM_MAX_RETRIES', '1')))),
    }


def policies():
    """Optional JSON file contains only facility demo data-quality settings."""
    result = {'north': {'freshness_hours': 30}, 'south': {'freshness_hours': 24}}
    if os.getenv('FACILITY_POLICY_FILE'):
        supplied = json.loads(Path(os.environ['FACILITY_POLICY_FILE']).read_text())
        for facility, value in supplied.items():
            if facility not in result or set(value) != {'freshness_hours'}:
                raise ValueError('Invalid facility policy')
            hours = value['freshness_hours']
            if isinstance(hours, bool) or not isinstance(hours, (int, float)) or not 0 < hours <= 720:
                raise ValueError('Invalid freshness window')
            result[facility] = value
    return result
