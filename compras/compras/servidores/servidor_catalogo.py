"""Microservicio Python del catálogo de compras."""

from pathlib import Path
import sys

_RAIZ = str(Path(__file__).resolve().parents[2])
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

from compras.configuracion import cargar_variables_entorno  # noqa: E402
from compras.rutas import enrutador_catalogo_compra, iniciar_servidor_modulo  # noqa: E402

cargar_variables_entorno()


def iniciar_servidor_catalogo() -> None:
    iniciar_servidor_modulo(
        nombre_servicio="compras-catalogo",
        enrutador=enrutador_catalogo_compra,
        env_host="COMPRAS_CATALOGO_HOST",
        env_puerto="COMPRAS_CATALOGO_PORT",
        puerto_defecto=8012,
    )


if __name__ == "__main__":
    iniciar_servidor_catalogo()
