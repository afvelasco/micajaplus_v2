<?php
declare(strict_types=1);

final class SaldosBackend
{
    private const MAX_AMOUNT_CENTS = 999999999999;
    private const MAX_IMAGE_BYTES = 5242880;

    public function handle(string $method, string $path, array $body, string $token): array
    {
        if ($method === 'GET' && $path === '/api/v1/saldos-iniciales/subcuentas') {
            Runtime::authorize($token, 'empresas');
            $statement = Runtime::database()->query(
                "SELECT subcuenta, descrip_subc FROM puc WHERE estado = 'ACTIVO' ORDER BY subcuenta"
            );
            return ['status' => 200, 'body' => $statement->fetchAll()];
        }

        if ($method === 'GET' && preg_match('#^/api/v1/saldos-iniciales/empresa/([0-9]+)$#', $path, $match)) {
            $nit = $match[1];
            Runtime::requireCompany($token, $nit, 'empresas');
            $saldo = $this->saldoByNit($nit);
            if ($saldo === null) {
                throw new ApiError("No existen saldos iniciales activos registrados para el NIT {$nit}.", 404);
            }
            return ['status' => 200, 'body' => $this->publicSaldo($saldo)];
        }

        if ($method === 'POST' && $path === '/api/v1/saldos-iniciales') {
            $nit = trim((string)($body['nit'] ?? ''));
            $headerNit = Runtime::companyHeader();
            if ($headerNit !== '' && $headerNit !== $nit) {
                throw new ApiError('El NIT del encabezado debe coincidir con el NIT del saldo inicial.');
            }
            Runtime::requireCompany($token, $headerNit !== '' ? $headerNit : $nit, 'empresas');
            $saldo = $this->create($body, $token);
            return [
                'status' => 201,
                'body' => $saldo,
                'headers' => ['Location' => '/api/v1/saldos-iniciales/empresa/' . rawurlencode($saldo['nit'])],
            ];
        }

        if ($method === 'POST' && preg_match('#^/api/v1/saldos-iniciales/([^/]+)/consolidar$#', $path, $match)) {
            $id = rawurldecode($match[1]);
            Runtime::requireCompany($token, Runtime::companyHeader(), 'empresas');
            $saldo = $this->saldoById($id);
            $this->assertTenant($saldo, Runtime::companyHeader());
            return ['status' => 200, 'body' => $this->consolidate($saldo, $token)];
        }

        if ($method === 'PUT' && preg_match('#^/api/v1/saldos-iniciales/([^/]+)$#', $path, $match)) {
            $id = rawurldecode($match[1]);
            Runtime::requireCompany($token, Runtime::companyHeader(), 'empresas');
            $saldo = $this->saldoById($id);
            $this->assertTenant($saldo, Runtime::companyHeader());
            if (isset($body['nit']) && trim((string)$body['nit']) !== $saldo['nit']) {
                throw new ApiError('El saldo inicial no pertenece al NIT autorizado.', 403);
            }
            return ['status' => 200, 'body' => $this->update($saldo, $body, $token)];
        }

        if ($method === 'DELETE' && preg_match('#^/api/v1/saldos-iniciales/([^/]+)$#', $path, $match)) {
            $id = rawurldecode($match[1]);
            Runtime::requireCompany($token, Runtime::companyHeader(), 'empresas');
            $saldo = $this->saldoById($id);
            $this->assertTenant($saldo, Runtime::companyHeader());
            $this->deleteDraft($saldo, $token);
            return ['status' => 204, 'body' => null];
        }

        throw new ApiError("Endpoint '{$path}' no encontrado en MS-SALDOS-INICIALES.", 404);
    }

    private function create(array $input, string $token): array
    {
        $id = trim((string)($input['id_saldo_inicial'] ?? ''));
        $nit = trim((string)($input['nit'] ?? ''));
        $date = trim((string)($input['fecha_apertura'] ?? ''));
        if (!preg_match('/^[0-9]{1,11}$/', $nit)) {
            throw new ApiError('El NIT asociado al saldo inicial no es valido.');
        }

        $company = Runtime::requestCompanyApi(
            '/api/v1/empresas/' . rawurlencode($nit),
            'GET',
            $token,
            $nit
        );
        if ((int)($company['apertura_bloqueada'] ?? 0) === 1) {
            throw new ApiError(
                "La empresa con NIT {$nit} tiene la apertura contable bloqueada. No se permiten nuevos saldos iniciales.",
                423
            );
        }

        $pdo = Runtime::database();
        $existing = $pdo->prepare('SELECT 1 FROM saldos_iniciales WHERE id_saldo_inicial = :id LIMIT 1');
        $existing->execute(['id' => $id]);
        if ($existing->fetchColumn() !== false) {
            throw new ApiError("Ya existe un saldo inicial con identificador '{$id}'.", 409);
        }
        $active = $pdo->prepare(
            "SELECT 1 FROM saldos_iniciales WHERE nit = :nit AND estado = 'ACTIVO' LIMIT 1"
        );
        $active->execute(['nit' => $nit]);
        if ($active->fetchColumn() !== false) {
            throw new ApiError("Ya existe un saldo inicial activo para el NIT '{$nit}'.", 409);
        }

        $this->validateHeader($id, $nit, $date);
        $details = isset($input['detalles']) && is_array($input['detalles']) && $input['detalles'] !== []
            ? $this->validatedDetails($id, $input['detalles'])
            : [];
        $image = $this->validatedImage(
            $input['imagen_balance_general'] ?? null,
            $input['imagen_nombre'] ?? null
        );
        [$debits, $credits] = $this->totalsFromInput($input, $details);
        try {
            $pdo->beginTransaction();
            $statement = $pdo->prepare(
                'INSERT INTO saldos_iniciales
                (id_saldo_inicial, nit, fecha_apertura, total_debitos, total_creditos, estado,
                 imagen_balance_general, imagen_mime_type, imagen_nombre)
                VALUES (:id, :nit, :fecha, :debitos, :creditos, :estado, :imagen, :mime, :nombre)'
            );
            $statement->execute([
                'id' => $id,
                'nit' => $nit,
                'fecha' => $date,
                'debitos' => $this->centsToDecimal($debits),
                'creditos' => $this->centsToDecimal($credits),
                'estado' => 'ACTIVO',
                'imagen' => $image['data'],
                'mime' => $image['mime'],
                'nombre' => $image['name'],
            ]);
            if ($details !== []) {
                $this->insertDetails($pdo, $id, $details);
            }
            $pdo->commit();
        } catch (PDOException $error) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            if (($error->errorInfo[1] ?? null) === 1062) {
                throw new ApiError(
                    'Ya existe un saldo inicial con ese identificador o con un saldo activo para este NIT.',
                    409
                );
            }
            throw $error;
        } catch (Throwable $error) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            throw $error;
        }
        return $this->makeSaldo(
            $id,
            $nit,
            $date,
            'ACTIVO',
            $debits,
            $credits,
            $details,
            $image['mime'],
            $image['name']
        );
    }

    private function update(array $existing, array $input, string $token): array
    {
        $company = Runtime::requestCompanyApi(
            '/api/v1/empresas/' . rawurlencode($existing['nit']),
            'GET',
            $token,
            $existing['nit']
        );
        if ((int)($company['apertura_bloqueada'] ?? 0) === 1) {
            throw new ApiError(
                'No es posible modificar el borrador porque la apertura de la empresa ya fue bloqueada.',
                423
            );
        }

        $date = trim((string)($input['fecha_apertura'] ?? $existing['fecha_apertura']));
        $details = $this->validatedDetails($existing['id_saldo_inicial'], $input['detalles'] ?? []);
        $this->validateHeader($existing['id_saldo_inicial'], $existing['nit'], $date);
        [$debits, $credits] = $this->totals($details);
        $pdo = Runtime::database();
        try {
            $pdo->beginTransaction();
            $statement = $pdo->prepare(
                'UPDATE saldos_iniciales SET fecha_apertura = :fecha, total_debitos = :debitos,
                total_creditos = :creditos WHERE id_saldo_inicial = :id'
            );
            $statement->execute([
                'fecha' => $date,
                'debitos' => $this->centsToDecimal($debits),
                'creditos' => $this->centsToDecimal($credits),
                'id' => $existing['id_saldo_inicial'],
            ]);
            $delete = $pdo->prepare('DELETE FROM detalles_saldos_iniciales WHERE id_saldo_inicial = :id');
            $delete->execute(['id' => $existing['id_saldo_inicial']]);
            $this->insertDetails($pdo, $existing['id_saldo_inicial'], $details);
            $pdo->commit();
        } catch (Throwable $error) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            throw $error;
        }
        return $this->makeSaldo(
            $existing['id_saldo_inicial'],
            $existing['nit'],
            $date,
            $existing['estado'],
            $debits,
            $credits,
            $details
        );
    }

    private function consolidate(array $saldo, string $token): array
    {
        $company = Runtime::requestCompanyApi(
            '/api/v1/empresas/' . rawurlencode($saldo['nit']),
            'GET',
            $token,
            $saldo['nit']
        );
        if ((int)($company['apertura_bloqueada'] ?? 0) === 1) {
            throw new ApiError('La apertura contable ya fue consolidada y bloqueada previamente.', 423);
        }
        if ($saldo['total_debitos_cents'] !== $saldo['total_creditos_cents']) {
            throw new ApiError(
                'Descuadre contable detectado: la suma de debitos no coincide con la suma de creditos.',
                422,
                [
                    'total_debitos' => $saldo['total_debitos'],
                    'total_creditos' => $saldo['total_creditos'],
                    'diferencia_delta' => ($saldo['total_debitos_cents'] - $saldo['total_creditos_cents']) / 100,
                ]
            );
        }

        $pdo = Runtime::database();
        $pdo->beginTransaction();
        try {
            $lock = $pdo->prepare(
                'SELECT id_saldo_inicial FROM saldos_iniciales WHERE id_saldo_inicial = :id FOR UPDATE'
            );
            $lock->execute(['id' => $saldo['id_saldo_inicial']]);
            if ($lock->fetchColumn() === false) {
                throw new ApiError("El saldo inicial '{$saldo['id_saldo_inicial']}' ya no existe.", 404);
            }
            $update = $pdo->prepare(
                'UPDATE saldos_iniciales SET total_debitos = :debitos, total_creditos = :creditos
                WHERE id_saldo_inicial = :id'
            );
            $update->execute([
                'debitos' => $this->centsToDecimal($saldo['total_debitos_cents']),
                'creditos' => $this->centsToDecimal($saldo['total_creditos_cents']),
                'id' => $saldo['id_saldo_inicial'],
            ]);
            $pdo->commit();
        } catch (Throwable $error) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            throw $error;
        }

        $blocked = Runtime::requestCompanyApi(
            '/api/v1/empresas/' . rawurlencode($saldo['nit']) . '/bloqueo-apertura',
            'PATCH',
            $token,
            $saldo['nit'],
            ['apertura_bloqueada' => 1]
        );
        return [
            'id_saldo_inicial' => $saldo['id_saldo_inicial'],
            'nit' => $saldo['nit'],
            'total_debitos' => $saldo['total_debitos'],
            'total_creditos' => $saldo['total_creditos'],
            'apertura_bloqueada' => $blocked['apertura_bloqueada'] ?? 1,
            'mensaje' => 'Balance inicial cuadrado y consolidado con exito.',
        ];
    }

    private function deleteDraft(array $saldo, string $token): void
    {
        $company = Runtime::requestCompanyApi(
            '/api/v1/empresas/' . rawurlencode($saldo['nit']),
            'GET',
            $token,
            $saldo['nit']
        );
        if ((int)($company['apertura_bloqueada'] ?? 0) === 1) {
            throw new ApiError(
                'No se puede eliminar un saldo inicial cuya apertura contable ya esta bloqueada.',
                423
            );
        }
        $pdo = Runtime::database();
        try {
            $pdo->beginTransaction();
            $details = $pdo->prepare('DELETE FROM detalles_saldos_iniciales WHERE id_saldo_inicial = :id');
            $details->execute(['id' => $saldo['id_saldo_inicial']]);
            $header = $pdo->prepare('DELETE FROM saldos_iniciales WHERE id_saldo_inicial = :id');
            $header->execute(['id' => $saldo['id_saldo_inicial']]);
            if ($header->rowCount() === 0) {
                throw new ApiError("El saldo inicial '{$saldo['id_saldo_inicial']}' no existe.", 404);
            }
            $pdo->commit();
        } catch (Throwable $error) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            throw $error;
        }
    }

    private function saldoById(string $id): array
    {
        $statement = Runtime::database()->prepare(
            'SELECT id_saldo_inicial, nit, fecha_apertura, total_debitos, total_creditos, estado,
             imagen_mime_type, imagen_nombre,
             (imagen_balance_general IS NOT NULL AND OCTET_LENGTH(imagen_balance_general) > 0) AS imagen_disponible
            FROM saldos_iniciales WHERE id_saldo_inicial = :id LIMIT 1'
        );
        $statement->execute(['id' => $id]);
        $row = $statement->fetch();
        if ($row === false) {
            throw new ApiError("El saldo inicial '{$id}' no existe.", 404);
        }
        return $this->withDetails($row);
    }

    private function saldoByNit(string $nit): ?array
    {
        $statement = Runtime::database()->prepare(
            "SELECT id_saldo_inicial, nit, fecha_apertura, total_debitos, total_creditos, estado,
             imagen_mime_type, imagen_nombre,
             (imagen_balance_general IS NOT NULL AND OCTET_LENGTH(imagen_balance_general) > 0) AS imagen_disponible
            FROM saldos_iniciales WHERE nit = :nit AND estado = 'ACTIVO'
            ORDER BY fecha_apertura DESC LIMIT 1"
        );
        $statement->execute(['nit' => $nit]);
        $row = $statement->fetch();
        return $row === false ? null : $this->withDetails($row);
    }

    private function withDetails(array $row): array
    {
        $statement = Runtime::database()->prepare(
            'SELECT id_detalle, id_saldo_inicial, subcuenta, debito, credito
            FROM detalles_saldos_iniciales WHERE id_saldo_inicial = :id ORDER BY id_detalle ASC'
        );
        $statement->execute(['id' => $row['id_saldo_inicial']]);
        $details = [];
        $debits = 0;
        $credits = 0;
        foreach ($statement->fetchAll() as $detail) {
            $debit = $this->parseStoredCents($detail['debito']);
            $credit = $this->parseStoredCents($detail['credito']);
            $debits += $debit;
            $credits += $credit;
            $details[] = [
                'id_detalle' => (string)$detail['id_detalle'],
                'id_saldo_inicial' => (string)$detail['id_saldo_inicial'],
                'subcuenta' => (string)$detail['subcuenta'],
                'debito' => $debit / 100,
                'credito' => $credit / 100,
            ];
        }
        if ($details === []) {
            $debits = $this->parseStoredCents($row['total_debitos']);
            $credits = $this->parseStoredCents($row['total_creditos']);
        }
        return [
            'id_saldo_inicial' => (string)$row['id_saldo_inicial'],
            'nit' => (string)$row['nit'],
            'fecha_apertura' => (string)$row['fecha_apertura'],
            'total_debitos' => $debits / 100,
            'total_creditos' => $credits / 100,
            'total_debitos_cents' => $debits,
            'total_creditos_cents' => $credits,
            'estado' => (string)$row['estado'],
            'imagen_disponible' => (bool)($row['imagen_disponible'] ?? false),
            'imagen_mime_type' => $row['imagen_mime_type'] ?? null,
            'imagen_nombre' => $row['imagen_nombre'] ?? null,
            'detalles' => $details,
        ];
    }

    private function assertTenant(array $saldo, string $headerNit): void
    {
        if ($headerNit === '' || $headerNit !== $saldo['nit']) {
            throw new ApiError('El saldo inicial no pertenece al NIT autorizado.', 403);
        }
    }

    private function publicSaldo(array $saldo): array
    {
        unset($saldo['total_debitos_cents'], $saldo['total_creditos_cents']);
        return $saldo;
    }

    private function validatedDetails(string $saldoId, mixed $rawDetails): array
    {
        if (!is_array($rawDetails) || $rawDetails === []) {
            throw new ApiError('Debe proporcionar una lista no vacia de detalles contables.');
        }
        $details = [];
        $statement = Runtime::database()->prepare(
            "SELECT 1 FROM puc WHERE subcuenta = :subcuenta AND estado = 'ACTIVO' LIMIT 1"
        );
        foreach ($rawDetails as $item) {
            if (!is_array($item)) {
                throw new ApiError('Cada linea de detalle debe ser un objeto JSON valido.');
            }
            $detailId = trim((string)($item['id_detalle'] ?? ''));
            $subaccount = trim((string)($item['subcuenta'] ?? ''));
            if (strlen($detailId) < 1 || strlen($detailId) > 9) {
                throw new ApiError('id_detalle debe tener entre 1 y 9 caracteres.');
            }
            if (strlen($saldoId) < 1 || strlen($saldoId) > 9) {
                throw new ApiError('id_saldo_inicial debe tener entre 1 y 9 caracteres.');
            }
            if (!preg_match('/^[0-9]{6}$/', $subaccount)) {
                throw new ApiError('La subcuenta PUC debe ser numerica de exactamente 6 digitos.');
            }
            $debit = $this->parseCents($item['debito'] ?? 0, 'debito');
            $credit = $this->parseCents($item['credito'] ?? 0, 'credito');
            if ($debit < 0 || $credit < 0) {
                throw new ApiError('Los valores de debito y credito no pueden ser negativos.');
            }
            if ($debit === 0 && $credit === 0) {
                throw new ApiError('Cada linea contable debe tener un debito o un credito mayor a cero.');
            }
            if ($debit > 0 && $credit > 0) {
                throw new ApiError('Una linea contable no puede registrar debito y credito simultaneamente.');
            }
            $statement->execute(['subcuenta' => $subaccount]);
            if ($statement->fetchColumn() === false) {
                throw new ApiError(
                    "La subcuenta PUC '{$subaccount}' no existe o se encuentra INACTIVA."
                );
            }
            $details[] = [
                'id_detalle' => $detailId,
                'subcuenta' => $subaccount,
                'debito_cents' => $debit,
                'credito_cents' => $credit,
            ];
        }
        return $details;
    }

    private function validateHeader(string $id, string $nit, string $date): void
    {
        if (strlen($id) < 1 || strlen($id) > 9) {
            throw new ApiError('id_saldo_inicial debe tener entre 1 y 9 caracteres.');
        }
        if (!preg_match('/^[0-9]{1,11}$/', $nit)) {
            throw new ApiError('El NIT asociado al saldo inicial no es valido.');
        }
        $parsed = DateTimeImmutable::createFromFormat('!Y-m-d', $date);
        if ($parsed === false || $parsed->format('Y-m-d') !== $date) {
            throw new ApiError('La fecha de apertura debe ser valida y usar el formato YYYY-MM-DD.');
        }
    }

    private function insertDetails(PDO $pdo, string $id, array $details): void
    {
        $statement = $pdo->prepare(
            'INSERT INTO detalles_saldos_iniciales
            (id_detalle, id_saldo_inicial, subcuenta, debito, credito)
            VALUES (:id_detalle, :id_saldo_inicial, :subcuenta, :debito, :credito)'
        );
        foreach ($details as $detail) {
            $statement->execute([
                'id_detalle' => $detail['id_detalle'],
                'id_saldo_inicial' => $id,
                'subcuenta' => $detail['subcuenta'],
                'debito' => $this->centsToDecimal($detail['debito_cents']),
                'credito' => $this->centsToDecimal($detail['credito_cents']),
            ]);
        }
    }

    private function totals(array $details): array
    {
        $debits = 0;
        $credits = 0;
        foreach ($details as $detail) {
            $debits += $detail['debito_cents'];
            $credits += $detail['credito_cents'];
        }
        if ($debits > self::MAX_AMOUNT_CENTS || $credits > self::MAX_AMOUNT_CENTS) {
            throw new ApiError('El total del saldo supera el máximo permitido por la base de datos.');
        }
        return [$debits, $credits];
    }

    private function makeSaldo(
        string $id,
        string $nit,
        string $date,
        string $state,
        int $debits,
        int $credits,
        array $details,
        ?string $imageMime = null,
        ?string $imageName = null
    ): array {
        return [
            'id_saldo_inicial' => $id,
            'nit' => $nit,
            'fecha_apertura' => $date,
            'total_debitos' => $debits / 100,
            'total_creditos' => $credits / 100,
            'estado' => $state,
            'imagen_disponible' => $imageMime !== null,
            'imagen_mime_type' => $imageMime,
            'imagen_nombre' => $imageName,
            'detalles' => array_map(fn(array $detail): array => [
                'id_detalle' => $detail['id_detalle'],
                'id_saldo_inicial' => $id,
                'subcuenta' => $detail['subcuenta'],
                'debito' => $detail['debito_cents'] / 100,
                'credito' => $detail['credito_cents'] / 100,
            ], $details),
        ];
    }

    private function validatedImage(mixed $dataUrl, mixed $rawName): array
    {
        if ($dataUrl === null || $dataUrl === '') {
            return ['data' => null, 'mime' => null, 'name' => null];
        }
        if (!is_string($dataUrl)
            || !preg_match('#^data:(image/(?:png|jpeg|webp));base64,([A-Za-z0-9+/]*={0,2})$#D', $dataUrl, $match)) {
            throw new ApiError('La imagen debe ser PNG, JPG o WEBP y estar codificada correctamente.');
        }
        $imageData = base64_decode($match[2], true);
        if ($imageData === false || $imageData === '' || strlen($imageData) > self::MAX_IMAGE_BYTES) {
            throw new ApiError('La imagen del balance debe pesar más de 0 y máximo 5 MB.');
        }
        $imageInfo = getimagesizefromstring($imageData);
        if ($imageInfo === false || ($imageInfo['mime'] ?? '') !== $match[1]) {
            throw new ApiError('El contenido del archivo no coincide con el tipo de imagen indicado.');
        }
        $name = is_string($rawName) ? basename(str_replace('\\', '/', trim($rawName))) : '';
        $name = preg_replace('/[\x00-\x1f\x7f]/', '', $name) ?? '';
        if (strlen($name) > 255) {
            $name = substr($name, -255);
        }
        return [
            'data' => $imageData,
            'mime' => $match[1],
            'name' => $name !== '' ? $name : null,
        ];
    }

    private function totalsFromInput(array $input, array $details): array
    {
        if ($details !== []) {
            return $this->totals($details);
        }
        if (!array_key_exists('total_debitos', $input) || !array_key_exists('total_creditos', $input)) {
            throw new ApiError('Debe ingresar el total de débitos y el total de créditos.');
        }
        $debits = $this->parseCents($input['total_debitos'], 'total_debitos');
        $credits = $this->parseCents($input['total_creditos'], 'total_creditos');
        if ($debits < 0 || $credits < 0) {
            throw new ApiError('Los totales de débitos y créditos no pueden ser negativos.');
        }
        if ($debits !== $credits) {
            throw new ApiError(
                'El balance debe cuadrar: el total de débitos debe ser igual al total de créditos.',
                422
            );
        }
        return [$debits, $credits];
    }

    private function parseCents(mixed $value, string $field): int
    {
        if (is_bool($value) || is_array($value) || is_object($value) || $value === null) {
            throw new ApiError("Los valores de {$field} deben ser numericos validos.");
        }
        $text = trim((string)$value);
        if (!preg_match('/^[+-]?\d+(?:\.\d+)?$/', $text)) {
            throw new ApiError("Los valores de {$field} deben ser numericos validos.");
        }
        $negative = str_starts_with($text, '-');
        $text = ltrim($text, '+-');
        [$whole, $fraction] = array_pad(explode('.', $text, 2), 2, '');
        if (strlen($whole) > 10) {
            throw new ApiError("El valor de {$field} supera el máximo permitido.");
        }
        $fraction = str_pad($fraction, 3, '0');
        $cents = ((int)($fraction[0] . $fraction[1]));
        if ((int)$fraction[2] >= 5) {
            $cents++;
        }
        $amount = ((int)$whole * 100) + $cents;
        if ($cents >= 100) {
            $amount = ((int)$whole + 1) * 100;
        }
        if ($amount > self::MAX_AMOUNT_CENTS) {
            throw new ApiError("El valor de {$field} supera el máximo permitido.");
        }
        return $negative ? -$amount : $amount;
    }

    private function parseStoredCents(mixed $value): int
    {
        $text = trim((string)$value);
        if (!preg_match('/^(-?)(\d+)(?:\.(\d{1,2}))?$/', $text, $match)) {
            throw new RuntimeException('La base de datos contiene un valor monetario inválido.');
        }
        $fraction = str_pad($match[3] ?? '', 2, '0');
        $cents = ((int)$match[2] * 100) + (int)$fraction;
        return ($match[1] ?? '') === '-' ? -$cents : $cents;
    }

    private function centsToDecimal(int $cents): string
    {
        $absolute = abs($cents);
        return ($cents < 0 ? '-' : '')
            . intdiv($absolute, 100)
            . '.'
            . str_pad((string)($absolute % 100), 2, '0', STR_PAD_LEFT);
    }
}
