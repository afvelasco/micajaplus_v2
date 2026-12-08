<?php
declare(strict_types=1);

final class Runtime
{
    private static ?PDO $connection = null;
    private static bool $environmentLoaded = false;

    public static function loadEnvironment(): void
    {
        if (self::$environmentLoaded) {
            return;
        }

        $environmentPaths = [
            dirname(__DIR__) . DIRECTORY_SEPARATOR . '.env',
            dirname(__DIR__, 2) . DIRECTORY_SEPARATOR . '.env',
            dirname(__DIR__, 3) . DIRECTORY_SEPARATOR . '.env',
        ];
        $environmentPath = '';
        foreach ($environmentPaths as $candidate) {
            if (is_file($candidate)) {
                $environmentPath = $candidate;
                break;
            }
        }
        if ($environmentPath !== '') {
            $lines = file($environmentPath, FILE_IGNORE_NEW_LINES);
            if ($lines === false) {
                throw new RuntimeException('No se pudo leer la configuración del backend.');
            }

            foreach ($lines as $line) {
                $line = trim($line);
                if ($line === '' || str_starts_with($line, '#')) {
                    continue;
                }
                if (str_starts_with($line, 'export ')) {
                    $line = substr($line, 7);
                }
                $separator = strpos($line, '=');
                if ($separator === false) {
                    continue;
                }

                $name = trim(substr($line, 0, $separator));
                $value = trim(substr($line, $separator + 1));
                if ($name === '' || !preg_match('/^[A-Za-z_][A-Za-z0-9_]*$/', $name)) {
                    continue;
                }
                if (strlen($value) >= 2) {
                    $first = $value[0];
                    $last = $value[strlen($value) - 1];
                    if (($first === '"' && $last === '"') || ($first === "'" && $last === "'")) {
                        $value = substr($value, 1, -1);
                    }
                }

                putenv($name . '=' . $value);
                $_ENV[$name] = $value;
            }
        }

        self::$environmentLoaded = true;
    }

    public static function environment(string $name, string $default = ''): string
    {
        $value = getenv($name);
        return $value === false ? $default : $value;
    }

    public static function database(): PDO
    {
        if (self::$connection instanceof PDO) {
            return self::$connection;
        }

        $required = ['DB_HOST', 'DB_PORT', 'DB_USER', 'DB_PASSWORD', 'DB_NAME'];
        $missing = [];
        foreach ($required as $name) {
            if (getenv($name) === false) {
                $missing[] = $name;
            }
        }
        if ($missing !== []) {
            throw new RuntimeException(
                'Faltan variables de base de datos en el archivo .env: ' . implode(', ', $missing)
            );
        }

        $host = trim(self::environment('DB_HOST'));
        $port = trim(self::environment('DB_PORT', '3306'));
        $database = trim(self::environment('DB_NAME'));
        $dsn = "mysql:host={$host};port={$port};dbname={$database};charset=utf8mb4";
        self::$connection = new PDO(
            $dsn,
            trim(self::environment('DB_USER')),
            self::environment('DB_PASSWORD'),
            [
                PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
                PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
                PDO::ATTR_EMULATE_PREPARES => false,
                PDO::ATTR_TIMEOUT => 15,
            ]
        );
        self::$connection->exec('SET NAMES utf8mb4 COLLATE utf8mb4_spanish_ci');
        return self::$connection;
    }

    public static function corsHeaders(): void
    {
        header('Access-Control-Allow-Origin: *');
        header('Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE, OPTIONS');
        header('Access-Control-Allow-Headers: Content-Type, Authorization, X-Company-NIT, Empresa-NIT');
        header('Access-Control-Expose-Headers: Location');
    }

    public static function respond(int $status, mixed $payload = null, array $headers = []): never
    {
        http_response_code($status);
        self::corsHeaders();
        foreach ($headers as $name => $value) {
            header($name . ': ' . $value);
        }

        if ($status === 204 || $payload === null) {
            exit;
        }

        header('Content-Type: application/json; charset=utf-8');
        $json = json_encode(
            $payload,
            JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_INVALID_UTF8_SUBSTITUTE
        );
        if ($json === false) {
            http_response_code(500);
            echo '{"error":"No fue posible serializar la respuesta."}';
            exit;
        }
        header('Content-Length: ' . strlen($json));
        echo $json;
        exit;
    }

    public static function readJsonBody(int $maxBytes = 8192): array
    {
        $contentLength = (int)($_SERVER['CONTENT_LENGTH'] ?? 0);
        if ($maxBytes < 1 || $contentLength < 0 || $contentLength > $maxBytes) {
            throw new ApiError('El cuerpo de la petición excede el máximo permitido.', 413);
        }

        $raw = file_get_contents('php://input', false, null, 0, $maxBytes + 1);
        if ($raw === false) {
            throw new ApiError('No fue posible leer el cuerpo de la petición.');
        }
        if (strlen($raw) > $maxBytes) {
            throw new ApiError('El cuerpo de la petición excede el máximo permitido.', 413);
        }
        if (trim($raw) === '') {
            return [];
        }

        try {
            $decoded = json_decode($raw, false, 512, JSON_THROW_ON_ERROR);
        } catch (JsonException) {
            throw new ApiError('Formato JSON mal formado en la petición.');
        }
        if (!$decoded instanceof stdClass) {
            throw new ApiError('El cuerpo JSON debe ser un objeto estructurado.');
        }
        return self::toArray($decoded);
    }

    public static function bearerToken(): string
    {
        $authorization = trim(
            (string)($_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '')
        );
        if (preg_match('/^Bearer\s+(.+)$/i', $authorization, $matches)) {
            return trim($matches[1]);
        }
        return $authorization;
    }

    public static function companyHeader(): string
    {
        return trim((string)(
            $_SERVER['HTTP_X_COMPANY_NIT']
            ?? $_SERVER['HTTP_EMPRESA_NIT']
            ?? ''
        ));
    }

    public static function requireCompany(string $token, string $nit, string $module): array
    {
        $nit = trim($nit);
        if ($nit === '') {
            throw new ApiError(
                'Acceso bloqueado: debe seleccionar una empresa activa antes de operar.',
                400
            );
        }
        $headerNit = self::companyHeader();
        if ($headerNit !== '' && $headerNit !== $nit) {
            throw new ApiError(
                'El NIT del encabezado debe coincidir con el NIT solicitado.',
                403
            );
        }
        if (trim($module) === '') {
            throw new ApiError('El módulo de autorización es obligatorio.');
        }
        return self::authorize($token, trim($module), $nit);
    }

    public static function authorize(string $token, string $module, string $nit = ''): array
    {
        $token = trim($token);
        if ($token === '') {
            throw new ApiError('Token de autorización ausente en la petición.', 401);
        }

        $baseUrl = rtrim(self::environment('URL_BASE_AGW_USUARIOS', 'http://127.0.0.1:8000'), '/');
        $url = str_ends_with($baseUrl, '/agw/verificar-acceso')
            ? $baseUrl
            : $baseUrl . '/agw/verificar-acceso';
        $result = self::httpJson(
            $url,
            'POST',
            $token,
            $nit,
            ['token' => $token, 'modulo' => $module, 'nit' => $nit]
        );

        if (($result['status'] ?? 0) < 200 || ($result['status'] ?? 0) >= 300) {
            $body = $result['body'];
            $status = (int)($body['codigo'] ?? $result['status']);
            $message = (string)($body['error'] ?? 'No fue posible validar la identidad en el AGW.');
            throw new ApiError($message, self::validHttpStatus($status));
        }

        $body = $result['body'];
        if (($body['ok'] ?? false) !== true) {
            $status = (int)($body['codigo'] ?? 401);
            $message = (string)($body['error'] ?? 'No fue posible validar la identidad en el AGW.');
            throw new ApiError($message, self::validHttpStatus($status));
        }
        return $body;
    }

    public static function requestCompanyApi(
        string $path,
        string $method,
        string $token,
        string $nit,
        ?array $payload = null
    ): array {
        $baseUrl = rtrim(self::environment('URL_BASE_MS_EMPRESAS', 'http://127.0.0.1:3000'), '/');
        $result = self::httpJson(
            $baseUrl . $path,
            $method,
            $token,
            $nit,
            $payload
        );
        if ($result['status'] < 200 || $result['status'] >= 300) {
            $body = $result['body'];
            throw new ApiError(
                (string)($body['error'] ?? 'Error de comunicación con el servicio de empresas.'),
                self::validHttpStatus((int)$result['status'])
            );
        }
        return $result['body'];
    }

    public static function requestAgwApi(string $path, string $token, array $payload): array
    {
        $baseUrl = rtrim(self::environment('URL_BASE_AGW_USUARIOS', 'http://127.0.0.1:8000'), '/');
        $result = self::httpJson(
            $baseUrl . $path,
            'POST',
            $token,
            '',
            $payload
        );
        if ($result['status'] < 200 || $result['status'] >= 300 || ($result['body']['ok'] ?? true) !== true) {
            $message = (string)($result['body']['error'] ?? 'El AGW no pudo completar la vinculación del usuario.');
            $status = (int)($result['body']['codigo'] ?? $result['status']);
            throw new ApiError($message, self::validHttpStatus($status));
        }
        return ['status' => $result['status'], 'body' => $result['body']];
    }

    private static function toArray(stdClass $object): array
    {
        $result = [];
        foreach (get_object_vars($object) as $key => $value) {
            if ($value instanceof stdClass) {
                $result[$key] = self::toArray($value);
            } elseif (is_array($value)) {
                $result[$key] = array_map(
                    static fn(mixed $item): mixed => $item instanceof stdClass
                        ? self::toArray($item)
                        : (is_array($item) ? self::toArrayList($item) : $item),
                    $value
                );
            } else {
                $result[$key] = $value;
            }
        }
        return $result;
    }

    private static function toArrayList(array $items): array
    {
        foreach ($items as $key => $value) {
            if ($value instanceof stdClass) {
                $items[$key] = self::toArray($value);
            } elseif (is_array($value)) {
                $items[$key] = self::toArrayList($value);
            }
        }
        return $items;
    }


    private static function httpJson(
        string $url,
        string $method,
        string $token,
        string $nit,
        ?array $payload
    ): array {
        $curl = curl_init($url);

        if ($curl === false) {
            throw new ApiError('No fue posible iniciar la comunicación HTTP.', 502);
        }


        $headers = [
            'Content-Type: application/json; charset=utf-8',
            'Authorization: Bearer ' . $token,
        ];

        if ($nit !== '') {
            $headers[] = 'X-Company-NIT: ' . $nit;
        }

        $options = [
            CURLOPT_CUSTOMREQUEST => $method,
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_HTTPHEADER => $headers,
            CURLOPT_CONNECTTIMEOUT => 3,
            CURLOPT_TIMEOUT => 5,
        ];
        if ($payload !== null) {
            $json = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR);
            $options[CURLOPT_POSTFIELDS] = $json;
        }
        curl_setopt_array($curl, $options);
        $rawResponse = curl_exec($curl);
        $curlError = curl_errno($curl);
        $status = (int)curl_getinfo($curl, CURLINFO_RESPONSE_CODE);
        curl_close($curl);

        if ($rawResponse === false || $curlError !== 0) {
            throw new ApiError('El servicio requerido no está disponible.', 502);
        }
        if (trim($rawResponse) === '') {
            $decoded = [];
        } else {
            try {
                $decoded = json_decode($rawResponse, true, 512, JSON_THROW_ON_ERROR);
            } catch (JsonException) {
                $decoded = ['error' => $rawResponse];
            }
        }
        if (!is_array($decoded)) {
            throw new ApiError('El servicio remoto devolvió una respuesta no válida.', 502);
        }
        return ['status' => $status, 'body' => $decoded];
    }

    private static function validHttpStatus(int $status): int
    {
        return $status >= 400 && $status <= 599 ? $status : 502;
    }
}