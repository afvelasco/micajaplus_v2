"""Microservicio Python de facturas de compra."""

from compras.rutas import enrutador_facturas_compra, iniciar_servidor_modulo


def iniciar_servidor_facturas() -> None:
    iniciar_servidor_modulo(
        nombre_servicio="compras-facturas",
        enrutador=enrutador_facturas_compra,
        env_host="COMPRAS_FACTURAS_HOST",
        env_puerto="COMPRAS_FACTURAS_PORT",
        puerto_defecto=8013,
    )


if __name__ == "__main__":
    iniciar_servidor_facturas()
