# Backend PHP de Empresas

Implementa las APIs de Empresas, MiPyME, Saldos iniciales y Artículos. El frontend consume estas APIs; el servicio MCP/Usuarios no se modifica y los servidores Python permanecen intactos.

## Requisitos

- PHP 8.2 o superior con `pdo_mysql` y `curl`.
- Variables `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` y `DB_NAME` en `empresas/.env` o, como alternativa, en el `.env` de la raíz del proyecto.
- AGW de Usuarios disponible en `http://127.0.0.1:25569` (o `URL_BASE_AGW_USUARIOS`).

## Iniciar

Desde la raíz del proyecto, ejecutar cada comando en una terminal independiente:

```powershell
php -S 127.0.0.1:3000 .\empresas\php\router.php
php -S 127.0.0.1:8002 .\empresas\php\router.php
php -S 127.0.0.1:8003 .\empresas\php\router.php
```

Los puertos corresponden a Empresas/MiPyME, Saldos iniciales y Artículos. Se pueden configurar con `PUERTO_MS_EMPRESAS`, `PUERTO_MS_SALDOS` y `PUERTO_MS_ARTICULOS`.

El CRUD de productos y servicios usa la tabla existente `venta_producto_servicio`. Ejecuta una sola vez `empresas/migraciones/alinear_tabla_venta_producto_servicio.sql` para asociar cada registro con su empresa. Los códigos permanecen globalmente únicos porque las líneas de factura los referencian directamente. El backend no ejecuta migraciones automáticamente.

El repositorio Python heredado de artículos sigue consultando `articulos` y no se modifica en esta integración; usa el servicio PHP para operar sobre `venta_producto_servicio`.

Antes de usar Empresas y Saldos iniciales, la base debe incluir `empresas.apertura_bloqueada` y `detalles_saldos_iniciales.subcuenta`. La migración existente `empresas/migraciones/alinear_esquema_empresas_saldos.sql` agrega esas columnas; este backend no la ejecuta.

## Conectar el frontend

En una cuarta terminal, desde la raíz del proyecto, sirve el frontend en un origen fijo:

```powershell
php -S 127.0.0.1:8080 -t .\frontend
```

Abre `http://127.0.0.1:8080/login.html` e inicia sesión. Mantén todas las páginas del frontend bajo ese mismo origen para que el token y la empresa activa de `sessionStorage` estén disponibles en los demás formularios.

La integración usa las APIs de los puertos anteriores para iniciar sesión, listar/crear/editar empresas, consultar MiPyME, registrar saldos iniciales y operar el catálogo de artículos. El dashboard muestra los movimientos y métricas disponibles; las obligaciones fiscales todavía no están conectadas.

El catálogo de subcuentas PUC es dato maestro y debe cargarse desde una fuente autorizada. Si está vacío, el formulario de saldos históricos bloqueará el registro; no se deben inventar ni sembrar cuentas de ejemplo.

Antes de crear una empresa, confirma que MySQL, AGW y los tres servicios PHP estén disponibles y que el usuario autenticado tenga permisos. El alta persiste la empresa y después la vincula con AGW; esas operaciones no son una transacción distribuida. Para saldos históricos, el frontend crea primero la empresa, luego el saldo por líneas PUC y finalmente consolida la apertura. No repitas el alta si la respuesta indica que la empresa ya fue guardada.
