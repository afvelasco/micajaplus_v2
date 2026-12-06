import os
import sys
from pathlib import Path

SERVICIO_DIR = Path(__file__).resolve().parent.parent
if str(SERVICIO_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICIO_DIR))

os.environ.setdefault("DB_HOST", "127.0.0.1")
os.environ.setdefault("DB_PORT", "3306")
os.environ.setdefault("DB_USER", "root")
os.environ.setdefault("DB_PASSWORD", "")
os.environ.setdefault("DB_NAME", "mi_caja_plus")
os.environ.setdefault("URL_AGW_USUARIOS", "http://127.0.0.1:8000/agw/verificar-acceso")
os.environ.setdefault("CORS_ORIGENES", "http://127.0.0.1:8000,http://127.0.0.1:8080")
