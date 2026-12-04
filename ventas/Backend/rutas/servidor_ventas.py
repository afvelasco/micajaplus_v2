from pathlib import Path
import sys

_DIRECTORIO_RUTAS = Path(__file__).resolve().parent
_RAIZ_BACKEND = str(_DIRECTORIO_RUTAS.parent)
if _RAIZ_BACKEND not in sys.path:
    sys.path.insert(0, _RAIZ_BACKEND)

from dotenv import load_dotenv  # noqa: E402
load_dotenv(_DIRECTORIO_RUTAS / ".env")

from rutas import (  # type: ignore # noqa: E402
    ContextoPeticion,
    EnrutadorHTTP,
    enrutador_articulos_venta,
    enrutador_catalogo_puc,
    enrutador_facturas,
    enrutador_cartera_vencimientos,
    enrutador_notas_contables_venta,
    iniciar_servidor_modulo,
)


def crear_enrutador_ventas() -> EnrutadorHTTP:
    """Reúne los 5 recursos del módulo Ventas en un solo servidor HTTP."""
    enrutador = EnrutadorHTTP()

    @enrutador.ruta("GET", "/ventas/salud")
    def _salud(_ctx: ContextoPeticion) -> dict:
        return {
            "ok": True,
            "codigo": 200,
            "modulo": "ventas",
            "estado": "ACTIVO",
            "recursos": [
                "articulos",
                "catalogo-puc",
                "facturas-venta",
                "cartera-vencimientos",
                "notas-contables",
            ],
        }

    # Registra facturas primero para evitar que rutas genéricas de otros
    # recursos intercepten sus solicitudes.
    enrutador.incluir(enrutador_facturas)
    enrutador.incluir(enrutador_articulos_venta)
    enrutador.incluir(enrutador_catalogo_puc)
    enrutador.incluir(enrutador_cartera_vencimientos)
    enrutador.incluir(enrutador_notas_contables_venta)
    return enrutador


def iniciar_servidor_ventas() -> None:
    iniciar_servidor_modulo(
        nombre_servicio="ventas",
        enrutador=crear_enrutador_ventas(),
        env_host="VENTAS_HOST",
        env_puerto="VENTAS_PORT",
        puerto_defecto=8003,
    )


if __name__ == "__main__":
    iniciar_servidor_ventas()