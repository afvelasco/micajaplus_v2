# Módulo de Usuarios

## Iniciar el servidor

Requiere Python 3.10 o superior y acceso a la base de datos MySQL configurada.
Desde la raíz del repositorio, instala las dependencias y ejecuta el servidor:

```bash
python -m pip install -r usuarios/backend/requirements.txt
cd usuarios/backend
python servidor_agw.py
```

El servidor escucha en `http://127.0.0.1:8000`. La configuración se carga desde
`usuarios/backend/.env`; debe incluir `DB_HOST`, `DB_PORT`, `DB_USER`,
`DB_PASSWORD`, `DB_NAME`, `PEPPER_SERVIDOR` y `TOKEN_SECRET_KEY`.

## Inicio de sesión desde MiCaja+

En despliegues con el puerto correspondiente, el AGW puede servirse en
`http://<host>:25569/login.html`. MiCaja+ puede enviar `return_to` al login.
Tras autenticar, `form_agw.js` solo acepta el retorno a páginas permitidas de
MiCaja+ en el mismo host y puerto `8080`; si se abre el login directamente,
vuelve al dashboard de MiCaja+ en ese origen. El token se entrega en el
fragmento de la URL para que el cliente lo consuma y lo retire enseguida. Si
MiCaja+ se publica en otro origen, agréguelo a
`MI_CAJA_ORIGENES_PERMITIDOS` antes de cargar `js/form_agw.js`.
