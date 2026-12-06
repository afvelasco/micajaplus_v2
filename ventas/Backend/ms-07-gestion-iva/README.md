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
cd ventas/Backend/ms-07-gestion-iva
cp .env.example .env
python -m pip install -r requirements.txt
python servidor_iva.py
```

Escucha por defecto en `http://0.0.0.0:8008`; el servidor consolidado de Ventas usa el puerto `8007`.
El endpoint que consume Ventas es `GET /api/v1/iva/activos`.

## Consumo desde Ventas

El backend de Ventas publica las tarifas activas en `GET /api/v1/ventas/ivas/activos` y consulta este microservicio al liquidar cada factura. Para cambiar el host o puerto del microservicio, configura `URL_BASE_MS_IVA` en el entorno del backend de Ventas; el valor predeterminado es `http://127.0.0.1:8008`.

## Pruebas unitarias
```bash
cd ventas/Backend/ms-07-gestion-iva
python -m pytest -v
```
