"""Microservicio Python de notas contables de compra."""

from pathlib import Path
import sys

_RAIZ = str(Path(__file__).resolve().parents[2])
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

from compras.configuracion import cargar_variables_entorno  # noqa: E402
from compras.rutas import enrutador_notas_contables, iniciar_servidor_modulo  # noqa: E402

cargar_variables_entorno()


def iniciar_servidor_notas() -> None:
    iniciar_servidor_modulo(
        nombre_servicio="compras-notas",
        enrutador=enrutador_notas_contables,
        env_host="COMPRAS_NOTAS_HOST",
        env_puerto="COMPRAS_NOTAS_PORT",
        puerto_defecto=8014,
    )


if __name__ == "__main__":
    iniciar_servidor_notas()
