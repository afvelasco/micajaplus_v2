import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("PEPPER_SERVIDOR", "pepper_de_prueba_pytest_micajaplus_2026")
os.environ.setdefault("TOKEN_SECRET_KEY", "clave_secreta_de_prueba_pytest_32bytes")
os.environ.setdefault("TOKEN_EXPIRACION_SEGUNDOS", "3600")
os.environ.setdefault("COSTO_CPU_MEMORIA", "1024")
os.environ.setdefault("TAMANO_BLOQUE", "8")
os.environ.setdefault("PARALELISMO", "1")