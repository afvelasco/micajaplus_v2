<?php
declare(strict_types=1);

require_once __DIR__ . DIRECTORY_SEPARATOR . 'ExcepcionesDominio.php';
require_once __DIR__ . DIRECTORY_SEPARATOR . 'Runtime.php';
require_once __DIR__ . DIRECTORY_SEPARATOR . 'EmpresasBackend.php';
require_once __DIR__ . DIRECTORY_SEPARATOR . 'SaldosBackend.php';
require_once __DIR__ . DIRECTORY_SEPARATOR . 'ArticulosBackend.php';

Runtime::loadEnvironment();
Runtime::corsHeaders();

$method = strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET'));
$requestPath = parse_url((string)($_SERVER['REQUEST_URI'] ?? '/'), PHP_URL_PATH);
$path = is_string($requestPath) ? rtrim($requestPath, '/') : '/';
$path = $path === '' ? '/' : $path;

if ($path === '/api/empresas' || str_starts_with($path, '/api/empresas/')) {
    $path = '/api/v1' . substr($path, 4);
} elseif ($path === '/api/articulos' || str_starts_with($path, '/api/articulos/')) {
    $path = '/api/v1' . substr($path, 4);
}

if ($method === 'OPTIONS') {
    Runtime::respond(204);
}
if ($method === 'GET' && $path === '/health') {
    Runtime::respond(200, ['status' => 'ok']);
}

$port = (int)($_SERVER['SERVER_PORT'] ?? 0);
$companyPort = (int)Runtime::environment('PUERTO_MS_EMPRESAS', '3000');
$balancePort = (int)Runtime::environment('PUERTO_MS_SALDOS', '8002');
$articlePort = (int)Runtime::environment('PUERTO_MS_ARTICULOS', '8003');

try {
    $query = $_GET;
    $maxBodyBytes = $method === 'POST' && $path === '/api/v1/saldos-iniciales'
        ? 7 * 1024 * 1024
        : 8192;
    $body = in_array($method, ['POST', 'PUT', 'PATCH'], true)
        ? Runtime::readJsonBody($maxBodyBytes)
        : [];
    $token = Runtime::bearerToken();

    if ($port === $companyPort) {
        $result = (new EmpresasBackend())->handle($method, $path, $query, $body, $token);
    } elseif ($port === $balancePort) {
        $result = (new SaldosBackend())->handle($method, $path, $body, $token);
    } elseif ($port === $articlePort) {
        $result = (new ArticulosBackend())->handle($method, $path, $query, $body, $token);
    } else {
        throw new ApiError('El puerto no está asociado a un servicio PHP de Empresas.', 404);
    }

    Runtime::respond(
        $result['status'],
        $result['body'] ?? null,
        $result['headers'] ?? []
    );
} catch (ApiError $error) {
    $payload = ['error' => $error->getMessage()];
    if ($port === $companyPort) {
        $payload['message'] = $error->getMessage();
    }
    if ($error->details !== []) {
        $payload['detalles'] = $error->details;
    }
    Runtime::respond($error->httpStatus, $payload);
} catch (Throwable $error) {
    error_log('[Empresas PHP] ' . get_class($error) . ': ' . $error->getMessage());
    $message = 'Error interno del servidor.';
    $payload = ['error' => $message];
    if ($port === $companyPort) {
        $payload['message'] = $message;
    }
    Runtime::respond(500, $payload);
}
