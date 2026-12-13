# Backend PHP de Empresas

Implementa las APIs de Empresas, MiPyME, Saldos iniciales y Artículos. La autenticación y la pantalla de login pertenecen al módulo externo de Usuarios; este proyecto solo conecta con ese servicio.

## Requisitos

- PHP 8.2 o superior con `pdo_mysql` y `curl`.
- Variables `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` y `DB_NAME` en `empresas/backend/.env` o `empresas/.env`.
- El AGW debe estar instalado y ejecutándose por separado. Configura `URL_BASE_AGW_USUARIOS` en el `.env` raíz cuando no esté disponible en `http://127.0.0.1:8000`.
- El navegador accede al login y a las APIs a través de la entrada web de Empresas, usando rutas del mismo origen. Las direcciones internas no se configuran en JavaScript.
- Configura `URL_BASE_AGW_USUARIOS` en el entorno del backend de Empresas si el AGW no está en su dirección local predeterminada. Configura los puertos internos PHP mediante `PUERTO_MS_EMPRESAS`, `PUERTO_MS_SALDOS` y `PUERTO_MS_ARTICULOS`.
- El gateway integra Ventas mediante `PUERTO_MS_VENTAS` (por defecto `8007`), que debe coincidir con `VENTAS_PORT`.
- El gateway integra el módulo IVA mediante `PUERTO_MS_IVA` (por defecto `8008`), que debe coincidir con `IVA_PORT`.

## Iniciar

Desde la raíz del proyecto, ejecutar cada comando en una terminal independiente:

```powershell
php -S 127.0.0.1:3000 .\empresas\backend\php\router.php
php -S 127.0.0.1:8002 .\empresas\backend\php\router.php
php -S 127.0.0.1:8003 .\empresas\backend\php\router.php
```

Los puertos corresponden a Empresas/MiPyME, Saldos iniciales y Artículos; se pueden configurar con `PUERTO_MS_EMPRESAS`, `PUERTO_MS_SALDOS` y `PUERTO_MS_ARTICULOS`. El AGW externo debe estar disponible antes de iniciar sesión.

## Iniciar el microservicio de IVA

El servicio reutiliza las variables de base de datos de `empresas/.env` o del `.env` raíz. Si necesitas configuración propia, crea `empresas/backend/ms-07-gestion-iva/.env` y, desde la raíz del proyecto, ejecuta:

```powershell
python .\empresas\backend\ms-07-gestion-iva\servidor_iva.py
```

El servicio escucha por defecto en el puerto `8008`. Debe permanecer activo para que Empresas y Ventas consulten las tarifas del módulo IVA.

## Saldos históricos por totales

Para bases de datos existentes, ejecuta una vez `empresas/backend/migraciones/agregar_totales_imagen_saldos_iniciales.sql`. El formulario guarda los totales de débitos y créditos en `saldos_iniciales` y conserva una imagen PNG, JPG o WEBP opcional de hasta 5 MB. Los totales deben ser iguales para consolidar la apertura.

## Iniciar Ventas en la entrada compartida

Desde otra terminal, inicia el servidor HTTP consolidado de Ventas:

```powershell
python .\ventas\Backend\rutas\servidor_ventas.py

```

El servidor escucha por defecto en el puerto `8007`. La entrada web comparte la misma sesión y publica las páginas de Ventas bajo `/ventas/Frontend/`; las solicitudes a `/api/v1/ventas/` se reenvían al servidor de Ventas. Si cambias el puerto, configura el mismo valor en `VENTAS_PORT` y `PUERTO_MS_VENTAS`.
Las solicitudes a la API de Ventas aceptan cuerpos de hasta 1 MiB para permitir facturas con varios ítems; las demás APIs reenviadas conservan el límite de 8 KiB.

## Iniciar el AGW externo de Usuarios

En otra terminal, desde la raíz de `micajaplus_v2`, inicia el servidor del módulo externo:

```powershell
python .\usuarios\backend\servidor_agw.py
```

Debe permanecer ejecutándose y escuchar en el puerto `8000`; el backend de Usuarios debe tener sus dependencias y su propio `.env` configurados. Si ese proceso se detiene, el login y la validación de sesión no estarán disponibles.

El CRUD de productos y servicios usa la tabla existente `venta_producto_servicio`. Ejecuta una sola vez `empresas/migraciones/alinear_tabla_venta_producto_servicio.sql` para asociar cada registro con su empresa. Los códigos permanecen globalmente únicos porque las líneas de factura los referencian directamente. El backend no ejecuta migraciones automáticamente.

El repositorio Python heredado de artículos sigue consultando `articulos` y no se modifica en esta integración; usa el servicio PHP para operar sobre `venta_producto_servicio`.

Antes de usar Empresas y Saldos iniciales, la base debe incluir `empresas.apertura_bloqueada` y `detalles_saldos_iniciales.subcuenta`. La migración existente `empresas/migraciones/alinear_esquema_empresas_saldos.sql` agrega esas columnas; este backend no la ejecuta.

## Conectar el frontend

En otra terminal, desde la raíz del proyecto, inicia la entrada web y el frontend:

```powershell
php -S 127.0.0.1:8080 -t .\empresas\frontend .\empresas\backend\php\entrada_web.php
```

Abre `http://127.0.0.1:8080/dashboard_principal.html`. Si no hay sesión válida, MiCaja+ abre el login de Usuarios mediante `/x/l` y vuelve al dashboard después de autenticar. Mantén las páginas bajo el mismo origen para conservar el token de sesión.

La entrada web traduce los identificadores de `/x/` a las operaciones internas, reenvía `/agw/` a Usuarios y `/api/v1/ventas/` al servidor de Ventas. También mantiene las rutas `/servicios/empresas/`, `/servicios/saldos/` y `/servicios/articulos/` para compatibilidad. Si un servicio no está disponible, responde con un error 502. El AGW y las APIs deben seguir ejecutándose.

Los identificadores y los puertos internos no son secretos: ocultar nombres en el navegador no protege las APIs ni impide descubrirlas por la red. Restringe las APIs internas mediante firewall o red privada; en particular, el AGW de Usuarios escucha en todas las interfaces por defecto. Publica únicamente la entrada web y usa HTTPS en producción. El servidor integrado de PHP es solo para desarrollo; en producción configura un servidor web que implemente las mismas rutas y restricciones.

El proyecto usa el AGW externo para iniciar sesión y validar permisos, y sus APIs locales para listar/crear/editar empresas, consultar MiPyME, registrar saldos iniciales y operar el catálogo de artículos. El dashboard consulta `GET /api/v1/empresas/{nit}/dashboard` para cargar los datos de la empresa, las métricas del mes y los últimos movimientos; el NIT debe corresponder a una empresa autorizada para la sesión.

El dashboard acepta un NIT numérico en la dirección y selecciona la empresa solo después de comprobar en el servidor que existe y que el usuario tiene acceso. Un NIT inválido, o una respuesta de acceso denegado o empresa no encontrada, devuelve al listado con un aviso. Sin NIT ni selección se vuelve al listado.

El catálogo de subcuentas PUC es dato maestro y debe cargarse desde una fuente autorizada. Si está vacío, el formulario de saldos históricos bloqueará el registro; no se deben inventar ni sembrar cuentas de ejemplo.

Los departamentos y municipios de los formularios se consultan mediante `GET /api/v1/ubicaciones` desde la tabla `deptos_ciudades`. El catálogo debe estar cargado en la base de Empresas; si falla o está vacío, se informa el error y no se permite guardar con datos de ubicación incompletos.

Antes de crear una empresa, confirma que MySQL, AGW y los tres servicios PHP estén disponibles y que el usuario autenticado tenga permisos. El alta persiste la empresa y después la vincula con AGW; esas operaciones no son una transacción distribuida. Para saldos históricos, el frontend crea primero la empresa, luego el saldo por líneas PUC y finalmente consolida la apertura. No repitas el alta si la respuesta indica que la empresa ya fue guardada.

En Información de la empresa, la tarjeta de saldos iniciales se muestra y consulta únicamente cuando el modo de inicialización registrado es `CON_SALDOS`. Para empresas `EN_BLANCO` permanece oculta.

Para registrar hasta cuatro actividades económicas por empresa, el backend crea `empresas_codigos_ciiu` al necesitarla si aún no existe, usando `empresas/backend/migraciones/codigos_ciiu_empresa.sql`. Las tablas `empresas` y `codigo_ciiu` deben existir y el usuario de MySQL necesita permisos para crear tablas y claves foráneas. Si la preparación falla, se informa el error sin sustituir tablas existentes. El primer código se conserva en `empresas.codigo_actividad_economica` y los adicionales se guardan en `empresas_codigos_ciiu`.

En la creación y edición, `codigos_actividad_economica` acepta una lista ordenada de uno a cuatro códigos CIIU activos y sin duplicados; el primero es el principal. El detalle de la empresa devuelve esa lista y mantiene `codigo_actividad_economica` para clientes existentes. Si un cliente anterior actualiza la empresa sin enviar la lista, se conservan los códigos adicionales.

Al crear una empresa, el NIT debe contener exactamente 9 dígitos y no puede ser `000000000`. El dígito de verificación se calcula automáticamente al ingresar el octavo dígito y el servidor valida que coincida con el cálculo DIAN.
En los formularios de empresa, los campos numéricos señalan letras y símbolos en rojo y bloquean el guardado. Los importes admiten puntos como separadores de miles; teléfono y documento del representante se validan también en el servidor sin eliminar caracteres inválidos.

## Clasificación MiPyME

Al consultar MiPyME por primera vez, el backend prepara automáticamente la base local si aún no existen las tablas ni la vista de UVT. Usa `empresas/backend/migraciones/clasificacion_mipyme_uvt.sql`: conserva las nueve clasificaciones existentes (IDs 1 a 9), agrega los IDs 10 a 12 para grandes empresas y registra la UVT de 2026 de $52.374. El usuario de MySQL necesita permisos para crear y modificar tablas y crear vistas.

La preparación automática comprueba los identificadores del catálogo y no reemplaza configuraciones MiPyME existentes o parciales. Si encuentra una configuración incompleta, un catálogo incompatible o falta de permisos, informa el error para que un administrador revise la base y el registro del servidor. Como MySQL aplica los cambios de estructura fuera de una transacción, una falla durante la preparación puede requerir revisión manual; realiza un respaldo antes de actualizar la base.

Los límites normativos están en UVT y la vista `clasificacion_mipyme_vigente` los convierte con la UVT configurada para el año actual. Las columnas antiguas `ingreso_min` e `ingreso_max` de `clasificacion_mipyme` no son los límites vigentes.

Cada año, tras verificar la resolución de la DIAN, registra el nuevo valor entero en `mipyme_uvt_anual` con el año correspondiente. No se consulta ni actualiza automáticamente la resolución; si falta el año actual, la clasificación muestra un error en lugar de utilizar límites antiguos. Para una base nueva, carga el catálogo de clasificaciones antes de ejecutar la migración.

La clasificación se basa en ingresos por actividades ordinarias anuales, no en capital ni saldos de apertura. En el formulario, el rango completo debe pertenecer a una misma categoría; una empresa nueva puede utilizar la proyección anual que establezca su política. Los límites superiores son inclusivos y la siguiente categoría comienza por encima de ese límite.
Los formularios muestran el motivo cuando no se puede clasificar, por ejemplo, si el rango cruza categorías o falta el catálogo vigente.

El rango de ingresos digitado se guarda por empresa en `empresas_rango_ingresos_mipyme`, separado de los límites normativos de la categoría. El backend crea esta tabla si no existe mediante `empresas/backend/migraciones/rango_ingresos_mipyme_empresa.sql`; MySQL necesita permisos para crear tablas y claves foráneas. Las empresas anteriores no conservaban el rango ingresado: se muestra como no registrado y puede ingresarse al editar, sin sustituirlo por los límites de la categoría.
