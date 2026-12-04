"""Microservicio Python del catálogo de compras."""

from compras.rutas import enrutador_catalogo_compra, iniciar_servidor_modulo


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
