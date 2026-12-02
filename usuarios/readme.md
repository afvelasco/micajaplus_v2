# Módulo de usuarios

## Iniciar el servidor

Requiere Python 3.10 o superior y acceso a la base de datos MySQL configurada.
Desde la raíz del repositorio, instala las dependencias y ejecuta el servidor:

```bash
python -m pip install -r usuarios/backend/requirements.txt
cd usuarios/backend
python servidor_agw.py
```

El servidor queda disponible en `http://127.0.0.1:8000`. La configuración se
carga desde `usuarios/backend/.env`; debe incluir `DB_HOST`, `DB_PORT`,
`DB_USER`, `DB_PASSWORD`, `DB_NAME`, `PEPPER_SERVIDOR` y `TOKEN_SECRET_KEY`.
