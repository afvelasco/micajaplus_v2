import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

_BACKEND = Path(__file__).resolve().parent
_ROOT = _BACKEND.parent.parent
_ENV_FILES = (
    _BACKEND / ".env",
    _ROOT / ".env",
    _ROOT / "empresas" / ".env",
)

for _env_file in reversed(_ENV_FILES):
    if _env_file.is_file():
        load_dotenv(_env_file)


def obtener_conexion():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "mi_caja_plus"),
        charset="utf8mb4",
        autocommit=False,
    )
