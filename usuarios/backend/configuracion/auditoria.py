import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

_DIR_LOGS = Path(__file__).resolve().parent.parent / "logs"
_DIR_LOGS.mkdir(exist_ok=True)


def _obtener_logger_auditoria() -> logging.Logger:
    logger = logging.getLogger("auditoria_usuarios")
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False

    manejador = RotatingFileHandler(
        _DIR_LOGS / "auditoria.log",
        maxBytes=2_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    manejador.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
    logger.addHandler(manejador)
    return logger


_LOGGER_AUDITORIA = _obtener_logger_auditoria()


def registrar_auditoria(
    evento: str,
    actor: str = "sistema",
    objetivo: str = "",
    resultado: str = "OK",
    ip: str = "",
    detalle: str = "",
) -> None:
    registro = {
        "evento": evento,
        "actor": actor or "sistema",
        "objetivo": objetivo,
        "resultado": resultado,
        "ip": ip,
        "detalle": detalle,
    }
    _LOGGER_AUDITORIA.info(json.dumps(registro, ensure_ascii=False))