# Módulo Compras — Backend

Arquitectura backend exclusiva de Compras:

- Los microservicios de negocio están implementados en Python.
- El punto de acceso HTTP y enrutamiento del módulo está implementado en PHP.
- PHP funciona como monolito de entrada en el puerto `8001` y distribuye cada recurso al microservicio Python correspondiente.

## Microservicios Python

```text
compras/compras/servidores/
├── servidor_proveedores.py  # puerto 8011
├── servidor_catalogo.py     # puerto 8012
├── servidor_facturas.py     # puerto 8013
└── servidor_notas.py        # puerto 8014
```

## Monolito PHP

```text
compras/compras/php/
└── router.php                # puerto 8001
```

El monolito PHP conserva las rutas existentes del frontend y los reenvía:

- `/compras/proveedores` → puerto `8011`
- `/compras/productos-servicios` → puerto `8012`
- `/compras/facturas` → puerto `8013`
- `/compras/notas-contables` → puerto `8014`

## Ejecución desde la raíz del proyecto

```powershell
python -m compras.compras.servidores.servidor_proveedores
python -m compras.compras.servidores.servidor_catalogo
python -m compras.compras.servidores.servidor_facturas
python -m compras.compras.servidores.servidor_notas
php -S 127.0.0.1:8001 compras/compras/php/router.php
```

Variables opcionales:

- `COMPRAS_PROVEEDORES_HOST` / `COMPRAS_PROVEEDORES_PORT`
- `COMPRAS_CATALOGO_HOST` / `COMPRAS_CATALOGO_PORT`
- `COMPRAS_FACTURAS_HOST` / `COMPRAS_FACTURAS_PORT`
- `COMPRAS_NOTAS_HOST` / `COMPRAS_NOTAS_PORT`

## Seguridad (Cliente AGW de Usuarios)

- Todos los endpoints de negocio exigen `Authorization: Bearer <token_sesion>`.
- El PHP monolito conserva el encabezado Authorization al reenviar la petición.
- Cada microservicio Python valida el acceso mediante el AGW de Usuarios.
- El AGW verifica token, rol, estado activo y vínculo activo de la empresa.

## Endpoints mediante PHP :8001

- `GET /compras/salud`
- **Proveedores**: `POST|GET /compras/proveedores`, `GET|PATCH /compras/proveedores/{numero_documento}`, `PATCH /compras/proveedores/{numero_documento}/estado`
- **Catálogo de compra**: `POST|GET /compras/productos-servicios`, `GET|PATCH /compras/productos-servicios/{id_codigo_item}`
- **Facturas de compra**: `POST|GET /compras/facturas`, `GET /compras/facturas/{id_compra}`, `POST /compras/facturas/{id_compra}/abonos`
- **Notas contables**: `POST /compras/notas-contables`, `GET /compras/notas-contables/{id_nota}`, `GET /compras/notas-contables/compra/{id_compra}`, `GET /compras/facturas/{id_compra}/notas`

## Pruebas unitarias

```bash
python -m unittest discover -s compras/compras/tests -v
```
