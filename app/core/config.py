from pathlib import Path
import os, yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')


def load_yaml(name: str):
    with open(ROOT / 'config' / name, encoding='utf-8') as f:
        return yaml.safe_load(f)

CATEGORIES = load_yaml('categories.yaml')
POLICY = load_yaml('policy.yaml')
DATABASE_PATH = os.getenv('DATABASE_PATH', str(ROOT / 'helpdesk.db'))
