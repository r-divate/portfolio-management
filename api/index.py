from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
API_SRC = REPO_ROOT / "apps" / "api"

if str(API_SRC) not in sys.path:
    sys.path.insert(0, str(API_SRC))

from app.main import app
