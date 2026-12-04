# Módulo Compras (Proveedores) — Arquitectura Estandarizada con `login/`

Este paquete implementa el **Módulo Compras** con un único servidor HTTP ([servidor_compras.py](servidor_compras.py)) y exactamente la misma estructura por capas de `login/` (`seguridad/`, `modelos/`, `repositorios/`, `servicios/`), complementada con `validadores/` y `rutas/` para mantener archivos cortos y fáciles de mantener en equipo.

## Estructura del módulo

```text
compras/
├── servidor_compras.py           # Punto de entrada único (puerto 8001)
├── seguridad/                    # cliente_agw.py y mapeo de errores
├── validadores/                  # Reglas reutilizables de texto, números y fechas
├── modelos/                      # proveedor_modelo, catalogo_compra_modelo, factura_compra_modelo, nota_contable_modelo
├── repositorios/                 # base_repositorio, referencias_repo y repositorios SQL por entidad
├── servicios/                    # Lógica de negocio con @exigir_sesion_agw("compras")
├── rutas/                        # Enrutador HTTP modular y rutas por entidad
└── tests/                        # Pruebas unitarias e integración real con AGW
```

## Cómo agregar un nuevo recurso en Compras

1. Crear `<entidad>_modelo.py` en `modelos/`, `<entidad>_repositorio.py` en `repositorios/`, `<entidad>_servicio.py` en `servicios/` y `<entidad>_rutas.py` en `rutas/`.
2. Decorar los servicios con `@exigir_sesion_agw("compras")` y `@capturar_errores_compras` (de `compras.seguridad`).
3. Registrar `enrutador.incluir(enrutador_nuevo)` en `crear_enrutador_compras()` dentro de [servidor_compras.py](servidor_compras.py).

## Seguridad (Cliente AGW de Usuarios)

- Todos los endpoints de negocio exigen `Authorization: Bearer <token_sesion>`.
- `compras/seguridad/cliente_agw.py` consulta `POST http://127.0.0.1:8000/agw/verificar-acceso` (configurable con `URL_AGW_USUARIOS`) enviando `{"modulo": "compras", "nit": ...}`.
- El AGW de Usuarios (`login/servidor_agw.py` + `guardia_agw.py`) valida el token, el rol (`CONTADOR`, `AUXILIAR`, `ALMACEN`), el estado `ACTIVO` del usuario y su vínculo `ACTIVO` en `usuarios_empresas` cuando se envía `nit`.

## Ejecución

Desde `backend/`:

```bash
python3 -m compras.servidor_compras
```

Variables opcionales en `.env`:

- `COMPRAS_HOST` (por defecto `127.0.0.1`)
- `COMPRAS_PORT` (por defecto `8001`)

## Endpoints

- `GET /compras/salud`
- **Proveedores**: `POST|GET /compras/proveedores`, `GET|PATCH /compras/proveedores/{numero_documento}`, `PATCH /compras/proveedores/{numero_documento}/estado`
- **Catálogo de compra**: `POST|GET /compras/productos-servicios`, `GET|PATCH /compras/productos-servicios/{id_codigo_item}`
- **Facturas de compra**: `POST|GET /compras/facturas`, `GET /compras/facturas/{id_compra}`, `POST /compras/facturas/{id_compra}/abonos`
- **Notas contables**: `POST /compras/notas-contables`, `GET /compras/notas-contables/{id_nota}`, `GET /compras/notas-contables/compra/{id_compra}`, `GET /compras/facturas/{id_compra}/notas`

## Pruebas unitarias

```bash
cd backend && python3 -m unittest discover -s compras/tests -v
```
