"""Microservicio Python de proveedores."""

from compras.rutas import enrutador_proveedores, iniciar_servidor_modulo


def iniciar_servidor_proveedores() -> None:
    iniciar_servidor_modulo(
        nombre_servicio="compras-proveedores",
        enrutador=enrutador_proveedores,
        env_host="COMPRAS_PROVEEDORES_HOST",
        env_puerto="COMPRAS_PROVEEDORES_PORT",
        puerto_defecto=8011,
    )


if __name__ == "__main__":
    iniciar_servidor_proveedores()
