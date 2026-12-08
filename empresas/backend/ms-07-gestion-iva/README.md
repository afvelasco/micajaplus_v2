# MS-07 Gestión Global de IVA

Microservicio independiente para administrar el catálogo global e histórico de tarifas de IVA de MiCaja+ (`tabla iva` en `mi_caja_plus.sql`).

## Reglas de negocio
- **Catálogo global:** No pertenece a una empresa puntual (`sin nit`).
- **Inmutabilidad histórica:** No existen `PUT` ni `DELETE` (responden `405`). Para un cambio normativo se crea una nueva tarifa y se desactiva la anterior.
- **Control de acceso (AGW):**
  - Lectura (`GET /api/v1/iva`, `/api/v1/iva/activos`, `/api/v1/iva/{id}`, `/api/v1/iva/{id}/validar`): cualquier rol con sesión activa (`modulo="empresas"`).
  - Gestión (`POST /api/v1/iva`, `PATCH /api/v1/iva/{id}/estado`): exclusivo rol `CONTADOR` (`modulo="iva"`).

## Puesta en marcha
```bash
cd empresas/backend/ms-07-gestion-iva
cp .env.example .env
python -m pip install -r requirements.txt
python servidor_iva.py
```

Escucha por defecto en `http://0.0.0.0:8008`. Ventas consume sus tarifas activas mediante `GET /api/v1/iva/activos`.

## Consumo desde Ventas

El backend de Ventas publica las tarifas activas en `GET /api/v1/ventas/ivas/activos` y consulta este servicio al liquidar cada factura. La propiedad del catálogo y su administración corresponden a Empresas; Ventas mantiene el consumo por HTTP en el puerto `8008`. Para cambiar el host o puerto, configura `URL_BASE_MS_IVA` en el entorno del backend de Ventas; el valor predeterminado es `http://127.0.0.1:8008`.

## Pruebas unitarias
```bash
cd empresas/backend/ms-07-gestion-iva
python -m pytest -v
```
