"""Punto de entrada HTTP del modulo Compras (Proveedores), equivalente a login/servidor_agw.py."""

from pathlib import Path
import sys

_RAIZ_BACKEND = str(Path(__file__).resolve().parent.parent)
if _RAIZ_BACKEND not in sys.path:
    sys.path.insert(0, _RAIZ_BACKEND)

from dotenv import load_dotenv  # noqa: E402
load_dotenv(Path(_RAIZ_BACKEND) / ".env")

from compras.rutas import (  # noqa: E402
    ContextoPeticion,
    EnrutadorHTTP,
    enrutador_catalogo_compra,
    enrutador_facturas_compra,
    enrutador_notas_contables,
    enrutador_proveedores,
    iniciar_servidor_modulo,
)


def crear_enrutador_compras() -> EnrutadorHTTP:
    """Reune todas las rutas del modulo Compras en un solo servidor HTTP."""
    enrutador = EnrutadorHTTP()

    @enrutador.ruta("GET", "/compras/salud")
    def _salud(_ctx: ContextoPeticion) -> dict:
        return {
            "ok": True,
            "codigo": 200,
            "modulo": "compras",
            "estado": "ACTIVO",
            "recursos": [
                "proveedores",
                "productos-servicios",
                "facturas",
                "notas-contables",
            ],
        }

    enrutador.incluir(enrutador_proveedores)
    enrutador.incluir(enrutador_catalogo_compra)
    enrutador.incluir(enrutador_facturas_compra)
    enrutador.incluir(enrutador_notas_contables)
    return enrutador


def iniciar_servidor_compras() -> None:
    iniciar_servidor_modulo(
        nombre_servicio="compras",
        enrutador=crear_enrutador_compras(),
        env_host="COMPRAS_HOST",
        env_puerto="COMPRAS_PORT",
        puerto_defecto=8001,
    )


if __name__ == "__main__":
    iniciar_servidor_compras()

