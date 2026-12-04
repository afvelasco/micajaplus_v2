"""Microservicio Python de notas contables de compra."""

from compras.rutas import enrutador_notas_contables, iniciar_servidor_modulo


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
