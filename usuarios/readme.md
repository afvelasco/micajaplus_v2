# Módulo de Usuarios

## Iniciar el servidor

Requiere Python 3.10 o superior y acceso a la base de datos MySQL configurada.
Desde la raíz del repositorio, instala las dependencias y ejecuta el servidor:

```bash
python -m pip install -r usuarios/backend/requirements.txt
cd usuarios/backend
python servidor_agw.py
```

El servidor escucha en todas las interfaces, y localmente está disponible en
`http://127.0.0.1:8000`. La configuración se carga desde
`usuarios/backend/.env`; debe incluir `DB_HOST`, `DB_PORT`, `DB_USER`,
`DB_PASSWORD`, `DB_NAME`, `PEPPER_SERVIDOR` y `TOKEN_SECRET_KEY`.
Los archivos JavaScript de Usuarios usan el mismo origen desde el que se sirve
el frontend. Para acceder desde MiCaja+, inicia la entrada web descrita en
`empresas/backend/php/README.md` en vez de servir el frontend estático por separado.

## Inicio de sesión desde MiCaja+

MiCaja+ sirve el login mediante su entrada web y redirige al dashboard tras
autenticar. El token se conserva en el almacenamiento de sesión del mismo
origen. El AGW independiente también puede servir su propio frontend.
