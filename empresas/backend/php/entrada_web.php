<?php
declare(strict_types=1);

require_once __DIR__ . DIRECTORY_SEPARATOR . 'Runtime.php';

Runtime::loadEnvironment();

$uri = (string)($_SERVER['REQUEST_URI'] ?? '/');
$path = parse_url($uri, PHP_URL_PATH);
$query = parse_url($uri, PHP_URL_QUERY);
$method = strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET'));

function errorEntrada(int $status, string $message): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['error' => $message], JSON_UNESCAPED_UNICODE);
    exit;
}

if (!is_string($path) || str_contains(rawurldecode($path), '\\')) {
    errorEntrada(400, 'Ruta inválida.');
}
foreach (explode('/', rawurldecode($path)) as $segment) {
    if ($segment === '.' || $segment === '..' || str_contains($segment, "\0")) {
        errorEntrada(400, 'Ruta inválida.');
    }
}

$clientesApiPrefix = '/api/v1/clientes';
if ($path === $clientesApiPrefix || str_starts_with($path, $clientesApiPrefix . '/')) {
    $clientesServiceIndex = realpath(
        dirname(__DIR__, 3) . DIRECTORY_SEPARATOR . 'ventas'
        . DIRECTORY_SEPARATOR . 'Backend' . DIRECTORY_SEPARATOR . 'ms-02-clientes-php'
        . DIRECTORY_SEPARATOR . 'public' . DIRECTORY_SEPARATOR . 'index.php'
    );
    if ($clientesServiceIndex === false) {
        error_log('[Entrada web] No se encontró el punto de entrada de MS-02 Clientes.');
        errorEntrada(500, 'El servicio de Clientes no está disponible.');
    }

    require $clientesServiceIndex;
    exit;
}

$agwBase = rtrim(Runtime::environment('URL_BASE_AGW_USUARIOS', 'http://127.0.0.1:8000'), '/');
if (str_ends_with($agwBase, '/agw/verificar-acceso')) {
    $agwBase = substr($agwBase, 0, -strlen('/agw/verificar-acceso'));
}
$phpUsuariosBase = rtrim(Runtime::environment('URL_BASE_PHP_USUARIOS', 'http://127.0.0.1:8010'), '/');
$services = [
    '/servicios/empresas' => (int)Runtime::environment('PUERTO_MS_EMPRESAS', '3000'),
    '/servicios/saldos' => (int)Runtime::environment('PUERTO_MS_SALDOS', '8002'),
    '/servicios/articulos' => (int)Runtime::environment('PUERTO_MS_ARTICULOS', '8003'),
    '/servicios/iva' => (int)Runtime::environment('PUERTO_MS_IVA', '8008'),
    '/servicios/reportes' => (int)Runtime::environment('PUERTO_MS_REPORTES', '8009'),
];
$ventasPort = (int)Runtime::environment('PUERTO_MS_VENTAS', '8007');
$comprasPort = (int)Runtime::environment('PUERTO_MS_COMPRAS', '8001');

$base = null;
$upstreamPath = '';
$servicePrefix = '';
$authPrefix = '';
$operations = [
    'c0' => ['empresas', '/codigos-ciiu', ['GET'], false],
    'c1' => ['empresas', '/permisos/empresas', ['GET'], false],
    'c2' => ['empresas', '/empresas/%s', ['DELETE'], true],
    'c3' => ['empresas', '/ubicaciones', ['GET'], false],
    'a0' => ['empresas', '/mipyme', ['GET'], false],
    'a1' => ['empresas', '/mipyme/calcular-clasificacion', ['POST'], false],
    'a2' => ['saldos', '/saldos-iniciales/subcuentas', ['GET'], false],
    'a3' => ['empresas', '/empresas', ['GET', 'POST'], false],
    'a4' => ['saldos', '/saldos-iniciales', ['POST'], false],
    'a5' => ['saldos', '/saldos-iniciales/%s/consolidar', ['POST'], true],
    'a6' => ['empresas', '/empresas/%s', ['GET', 'PUT'], true],
    'a7' => ['empresas', '/mipyme/%s', ['GET'], true],
    'a8' => ['saldos', '/saldos-iniciales/empresa/%s', ['GET'], true],
    'a9' => ['empresas', '/empresas/%s/dashboard', ['GET'], true],
    'b1' => ['articulos', '/articulos', ['GET', 'POST'], false],
    'b2' => ['articulos', '/articulos/%s', ['PUT'], true],
    'r0' => ['reportes', '/reportes/%s', ['GET'], true],
];
if (preg_match('#^/x/([a-z][0-9])(?:/([^/]+))?$#', $path, $match)) {
    $code = $match[1];
    if ($code === 'v1' && !isset($match[2])) {
        if ($method !== 'POST') {
            errorEntrada(405, 'Método no permitido.');
        }
        $base = $agwBase;
        $upstreamPath = '/agw/verificar-acceso';
    } else {
        if (!isset($operations[$code])) {
            errorEntrada(404, 'Recurso no encontrado.');
        }
        [$service, $template, $methods, $requiresParameter] = $operations[$code];
        if (!in_array($method, $methods, true)) {
            errorEntrada(405, 'Método no permitido.');
        }
        if ($requiresParameter !== isset($match[2])) {
            errorEntrada(400, 'Parámetro inválido.');
        }
        $parameter = $requiresParameter ? rawurldecode($match[2]) : '';
        if ($requiresParameter && ($parameter === '' || str_contains($parameter, '/')
            || str_contains($parameter, '\\') || preg_match('/[\x00-\x1f\x7f]/', $parameter))) {
            errorEntrada(400, 'Parámetro inválido.');
        }
        $port = $services['/servicios/' . $service];
        if ($port < 1 || $port > 65535) {
            error_log('[Entrada web] Puerto de servicio inválido.');
            errorEntrada(500, 'Configuración del servicio inválida.');
        }
        $base = 'http://127.0.0.1:' . $port;
        $upstreamPath = '/api/v1' . ($requiresParameter
            ? sprintf($template, rawurlencode($parameter))
            : $template);
    }
}
$comprasApiPrefix = '/api/v1/compras';
if ($base === null && ($path === $comprasApiPrefix || str_starts_with($path, $comprasApiPrefix . '/'))) {
    if ($comprasPort < 1 || $comprasPort > 65535) {
        error_log('[Entrada web] Puerto de Compras inválido.');
        errorEntrada(500, 'Configuración del servicio inválida.');
    }
    $base = 'http://127.0.0.1:' . $comprasPort;
    $upstreamPath = substr($path, strlen('/api/v1/compras'));
    if ($upstreamPath === '') {
        $upstreamPath = '/compras/salud';
    } elseif (!str_starts_with($upstreamPath, '/compras/')) {
        $upstreamPath = '/compras' . $upstreamPath;
    }
}

$ventasApiPrefix = '/api/v1/ventas';
if ($base === null && ($path === $ventasApiPrefix || str_starts_with($path, $ventasApiPrefix . '/'))) {
    if ($ventasPort < 1 || $ventasPort > 65535) {
        error_log('[Entrada web] Puerto de Ventas inválido.');
        errorEntrada(500, 'Configuración del servicio inválida.');
    }
    $base = 'http://127.0.0.1:' . $ventasPort;
    $upstreamPath = $path;
}

foreach ($services as $prefix => $port) {
    if ($path === $prefix || str_starts_with($path, $prefix . '/')) {
        if ($port < 1 || $port > 65535) {
            error_log('[Entrada web] Puerto de servicio inválido.');
            errorEntrada(500, 'Configuración del servicio inválida.');
        }
        $base = 'http://127.0.0.1:' . $port;
        $upstreamPath = '/api/v1' . substr($path, strlen($prefix));
        $servicePrefix = $prefix;
        break;
    }
}

if ($base === null && str_starts_with($path, '/agw/')) {
    $base = $agwBase;
    $upstreamPath = $path;
} elseif ($base === null && str_starts_with($path, '/x/php/')) {
    $recurso = substr($path, strlen('/x/php/'));
    if (!preg_match('/^[a-z_]+\.php$/', $recurso)) {
        errorEntrada(404, 'Recurso no encontrado.');
    }
    $base = $phpUsuariosBase;
    $upstreamPath = '/php/' . $recurso;
} elseif ($base === null && (str_starts_with($path, '/auth/') || str_starts_with($path, '/x/'))) {
    $relative = str_starts_with($path, '/auth/') ? substr($path, 6) : substr($path, 3);
    if ($relative === 'l') {
        $relative = 'index.html';
    }
    $pages = ['index.html', 'login.html', 'recuperar.html', 'codigo.html', 'nuevacontra.html',
        'crea_usuarios.html', 'vincular_usuario.html'];
    if ($method !== 'GET' || (!in_array($relative, $pages, true)
        && !str_starts_with($relative, 'js/')
        && !str_starts_with($relative, 'complementos/')
        && !str_starts_with($relative, 'insumos/'))) {
        errorEntrada(404, 'Recurso no encontrado.');
    }
    $authPrefix = str_starts_with($path, '/auth/') ? '/auth' : '/x';
    $base = $agwBase;
    $upstreamPath = '/' . $relative;
}

if ($base === null) {
    $comprasFrontendPrefix = '/compras/comprasFrontend/';
    $salesFrontendPrefix = '/ventas/Frontend/';
    $empresasFrontendPrefix = '/empresas/frontend/';

    if (str_starts_with($path, $comprasFrontendPrefix)) {
        $frontend = realpath(
            dirname(__DIR__, 3) . DIRECTORY_SEPARATOR . 'compras'
            . DIRECTORY_SEPARATOR . 'comprasFrontend'
        );
        $requested = substr(rawurldecode($path), strlen($comprasFrontendPrefix));
        $file = $frontend === false
            ? false
            : realpath($frontend . DIRECTORY_SEPARATOR . str_replace('/', DIRECTORY_SEPARATOR, $requested));
    } elseif (str_starts_with($path, $salesFrontendPrefix)) {
        $frontend = realpath(
            dirname(__DIR__, 3) . DIRECTORY_SEPARATOR . 'ventas'
            . DIRECTORY_SEPARATOR . 'Frontend'
        );
        $requested = substr(rawurldecode($path), strlen($salesFrontendPrefix));
        $file = $frontend === false
            ? false
            : realpath($frontend . DIRECTORY_SEPARATOR . str_replace('/', DIRECTORY_SEPARATOR, $requested));
    } elseif (str_starts_with($path, $empresasFrontendPrefix)) {
        $frontend = realpath(dirname(__DIR__, 2) . DIRECTORY_SEPARATOR . 'frontend');
        $requested = substr(rawurldecode($path), strlen($empresasFrontendPrefix));
        $file = $frontend === false
            ? false
            : realpath($frontend . DIRECTORY_SEPARATOR . str_replace('/', DIRECTORY_SEPARATOR, $requested));
    } else {
        $frontend = realpath(dirname(__DIR__, 2) . DIRECTORY_SEPARATOR . 'frontend');
        $requested = $path === '/' ? '/dashboard_principal.html' : $path;
        $file = $frontend === false ? false : realpath($frontend . rawurldecode($requested));
    }
    $extensions = ['html', 'js', 'css', 'png'];
    if ($method !== 'GET' || $file === false || !is_file($file)
        || !str_starts_with($file, $frontend . DIRECTORY_SEPARATOR)
        || !in_array(strtolower(pathinfo($file, PATHINFO_EXTENSION)), $extensions, true)) {
        errorEntrada(404, 'Recurso no encontrado.');
    }
    if ($path === '/') {
        header('Location: /dashboard_principal.html', true, 302);
        exit;
    }
    $tiposContenido = [
        'html' => 'text/html; charset=utf-8',
        'js' => 'application/javascript; charset=utf-8',
        'css' => 'text/css; charset=utf-8',
        'png' => 'image/png',
    ];
    $extension = strtolower(pathinfo($file, PATHINFO_EXTENSION));
    header('Content-Type: ' . $tiposContenido[$extension]);
    if (readfile($file) === false) {
        error_log('[Entrada web] No fue posible leer un archivo del frontend.');
        errorEntrada(500, 'No fue posible leer el recurso solicitado.');
    }
    exit;
}

if (!in_array($method, ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'], true)) {
    errorEntrada(405, 'Método no permitido.');
}
$maxBodyBytes = ($path === $ventasApiPrefix || str_starts_with($path, $ventasApiPrefix . '/'))
    ? 1048576
    : 8192;
$esCargaImagenBalance = $method === 'POST' && in_array(
    $path,
    ['/x/a4', '/servicios/saldos/saldos-iniciales', '/api/v1/saldos-iniciales'],
    true
);
if ($esCargaImagenBalance) {
    $maxBodyBytes = 7 * 1024 * 1024;
}
$contentLength = (int)($_SERVER['CONTENT_LENGTH'] ?? 0);
if ($contentLength < 0 || $contentLength > $maxBodyBytes) {
    errorEntrada(413, 'El cuerpo de la petición excede el máximo permitido.');
}
$body = file_get_contents('php://input', false, null, 0, $maxBodyBytes + 1);
if ($body === false) {
    errorEntrada(400, 'No fue posible leer la petición.');
}
if (strlen($body) > $maxBodyBytes) {
    errorEntrada(413, 'El cuerpo de la petición excede el máximo permitido.');
}

$requestHeaders = [];
foreach (['CONTENT_TYPE' => 'Content-Type', 'HTTP_AUTHORIZATION' => 'Authorization',
    'HTTP_COOKIE' => 'Cookie', 'HTTP_X_CSRF_TOKEN' => 'X-CSRF-Token',
    'HTTP_X_COMPANY_NIT' => 'X-Company-NIT', 'HTTP_X_NIT_EMPRESA' => 'X-Nit-Empresa',
    'HTTP_X_EMPRESA_NIT' => 'X-Empresa-Nit',
    'HTTP_EMPRESA_NIT' => 'Empresa-NIT'] as $serverKey => $headerName) {
    if (isset($_SERVER[$serverKey])) {
        $requestHeaders[] = $headerName . ': ' . $_SERVER[$serverKey];
    }
}
$responseHeaders = [];
$curl = curl_init($base . $upstreamPath . (is_string($query) ? '?' . $query : ''));
if ($curl === false) {
    error_log('[Entrada web] No fue posible iniciar la conexión.');
    errorEntrada(502, 'El servicio no está disponible.');
}
$options = [
    CURLOPT_CUSTOMREQUEST => $method,
    CURLOPT_HTTPHEADER => $requestHeaders,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_FOLLOWLOCATION => false,
    CURLOPT_CONNECTTIMEOUT => 3,
    CURLOPT_TIMEOUT => 30,
    CURLOPT_PROTOCOLS => CURLPROTO_HTTP | CURLPROTO_HTTPS,
    CURLOPT_HEADERFUNCTION => static function ($handle, string $line) use (&$responseHeaders): int {
        $separator = strpos($line, ':');
        if ($separator !== false) {
            $name = strtolower(trim(substr($line, 0, $separator)));
            if (in_array($name, ['content-type', 'content-disposition', 'set-cookie', 'cache-control', 'location'], true)) {
                $responseHeaders[] = [$name, trim(substr($line, $separator + 1))];
            }
        }
        return strlen($line);
    },
];
if (in_array($method, ['POST', 'PUT', 'PATCH', 'DELETE'], true)) {
    $options[CURLOPT_POSTFIELDS] = $body;
}
curl_setopt_array($curl, $options);
$response = curl_exec($curl);
$status = (int)curl_getinfo($curl, CURLINFO_RESPONSE_CODE);
if ($response === false || $status < 100) {
    error_log('[Entrada web] Error de conexión: ' . curl_error($curl));
    curl_close($curl);
    errorEntrada(502, 'El servicio no está disponible.');
}
curl_close($curl);

if ($path === '/agw/login' && $status >= 200 && $status < 300) {
    $payload = json_decode($response, true);
    if (!is_array($payload)) {
        error_log('[Entrada web] Respuesta de autenticación inválida.');
        errorEntrada(502, 'El servicio de autenticación devolvió una respuesta inválida.');
    }
    if (!empty($payload['ok'])) {
        $payload['redirigir_a'] = '/dashboard_principal.html';
        $response = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($response === false) {
            errorEntrada(502, 'No fue posible procesar la respuesta de autenticación.');
        }
    }
}

http_response_code($status);
foreach ($responseHeaders as [$name, $value]) {
    if ($name === 'location') {
        if ($servicePrefix !== '' && str_starts_with($value, '/api/v1/')) {
            $value = $servicePrefix . substr($value, strlen('/api/v1'));
        } elseif ($authPrefix !== '' && str_starts_with($value, '/')) {
            $value = $authPrefix . $value;
        } else {
            continue;
        }
    }
    header($name . ': ' . $value, $name !== 'set-cookie');
}
echo $response;