from pathlib import Path
import sys

_DIRECTORIO_RUTAS = Path(__file__).resolve().parent
_RAIZ_BACKEND = str(_DIRECTORIO_RUTAS.parent)
_MODULO_ARTICULOS = str(_DIRECTORIO_RUTAS.parent / "ms-04-ventas-facturacion")
_RAIZ_PROYECTO = str(_DIRECTORIO_RUTAS.parents[2])
for _ruta in (_RAIZ_PROYECTO, _RAIZ_BACKEND, _MODULO_ARTICULOS):
    if _ruta not in sys.path:
        sys.path.insert(0, _ruta)

from dotenv import load_dotenv  # noqa: E402
load_dotenv(_DIRECTORIO_RUTAS / ".env", override=False)
load_dotenv(Path(_RAIZ_PROYECTO) / ".env", override=False)

from rutas import (  # type: ignore # noqa: E402
    ContextoPeticion,
    EnrutadorHTTP,
    enrutador_articulos_venta,
    enrutador_clientes_venta,
    enrutador_catalogo_puc,
    enrutador_geografia,
    enrutador_facturas_venta,
    enrutador_cartera_vencimientos,
    enrutador_notas_contables_venta,
    iniciar_servidor_modulo,
)


def crear_enrutador_ventas() -> EnrutadorHTTP:
    """Reúne los recursos del módulo Ventas en un solo servidor HTTP."""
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
                "clientes",
                "catalogo-puc",
                "departamentos-ciudades",
                "facturas-venta",
                "cartera-vencimientos",
                "notas-contables",
            ],
        }

    # Registra facturas primero para evitar que rutas genéricas de otros
    # recursos intercepten sus solicitudes.
    enrutador.incluir(enrutador_facturas_venta)
    enrutador.incluir(enrutador_articulos_venta)
    enrutador.incluir(enrutador_clientes_venta)
    enrutador.incluir(enrutador_catalogo_puc)
    enrutador.incluir(enrutador_geografia)
    enrutador.incluir(enrutador_cartera_vencimientos)
    enrutador.incluir(enrutador_notas_contables_venta)
    return enrutador


def iniciar_servidor_ventas() -> None:
    iniciar_servidor_modulo(
        nombre_servicio="ventas",
        enrutador=crear_enrutador_ventas(),
        env_host="VENTAS_HOST",
        env_puerto="VENTAS_PORT",
        puerto_defecto=8007,
    )


if __name__ == "__main__":
    iniciar_servidor_ventas()