<?php
declare(strict_types=1);

final class ArticulosBackend
{
    public function handle(string $method, string $path, array $query, array $body, string $token): array
    {
        if ($method === 'GET' && $path === '/api/v1/articulos') {
            $nit = Runtime::companyHeader();
            $this->authorize($token, $nit);
            return [
                'status' => 200,
                'body' => $this->list(
                    $nit,
                    trim((string)($query['busqueda'] ?? '')),
                    trim((string)($query['tipo'] ?? 'Todos')),
                    trim((string)($query['estado'] ?? 'Todos'))
                ),
            ];
        }

        if ($method === 'POST' && $path === '/api/v1/articulos') {
            $nit = Runtime::companyHeader() ?: trim((string)($body['nit'] ?? ''));
            $actor = $this->authorize($token, $nit);
            $article = $this->validatedArticle($nit, $body, $actor);
            $this->validateSubaccount($article['subcuenta']);
            if ($this->find($nit, $article['codigo']) !== null) {
                throw new ApiError("Ya existe un artículo con el código '{$article['codigo']}'.", 409);
            }

            $pdo = Runtime::database();
            try {
                $statement = $pdo->prepare(
                    'INSERT INTO venta_producto_servicio
                    (nit, codigo_item, nombre_pro_ser, descripcion_pro_ser, tipo, subcuenta,
                    precio_cuanto_costo, precio_venta, aplica_descuento, descuento, total,
                    estado, autorizado_por)
                    VALUES
                    (:nit, :codigo, :nombre, :descripcion, :tipo, :subcuenta, :costo, :precio,
                    :aplica_descuento, :porcentaje_descuento, :total, :estado, :autor)'
                );
                $statement->execute($this->insertParameters($nit, $article, $actor));
            } catch (PDOException $error) {
                if (($error->errorInfo[1] ?? null) === 1062) {
                    throw new ApiError(
                        "El código '{$article['codigo']}' ya está en uso. Los códigos deben ser únicos globalmente.",
                        409
                    );
                }
                throw $error;
            }
            $created = $this->find($nit, $article['codigo']);
            if ($created === null) {
                throw new RuntimeException('El producto creado no se pudo recuperar.');
            }
            return ['status' => 201, 'body' => $created];
        }

        if (preg_match('#^/api/v1/articulos/([^/]+)$#', $path, $match)) {
            $code = strtoupper(rawurldecode($match[1]));
            $nit = Runtime::companyHeader();
            $actor = $this->authorize($token, $nit);

            if ($method === 'GET') {
                $article = $this->find($nit, $code);
                if ($article === null) {
                    throw new ApiError("Artículo '{$code}' no encontrado.", 404);
                }
                return ['status' => 200, 'body' => $article];
            }

            if ($method === 'PUT') {
                $existing = $this->findRaw($nit, $code);
                if ($existing === null) {
                    throw new ApiError("Artículo '{$code}' no encontrado.", 404);
                }
                $article = $this->validatedArticle($nit, $body, $actor, $existing);
                $this->validateSubaccount($article['subcuenta']);
                $statement = Runtime::database()->prepare(
                    'UPDATE venta_producto_servicio
                    SET nombre_pro_ser = :nombre, descripcion_pro_ser = :descripcion, tipo = :tipo,
                    subcuenta = :subcuenta, precio_cuanto_costo = :costo, precio_venta = :precio,
                    aplica_descuento = :aplica_descuento, descuento = :porcentaje_descuento,
                    total = :total, estado = :estado, autorizado_por = :autor
                    WHERE nit = :nit AND codigo_item = :codigo'
                );
                $statement->execute($this->updateParameters($nit, $code, $article, $actor));
                $updated = $this->find($nit, $code);
                if ($updated === null) {
                    throw new ApiError("Artículo '{$code}' no encontrado.", 404);
                }
                return ['status' => 200, 'body' => $updated];
            }

            if ($method === 'DELETE') {
                $statement = Runtime::database()->prepare(
                    'DELETE FROM venta_producto_servicio WHERE nit = :nit AND codigo_item = :codigo'
                );
                $statement->execute(['nit' => $nit, 'codigo' => $code]);
                if ($statement->rowCount() === 0) {
                    throw new ApiError("Artículo '{$code}' no encontrado.", 404);
                }
                return [
                    'status' => 200,
                    'body' => ['mensaje' => "Artículo '{$code}' eliminado correctamente."],
                ];
            }
        }

        throw new ApiError('Ruta de artículos no encontrada.', 404);
    }

    private function authorize(string $token, string $nit): string
    {
        $session = Runtime::requireCompany($token, $nit, 'empresas');
        return trim((string)(
            $session['id_usuario']
            ?? $session['autorizado_por']
            ?? 'sistema'
        )) ?: 'sistema';
    }

    private function list(string $nit, string $search, string $type, string $state): array
    {
        $where = ['nit = :nit'];
        $parameters = ['nit' => $nit];
        if ($search !== '') {
            $where[] = '(nombre_pro_ser LIKE :nombre OR codigo_item LIKE :codigo)';
            $pattern = '%' . $search . '%';
            $parameters['nombre'] = $pattern;
            $parameters['codigo'] = $pattern;
        }
        if ($type !== '' && $type !== 'Todos') {
            $where[] = 'tipo = :tipo';
            $parameters['tipo'] = strtoupper($type);
        }
        if ($state !== '' && $state !== 'Todos') {
            $where[] = 'estado = :estado';
            $parameters['estado'] = strtoupper($state);
        }
        $statement = Runtime::database()->prepare(
            'SELECT nit, codigo_item AS codigo, nombre_pro_ser AS nombre,
            descripcion_pro_ser AS descripcion, tipo, subcuenta,
            precio_cuanto_costo AS costo, precio_venta AS precio, aplica_descuento,
            descuento AS porcentaje_descuento, total, estado, autorizado_por
            FROM venta_producto_servicio WHERE ' . implode(' AND ', $where) . ' ORDER BY codigo_item DESC'
        );
        $statement->execute($parameters);
        $articles = [];
        foreach ($statement->fetchAll() as $row) {
            $articles[] = $this->serializeRow($row);
        }
        return $articles;
    }

    private function find(string $nit, string $code): ?array
    {
        $row = $this->findRaw($nit, $code);
        return $row === null ? null : $this->serializeRow($row);
    }

    private function findRaw(string $nit, string $code): ?array
    {
        $statement = Runtime::database()->prepare(
            'SELECT nit, codigo_item AS codigo, nombre_pro_ser AS nombre,
            descripcion_pro_ser AS descripcion, tipo, subcuenta,
            precio_cuanto_costo AS costo, precio_venta AS precio, aplica_descuento,
            descuento AS porcentaje_descuento, total, estado, autorizado_por
            FROM venta_producto_servicio
            WHERE nit = :nit AND codigo_item = :codigo LIMIT 1'
        );
        $statement->execute(['nit' => $nit, 'codigo' => strtoupper(trim($code))]);
        $row = $statement->fetch();
        if ($row === false) {
            return null;
        }
        $row['tipo'] = ucfirst(strtolower((string)$row['tipo']));
        $row['estado'] = ucfirst(strtolower((string)($row['estado'] ?: 'ACTIVO')));
        return $row;
    }

    private function validateSubaccount(string $subaccount): void
    {
        if ($subaccount === '') {
            return;
        }
        $statement = Runtime::database()->prepare(
            "SELECT 1 FROM puc WHERE subcuenta = :subcuenta AND estado = 'ACTIVO' LIMIT 1"
        );
        $statement->execute(['subcuenta' => $subaccount]);
        if ($statement->fetchColumn() === false) {
            throw new ApiError("La subcuenta PUC '{$subaccount}' no existe o está inactiva.");
        }
    }

    private function validatedArticle(
        string $nit,
        array $input,
        string $actor,
        ?array $existing = null
    ): array {
        if (!preg_match('/^[0-9]{1,11}$/', $nit)) {
            throw new ApiError('El NIT debe contener solo dígitos.');
        }
        $code = strtoupper(trim((string)($existing['codigo'] ?? $input['codigo'] ?? '')));
        $name = trim((string)($this->inputValue($input, ['nombre'], $existing['nombre'] ?? '') ?? ''));
        $type = trim((string)($this->inputValue($input, ['tipo'], $existing['tipo'] ?? '') ?? ''));
        $description = trim((string)($this->inputValue(
            $input,
            ['descripcion'],
            $existing['descripcion'] ?? ''
        ) ?? ''));
        $subaccount = trim((string)($this->inputValue(
            $input,
            ['subcuenta'],
            $existing['subcuenta'] ?? ''
        ) ?? ''));
        $stateValue = $this->inputValue($input, ['estado'], $existing['estado'] ?? 'Activo');
        $state = trim((string)($stateValue ?: 'Activo'));
        if ($code === '' || strlen($code) > 9) {
            throw new ApiError("El campo 'codigo' es obligatorio y no debe exceder 9 caracteres.");
        }
        if ($name === '' || $this->textLength($name) > 150) {
            throw new ApiError("El campo 'nombre' es obligatorio y no debe exceder 150 caracteres.");
        }
        if (!in_array($type, ['Producto', 'Servicio'], true)) {
            throw new ApiError("El tipo debe ser 'Producto' o 'Servicio'.");
        }
        if (!in_array($state, ['Activo', 'Inactivo'], true)) {
            throw new ApiError("El estado debe ser 'Activo' o 'Inactivo'.");
        }
        if ($subaccount !== '' && !preg_match('/^[0-9]{6}$/', $subaccount)) {
            throw new ApiError('La subcuenta debe contener exactamente 6 dígitos.');
        }

        $discountFlag = $this->inputValue(
            $input,
            ['aplica_descuento', 'aplicaDescuento'],
            $existing['aplica_descuento'] ?? false
        );
        $appliesDiscount = $this->booleanValue($discountFlag);
        $discount = $this->inputValue(
            $input,
            ['porcentaje_descuento', 'descuento'],
            $existing['porcentaje_descuento'] ?? 0
        );
        $discountCents = $appliesDiscount ? $this->articleCents($discount, 'porcentaje_descuento') : 0;
        if ($discountCents > 10000) {
            throw new ApiError("El campo 'porcentaje_descuento' no puede ser mayor que 100.");
        }
        $cost = $this->articleCents(
            $this->inputValue($input, ['costo'], $existing['costo'] ?? 0),
            'costo',
            9999999999
        );
        $price = $this->articleCents(
            $this->inputValue($input, ['precio'], $existing['precio'] ?? 0),
            'precio',
            999999999999
        );
        $total = $appliesDiscount
            ? intdiv(($price * (10000 - $discountCents)) + 5000, 10000)
            : $price;

        return [
            'codigo' => $code,
            'nombre' => $name,
            'descripcion' => $description,
            'tipo' => $type,
            'subcuenta' => $subaccount,
            'costo_cents' => $cost,
            'precio_cents' => $price,
            'aplica_descuento' => $appliesDiscount,
            'porcentaje_descuento_cents' => $discountCents,
            'total_cents' => $total,
            'estado' => $state,
        ];
    }

    private function articleCents(
        mixed $value,
        string $field,
        int $maxCents = 999999999999999
    ): int
    {
        if (is_bool($value) || is_array($value) || is_object($value) || $value === null) {
            throw new ApiError("El campo '{$field}' debe ser un número válido.");
        }
        $text = str_replace(['$', ' '], '', trim((string)$value));
        if (str_contains($text, ',') && str_contains($text, '.')) {
            $text = str_replace('.', '', $text);
            $text = str_replace(',', '.', $text);
        } elseif (str_contains($text, ',')) {
            $text = str_replace(',', '.', $text);
        } elseif (preg_match('/^\d{1,3}(?:\.\d{3})+$/', $text)) {
            $text = str_replace('.', '', $text);
        }
        if (!preg_match('/^\+?\d+(?:\.\d+)?$/', $text)) {
            throw new ApiError("El campo '{$field}' debe ser un número válido.");
        }
        $text = ltrim($text, '+');
        [$whole, $fraction] = array_pad(explode('.', $text, 2), 2, '');
        if (strlen($whole) > 13) {
            throw new ApiError("El campo '{$field}' no puede ser mayor que 9999999999999.99.");
        }
        $fraction = str_pad($fraction, 3, '0');
        $cents = (int)($fraction[0] . $fraction[1]);
        if ((int)$fraction[2] >= 5) {
            $cents++;
        }
        $amount = (int)$whole * 100 + $cents;
        if ($cents >= 100) {
            $amount = ((int)$whole + 1) * 100;
        }
        if ($amount > 999999999999999) {
            throw new ApiError("El campo '{$field}' no puede ser mayor que 9999999999999.99.");
        }
        if ($amount > $maxCents) {
            throw new ApiError(
                "El campo '{$field}' no puede ser mayor que {$this->centsToDecimal($maxCents)}."
            );
        }
        return $amount;
    }

    private function booleanValue(mixed $value): bool
    {
        if (is_bool($value)) {
            return $value;
        }
        if (is_int($value) && ($value === 0 || $value === 1)) {
            return $value === 1;
        }
        if (is_string($value)) {
            return match (strtolower(trim($value))) {
                'true', '1', 'si', 'sí' => true,
                'false', '0', 'no', '' => false,
                default => throw new ApiError("El campo 'aplica_descuento' debe ser booleano."),
            };
        }
        throw new ApiError("El campo 'aplica_descuento' debe ser booleano.");
    }

    private function insertParameters(string $nit, array $article, string $actor): array
    {
        return [
            'nit' => $nit,
            'codigo' => $article['codigo'],
            'nombre' => $article['nombre'],
            'descripcion' => $article['descripcion'],
            'tipo' => strtoupper($article['tipo']),
            'subcuenta' => $article['subcuenta'] !== '' ? $article['subcuenta'] : null,
            'costo' => $this->centsToDecimal($article['costo_cents']),
            'precio' => $this->centsToDecimal($article['precio_cents']),
            'aplica_descuento' => $article['aplica_descuento'] ? 1 : 0,
            'porcentaje_descuento' => $this->centsToDecimal($article['porcentaje_descuento_cents']),
            'total' => $this->centsToDecimal($article['total_cents']),
            'estado' => strtoupper($article['estado']),
            'autor' => $this->truncate($actor, 100),
        ];
    }

    private function updateParameters(string $nit, string $code, array $article, string $actor): array
    {
        $parameters = $this->insertParameters($nit, $article, $actor);
        unset($parameters['codigo']);
        $parameters['codigo'] = $code;
        return $parameters;
    }

    private function serializeRow(array $row): array
    {
        $price = $this->decimalCents($row['precio']);
        $discount = $this->decimalCents($row['porcentaje_descuento'] ?? 0);
        $appliesDiscount = (bool)$row['aplica_descuento'];
        $computedTotal = $appliesDiscount
            ? intdiv(($price * (10000 - $discount)) + 5000, 10000)
            : $price;
        $total = $row['total'] === null ? $computedTotal : $this->decimalCents($row['total']);
        $code = (string)$row['codigo'];
        return [
            'id_articulo' => $code,
            'id' => $code,
            'nit' => (string)$row['nit'],
            'codigo' => $code,
            'nombre' => (string)$row['nombre'],
            'descripcion' => (string)($row['descripcion'] ?? ''),
            'tipo' => ucfirst(strtolower((string)$row['tipo'])),
            'subcuenta' => (string)($row['subcuenta'] ?? ''),
            'costo' => $this->decimalCents($row['costo']) / 100,
            'precio' => $price / 100,
            'aplica_descuento' => $appliesDiscount,
            'aplicaDescuento' => $appliesDiscount,
            'porcentaje_descuento' => $discount / 100,
            'descuento' => $discount / 100,
            'total' => $total / 100,
            'estado' => ucfirst(strtolower((string)($row['estado'] ?? 'ACTIVO'))),
            'autorizado_por' => (string)($row['autorizado_por'] ?: 'sistema'),
        ];
    }

    private function decimalCents(mixed $value): int
    {
        $text = trim((string)$value);
        if (!preg_match('/^(-?)(\d+)(?:\.(\d{1,4}))?$/', $text, $match)) {
            throw new RuntimeException('La base de datos contiene un valor monetario inválido.');
        }
        $fraction = str_pad($match[3] ?? '', 3, '0');
        $cents = ((int)$match[2] * 100) + (int)substr($fraction, 0, 2);
        if ((int)$fraction[2] >= 5) {
            $cents++;
        }
        return ($match[1] ?? '') === '-' ? -$cents : $cents;
    }

    private function inputValue(array $input, array $keys, mixed $default): mixed
    {
        foreach ($keys as $key) {
            if (array_key_exists($key, $input)) {
                return $input[$key];
            }
        }
        return $default;
    }

    private function centsToDecimal(int $cents): string
    {
        $whole = intdiv($cents, 100);
        $fraction = $cents % 100;
        return $whole . '.' . str_pad((string)$fraction, 2, '0', STR_PAD_LEFT);
    }

    private function textLength(string $value): int
    {
        preg_match_all('/./us', $value, $matches);
        return count($matches[0]);
    }

    private function truncate(string $value, int $length): string
    {
        preg_match_all('/./us', $value, $matches);
        return implode('', array_slice($matches[0], 0, $length));
    }
}
