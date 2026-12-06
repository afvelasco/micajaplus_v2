<?php
declare(strict_types=1);

$path = parse_url((string)($_SERVER['REQUEST_URI'] ?? '/'), PHP_URL_PATH);
$prefix = '/ventas/Frontend/';

if (is_string($path) && str_starts_with($path, $prefix)) {
    $frontend = realpath(__DIR__ . DIRECTORY_SEPARATOR . '..' . DIRECTORY_SEPARATOR . 'Frontend');
    $requested = rawurldecode(substr($path, strlen($prefix)));
    $file = $frontend === false
        ? false
        : realpath($frontend . DIRECTORY_SEPARATOR . str_replace('/', DIRECTORY_SEPARATOR, $requested));

    if ($frontend === false || $file === false || !is_file($file)
        || !str_starts_with($file, $frontend . DIRECTORY_SEPARATOR)
        || !in_array(strtolower(pathinfo($file, PATHINFO_EXTENSION)), ['html', 'js', 'css', 'png', 'svg', 'webp', 'jpg', 'jpeg'], true)) {
        http_response_code(404);
        exit;
    }

    $types = [
        'css' => 'text/css; charset=utf-8',
        'html' => 'text/html; charset=utf-8',
        'js' => 'text/javascript; charset=utf-8',
        'jpeg' => 'image/jpeg',
        'jpg' => 'image/jpeg',
        'png' => 'image/png',
        'svg' => 'image/svg+xml',
        'webp' => 'image/webp',
    ];
    header('Content-Type: ' . $types[strtolower(pathinfo($file, PATHINFO_EXTENSION))]);
    readfile($file);
    return;
}

$handled = require __DIR__ . DIRECTORY_SEPARATOR . '..' . DIRECTORY_SEPARATOR . '..'
    . DIRECTORY_SEPARATOR . 'empresas' . DIRECTORY_SEPARATOR . 'backend'
    . DIRECTORY_SEPARATOR . 'php' . DIRECTORY_SEPARATOR . 'entrada_web.php';
if ($handled === false) {
    return false;
}
