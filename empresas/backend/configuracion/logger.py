import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_DIR_LOGS = Path(__file__).resolve().parent.parent / "logs"
_DIR_LOGS.mkdir(exist_ok=True)


def obtener_logger(nombre: str = "backend") -> logging.Logger:
    logger = logging.getLogger(nombre)
    if logger.handlers:
        return logger

    logger.setLevel(logging.ERROR)
    logger.propagate = False

    manejador = RotatingFileHandler(
        _DIR_LOGS / "errores.log",
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    manejador.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    logger.addHandler(manejador)
    return logger