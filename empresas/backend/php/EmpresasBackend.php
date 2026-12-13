<?php
declare(strict_types=1);

require_once __DIR__ . DIRECTORY_SEPARATOR . 'PreparacionMiPyME.php';
require_once __DIR__ . DIRECTORY_SEPARATOR . 'PreparacionCiiu.php';
require_once __DIR__ . DIRECTORY_SEPARATOR . 'PreparacionRangoMiPyME.php';

final class EmpresasBackend
{
    public function handle(string $method, string $path, array $query, array $body, string $token): array
    {
        if ($method === 'GET' && $path === '/api/v1/ubicaciones') {
            Runtime::authorize($token, 'empresas');
            return ['status' => 200, 'body' => $this->listLocations()];
        }

        if ($method === 'GET' && $path === '/api/v1/codigos-ciiu') {
            Runtime::authorize($token, 'empresas');
            return ['status' => 200, 'body' => $this->listCiiuCodes()];
        }

        if ($method === 'GET' && $path === '/api/v1/permisos/empresas') {
            $nit = Runtime::companyHeader();
            $session = Runtime::authorize($token, 'empresas', $nit);
            $role = strtoupper(trim((string)(
                $nit !== '' ? ($session['rol_en_empresa'] ?? '') : ($session['rol'] ?? '')
            )));
            $canManage = $role === 'CONTADOR';
            return [
                'status' => 200,
                'body' => [
                    'rol' => $role,
                    'puede_crear' => $nit === '' && $canManage,
                    'puede_editar' => $nit !== '' && $canManage,
                    'puede_eliminar' => $nit !== '' && $canManage,
                ],
            ];
        }

        if ($method === 'GET' && $path === '/api/v1/mipyme') {
            Runtime::authorize($token, 'empresas');
            return ['status' => 200, 'body' => $this->listClassifications()];
        }

        if ($method === 'GET' && preg_match('#^/api/v1/mipyme/([^/]+)$#', $path, $match)) {
            Runtime::authorize($token, 'empresas');
            $classification = $this->findClassification(rawurldecode($match[1]));
            if ($classification === null) {
                throw new ApiError(
                    "La clasificacion MiPyME '" . rawurldecode($match[1]) . "' no existe.",
                    404
                );
            }
            return ['status' => 200, 'body' => $classification];
        }

        if ($method === 'POST' && $path === '/api/v1/mipyme/calcular-clasificacion') {
            Runtime::authorize($token, 'empresas');
            return ['status' => 200, 'body' => $this->calculateClassification($body)];
        }

        if ($method === 'GET' && $path === '/api/v1/empresas') {
            $session = Runtime::authorize($token, 'empresas');
            $idUsuario = trim((string)($session['id_usuario'] ?? ''));
            if ($idUsuario === '') {
                throw new ApiError('No fue posible identificar al usuario autenticado.', 401);
            }
            return ['status' => 200, 'body' => $this->listCompanies($query, $idUsuario)];
        }

        if ($method === 'POST' && $path === '/api/v1/empresas') {
            $session = Runtime::authorize($token, 'empresas');
            $this->requireRole($session, 'rol');
            $company = $this->createCompany($body, $session, $token);
            return [
                'status' => 201,
                'body' => $company,
                'headers' => ['Location' => '/api/v1/empresas/' . rawurlencode($company['nit'])],
            ];
        }

        if (preg_match('#^/api/v1/empresas/([0-9]+)/dashboard$#', $path, $match)) {
            if ($method !== 'GET') {
                throw new ApiError('Método no permitido.', 405);
            }
            $nit = $match[1];
            Runtime::requireCompany($token, $nit, 'empresas');
            return ['status' => 200, 'body' => $this->dashboard($nit)];
        }

        if (preg_match('#^/api/v1/empresas/([0-9]+)/bloqueo-apertura$#', $path, $match)) {
            if ($method !== 'PATCH') {
                throw new ApiError('Método no permitido.', 405);
            }
            $nit = $match[1];
            $session = Runtime::requireCompany($token, $nit, 'empresas');
            $this->companyRow($nit);
            $statement = Runtime::database()->prepare(
                'UPDATE empresas SET apertura_bloqueada = 1, autorizado_por = :autor WHERE nit = :nit'
            );
            $statement->execute([
                'autor' => $this->actor($session),
                'nit' => $nit,
            ]);
            return [
                'status' => 200,
                'body' => [
                    'nit' => $nit,
                    'apertura_bloqueada' => 1,
                    'mensaje' => 'Apertura contable bloqueada definitivamente.',
                ],
            ];
        }

        if (preg_match('#^/api/v1/empresas/([0-9]+)/estado$#', $path, $match)) {
            if ($method !== 'PATCH') {
                throw new ApiError('Método no permitido.', 405);
            }
            $nit = $match[1];
            $session = Runtime::requireCompany($token, $nit, 'empresas');
            $this->companyRow($nit);
            $state = strtoupper(trim((string)($body['estado'] ?? '')));
            if (!in_array($state, ['ACTIVO', 'INACTIVO'], true)) {
                throw new ApiError("Estado de empresa no permitido: {$state}", 422);
            }
            $statement = Runtime::database()->prepare(
                'UPDATE empresas SET estado = :estado, autorizado_por = :autor WHERE nit = :nit'
            );
            $statement->execute([
                'estado' => $state,
                'autor' => $this->actor($session),
                'nit' => $nit,
            ]);
            return [
                'status' => 200,
                'body' => [
                    'nit' => $nit,
                    'estado' => $state,
                    'motivo' => $body['motivo'] ?? 'Actualizacion de estado operativo',
                    'mensaje' => "Estado de la empresa actualizado a {$state}.",
                ],
            ];
        }

        if (preg_match('#^/api/v1/empresas/([0-9]+)$#', $path, $match)) {
            $nit = $match[1];
            if ($method === 'GET') {
                Runtime::requireCompany($token, $nit, 'empresas');
                return ['status' => 200, 'body' => $this->company($nit)];
            }
            if ($method === 'PUT') {
                $session = Runtime::requireCompany(
                    $token,
                    $nit,
                    'empresas'
                );
                $this->requireRole($session, 'rol_en_empresa');
                return ['status' => 200, 'body' => $this->updateCompany($nit, $body, $session)];
            }
            if ($method === 'DELETE') {
                $session = Runtime::requireCompany(
                    $token,
                    $nit,
                    'empresas'
                );
                $this->requireRole($session, 'rol_en_empresa');
                return ['status' => 200, 'body' => $this->deleteCompany($nit, $session)];
            }
        }

        throw new ApiError("Endpoint '{$path}' no encontrado en MODULO_EMPRESAS.", 404);
    }

    private function createCompany(array $input, array $session, string $token): array
    {
        $mode = strtoupper(trim((string)($input['modo_inicializacion'] ?? '')));
        foreach (['total_debitos', 'total_creditos', 'imagen_balance_general'] as $field) {
            if (array_key_exists($field, $input) && $input[$field] !== null && $input[$field] !== '') {
                throw new ApiError(
                    'El alta con saldos históricos requiere detalles por subcuenta PUC. '
                    . 'El formulario actual solo envía totales o una imagen y esos datos no se pueden guardar de forma contable.',
                    422
                );
            }

        }
        if ($mode !== '' && !in_array($mode, ['EN_BLANCO', 'CON_SALDOS'], true)) {
            throw new ApiError("No permitido: {$mode}");
        }

        $nit = trim((string)$this->firstValue($input, [
            'nit', 'numero_identificacion', 'numero-identificacion',
        ], ''));
        if (!preg_match('/^[0-9]{8,9}$/', $nit) || preg_match('/^0+$/', $nit)) {
            throw new ApiError('El NIT debe tener 8 o 9 dígitos y no puede contener solo ceros.');
        }

        $rawDv = $this->firstValue($input, [
            'digito_verificacion', 'dv', 'digito-verificacion',
        ]);
        if ($rawDv === null || trim((string)$rawDv) === '') {
            throw new ApiError('El digito de verificacion es obligatorio.');
        }
        if (!preg_match('/^[0-9]$/', trim((string)$rawDv))) {
            throw new ApiError('El dígito de verificación debe estar entre 0 y 9.');
        }
        $dv = (int)$rawDv;
        $expectedDv = self::calculateVerificationDigit($nit);
        if ($dv !== $expectedDv) {
            throw new ApiError(
                "Digito de verificacion incorrecto para el NIT {$nit}. Valor esperado segun algoritmo DIAN: {$expectedDv}."
            );
        }

        $pdo = Runtime::database();
        if ($this->companyRow($nit, false) !== null) {
            throw new ApiError("Ya existe una empresa registrada con el NIT {$nit}.", 409);
        }

        $classificationId = $this->resolveClassificationId(
            (string)($input['sector_economico_mipyme'] ?? ''),
            (string)($input['clasificacion_mipyme'] ?? ''),
            $input['id_clasificacion'] ?? null
        );

        $codes = array_key_exists('codigos_actividad_economica', $input)
            ? $this->validateCiiuCodes($input['codigos_actividad_economica'])
            : null;
        if ($codes !== null) {
            $input['codigo_actividad_economica'] = $codes[0];
        }
        $data = $this->validateCompanyData($input, $nit, $dv, $classificationId, $session);
        $incomeRange = $this->validateIncomeRange($input, $classificationId);
        PreparacionCiiu::asegurar($pdo);
        PreparacionRangoMiPyME::asegurar($pdo);
        $sql = 'INSERT INTO empresas (
            nit, digito_verificacion, nombre_comercial, razon_social, codigo_actividad_economica,
            pais, departamento, ciudad, codigo_dane, direccion, telefono, email, regimen_fiscal_tributario,
            fecha_inicio_fiscal, modo_inicializacion, apertura_bloqueada, id_clasificacion,
            estado, autorizado_por, representante_legal, numero_identificacion_representante
        ) VALUES (
            :nit, :dv, :nombre_comercial, :razon_social, :actividad, :pais, :departamento,
            :ciudad, :codigo_dane, :direccion, :telefono, :email, :regimen, :fecha, :modo, 0,
            :clasificacion, :estado, :autor, :representante, :documento
        )';
        $pdo->beginTransaction();
        $companyInserted = false;
        try {
            $statement = $pdo->prepare($sql);
            $statement->execute($data);
            $companyInserted = true;
            if ($codes !== null) {
                $this->replaceAdditionalCiiuCodes($pdo, $nit, $codes);
            }
            if ($incomeRange !== null) {
                $this->replaceIncomeRange($pdo, $nit, $incomeRange);
            }
            $pdo->commit();
        } catch (PDOException $error) {
            $pdo->rollBack();
            if (!$companyInserted && ($error->errorInfo[1] ?? null) === 1062) {
                throw new ApiError("Ya existe una empresa registrada con el NIT {$nit}.", 409);
            }
            throw $error;
        } catch (Throwable $error) {
            $pdo->rollBack();
            throw $error;
        }

        $userId = (string)($session['id_usuario'] ?? '');
        $role = (string)($session['rol'] ?? '');
        if ($userId === '' || $role === '') {
            throw new ApiError(
                'La empresa se registró, pero el AGW no devolvió los datos requeridos para vincular al usuario.',
                502
            );
        }
        $linkId = 'UE' . random_int(1000000, 9999999);
        try {
            $link = Runtime::requestAgwApi(
                '/usuarios/vincular-empresa',
                $token,
                [
                    'id_usuario_empresa' => $linkId,
                    'id_usuario' => $userId,
                    'nit' => $nit,
                    'rol' => $role,
                ]
            );
        } catch (ApiError $error) {
            throw new ApiError(
                "La empresa {$nit} se guardó en la base, pero no se pudo vincular el usuario. "
                . "No vuelvas a crearla; contacta al administrador para completar la vinculación. "
                . $error->getMessage(),
                502
            );
        }
        $company = $this->companyRow($nit);
        $company['vinculacion_usuario'] = [
            'codigo' => $link['status'],
            'respuesta' => $link['body'],
        ];
        return $company;
    }

    private function requireRole(array $session, string $roleKey): void
    {
        if (strtoupper(trim((string)($session[$roleKey] ?? ''))) !== 'CONTADOR') {
            throw new ApiError(
                'Solo el rol CONTADOR puede crear, editar o inhabilitar empresas.',
                403
            );
        }
    }

    private function validateCompanyData(
        array $input,
        string $nit,
        int $dv,
        ?string $classificationId,
        array $session
    ): array {
        $commercialName = trim((string)$this->firstValue($input, [
            'nombre_comercial', 'nombre-comercial', 'razon_social', 'razon-social',
        ], ''));
        $legalName = trim((string)$this->firstValue($input, ['razon_social', 'razon-social'], ''));
        $representative = trim((string)$this->firstValue($input, [
            'representante_legal', 'nombre_representante', 'nombre-representante',
        ], ''));
        $document = (string)$this->firstValue($input, [
            'numero_identificacion_representante', 'documento_representante', 'documento-representante',
        ], '');
        $phone = (string)($input['telefono'] ?? '');
        $address = trim((string)($input['direccion'] ?? ''));
        $country = trim((string)($input['pais'] ?? 'Colombia'));
        $department = trim((string)($input['departamento'] ?? 'No especificado'));
        $city = trim((string)($input['ciudad'] ?? ''));
        $activity = $this->validateCiiuCode(trim((string)$this->firstValue($input, [
            'codigo_actividad_economica', 'actividad-economica',
        ], '')));
        $email = strtolower(trim((string)$this->firstValue($input, [
            'email', 'correo_electronico', 'correo-principal',
        ], '')));
        $regime = strtoupper(trim((string)$this->firstValue($input, [
            'regimen_fiscal_tributario', 'regimen_fiscal', 'regimen-fiscal',
        ], 'ORDINARIO')));
        $regime = [
            'IVA' => 'ORDINARIO',
            'NO_IVA' => 'SIMPLE_RST',
            'ESAL' => 'RTE_ESAL',
        ][$regime] ?? $regime;
        $date = trim((string)$this->firstValue($input, [
            'fecha_inicio_fiscal', 'fecha-saldos',
        ], ''));
        $initializationMode = strtoupper(trim((string)($input['modo_inicializacion'] ?? 'EN_BLANCO')));

        $this->requiredText($commercialName, 'nombre comercial', 346);
        $this->requiredText($legalName, 'razón social', 346);
        $this->requiredText($country, 'país', 64);
        $this->requiredText($department, 'departamento', 64);
        $this->requiredText($address, 'dirección', 100);
        $this->requiredText($representative, 'nombre del representante legal', 346);
        $this->validateRepresentativeName($representative);
        if (!preg_match('/^[0-9]{7,10}$/', $phone)) {
            throw new ApiError('El telefono debe contener entre 7 y 10 digitos, sin letras ni simbolos.');
        }
        if (preg_match('/^0+$/', $phone)) {
            throw new ApiError('El telefono no puede contener solo ceros.');
        }
        if (!preg_match('/^[0-9]{1,10}$/', $document)) {
            throw new ApiError('El documento del representante legal debe contener entre 1 y 10 digitos.');
        }
        if (preg_match('/^0+$/', $document)) {
            throw new ApiError('El documento del representante legal no puede contener solo ceros.');
        }
        if ($activity !== '' && $this->textLength($activity) > 50) {
            $activity = $this->truncate($activity, 50);
        }
        if ($city !== '') {
            $city = $this->truncate($city, 32);
        } else {
            throw new ApiError('Selecciona una ciudad válida del catálogo.');
        }
        $codigoDane = $this->resolveCodigoDane($department, $city);
        if ($email !== '' && ($this->textLength($email) > 255 || !filter_var($email, FILTER_VALIDATE_EMAIL))) {
            throw new ApiError('Digite email valido.');
        }
        if ($email === '') {
            $email = null;
        }
        if (!in_array($regime, ['ORDINARIO', 'SIMPLE_RST', 'RTE_ESAL'], true)) {
            throw new ApiError("No permitido: {$regime}");
        }
        if (!in_array($initializationMode, ['EN_BLANCO', 'CON_SALDOS'], true)) {
            throw new ApiError("No permitido: {$initializationMode}");
        }
        if ($date !== '' && !$this->isValidFiscalDate($date)) {
            throw new ApiError('La fecha de inicio fiscal debe estar entre 1900-01-01 y hoy.');
        }

        return [
            'nit' => $nit,
            'dv' => $dv,
            'nombre_comercial' => $commercialName,
            'razon_social' => $legalName,
            'actividad' => $activity !== '' ? $activity : null,
            'pais' => $country,
            'departamento' => $department,
            'ciudad' => $city,
            'codigo_dane' => $codigoDane,
            'direccion' => $address,
            'telefono' => $phone,
            'email' => $email,
            'regimen' => $regime,
            'fecha' => $date !== '' ? $date : null,
            'modo' => $initializationMode,
            'clasificacion' => $classificationId,
            'estado' => 'ACTIVO',
            'autor' => $this->actor($session),
            'representante' => $representative,
            'documento' => $document,
        ];
    }

    private function updateCompany(string $nit, array $input, array $session): array
    {
        $company = $this->companyRow($nit);
        $codes = array_key_exists('codigos_actividad_economica', $input)
            ? $this->validateCiiuCodes($input['codigos_actividad_economica'])
            : null;
        if ($codes !== null) {
            $input['codigo_actividad_economica'] = $codes[0];
        }
        $map = [
            'nombre_comercial' => ['nombre_comercial', 'nombre-comercial'],
            'razon_social' => ['razon_social', 'razon-social'],
            'codigo_actividad_economica' => ['codigo_actividad_economica', 'actividad-economica'],
            'pais' => ['pais'],
            'departamento' => ['departamento'],
            'ciudad' => ['ciudad'],
            'direccion' => ['direccion'],
            'telefono' => ['telefono'],
            'email' => ['email', 'correo-principal'],
            'regimen_fiscal_tributario' => ['regimen_fiscal_tributario', 'regimen-fiscal'],
            'fecha_inicio_fiscal' => ['fecha_inicio_fiscal', 'fecha-saldos'],
            'representante_legal' => ['representante_legal', 'nombre-representante'],
            'numero_identificacion_representante' => [
                'numero_identificacion_representante', 'documento_representante', 'documento-representante',
            ],
        ];
        foreach ($map as $column => $keys) {
            foreach ($keys as $key) {
                if (array_key_exists($key, $input)) {
                    $company[$column] = $input[$key];
                    break;
                }
            }
        }
        if (!$company['apertura_bloqueada']) {
            $company['fecha_inicio_fiscal'] = $company['fecha_inicio_fiscal'] ?? null;
        } else {
            $company['fecha_inicio_fiscal'] = $this->companyRow($nit)['fecha_inicio_fiscal'];
        }

        $commercialName = trim((string)$company['nombre_comercial']);
        $legalName = trim((string)$company['razon_social']);
        $country = trim((string)$company['pais']);
        $department = trim((string)$company['departamento']);
        $address = trim((string)$company['direccion']);
        $representative = trim((string)$company['representante_legal']);
        $phone = (string)$company['telefono'];
        $document = (string)$company['numero_identificacion_representante'];
        $activity = $this->validateCiiuCode(
            trim((string)($company['codigo_actividad_economica'] ?? ''))
        );
        $principalChanged = array_key_exists('codigo_actividad_economica', $input)
            || array_key_exists('actividad-economica', $input);
        if ($codes === null && $principalChanged && $activity === ''
            && count($company['codigos_actividad_economica']) > 1) {
            throw new ApiError('No se puede quitar el código principal mientras haya códigos adicionales.');
        }
        $city = trim((string)($company['ciudad'] ?? ''));
        $email = strtolower(trim((string)($company['email'] ?? '')));
        $regime = strtoupper(trim((string)$company['regimen_fiscal_tributario']));
        $regime = [
            'IVA' => 'ORDINARIO',
            'NO_IVA' => 'SIMPLE_RST',
            'ESAL' => 'RTE_ESAL',
        ][$regime] ?? $regime;
        $date = trim((string)($company['fecha_inicio_fiscal'] ?? ''));

        $this->requiredText($commercialName, 'nombre comercial', 346);
        $this->requiredText($legalName, 'razón social', 346);
        $this->requiredText($country, 'país', 64);
        $this->requiredText($department, 'departamento', 64);
        $this->requiredText($address, 'dirección', 100);
        $this->requiredText($representative, 'nombre del representante legal', 346);
        $this->validateRepresentativeName($representative);
        if (!preg_match('/^[0-9]{7,10}$/', $phone)) {
            throw new ApiError('El telefono debe contener entre 7 y 10 digitos, sin letras ni simbolos.');
        }
        if (preg_match('/^0+$/', $phone)) {
            throw new ApiError('El telefono no puede contener solo ceros.');
        }
        if (!preg_match('/^[0-9]{1,10}$/', $document)) {
            throw new ApiError('El documento del representante legal debe contener entre 1 y 10 digitos.');
        }
        if (preg_match('/^0+$/', $document)) {
            throw new ApiError('El documento del representante legal no puede contener solo ceros.');
        }
        if ($city !== '') {
            $city = $this->truncate($city, 32);
        } else {
            throw new ApiError('Selecciona una ciudad válida del catálogo.');
        }
        $codigoDane = $this->resolveCodigoDane($department, $city);
        if ($activity !== '') {
            $activity = $this->truncate($activity, 50);
        } else {
            $activity = null;
        }
        if ($email !== '' && ($this->textLength($email) > 255 || !filter_var($email, FILTER_VALIDATE_EMAIL))) {
            throw new ApiError('Digite email valido.');
        }
        if ($email === '') {
            $email = null;
        }
        if (!in_array($regime, ['ORDINARIO', 'SIMPLE_RST', 'RTE_ESAL'], true)) {
            throw new ApiError("No permitido: {$regime}");
        }
        if ($date !== '' && !$this->isValidFiscalDate($date)) {
            throw new ApiError('La fecha de inicio fiscal debe estar entre 1900-01-01 y hoy.');
        }

        $classificationId = $company['id_clasificacion'] ?? null;
        if (array_key_exists('id_clasificacion', $input)) {
            $classificationId = $this->resolveClassificationId('', '', $input['id_clasificacion']);
        } elseif (
            array_key_exists('sector_economico_mipyme', $input)
            || array_key_exists('clasificacion_mipyme', $input)
        ) {
            $classificationId = $this->resolveClassificationId(
                (string)($input['sector_economico_mipyme'] ?? ''),
                (string)($input['clasificacion_mipyme'] ?? '')
            );
        }

        $rangeProvided = array_key_exists('ingreso_minimo_mipyme', $input)
            || array_key_exists('ingreso_maximo_mipyme', $input);
        $incomeRange = $rangeProvided ? $this->validateIncomeRange($input, $classificationId) : null;
        $classificationChanged = $classificationId !== ($company['id_clasificacion'] ?? null);
        $pdo = Runtime::database();
        PreparacionRangoMiPyME::asegurar($pdo);
        $pdo->beginTransaction();
        try {
            $statement = $pdo->prepare(
                'UPDATE empresas SET nombre_comercial = :nombre_comercial, razon_social = :razon_social,
                codigo_actividad_economica = :actividad, pais = :pais, departamento = :departamento,
                ciudad = :ciudad, codigo_dane = :codigo_dane, direccion = :direccion,
                telefono = :telefono, email = :email,
                regimen_fiscal_tributario = :regimen, fecha_inicio_fiscal = :fecha,
                id_clasificacion = :clasificacion, representante_legal = :representante,
                numero_identificacion_representante = :documento, autorizado_por = :autor WHERE nit = :nit'
            );
            $statement->execute([
                'nombre_comercial' => $commercialName,
                'razon_social' => $legalName,
                'actividad' => $activity,
                'pais' => $country,
                'departamento' => $department,
                'ciudad' => $city,
                'codigo_dane' => $codigoDane,
                'direccion' => $address,
                'telefono' => $phone,
                'email' => $email,
                'regimen' => $regime,
                'fecha' => $date !== '' ? $date : null,
                'clasificacion' => $classificationId,
                'representante' => $representative,
                'documento' => $document,
                'autor' => $this->actor($session),
                'nit' => $nit,
            ]);
            if ($codes !== null) {
                $this->replaceAdditionalCiiuCodes($pdo, $nit, $codes);
            } elseif ($principalChanged && $activity !== null) {
                $duplicate = $pdo->prepare(
                    'DELETE FROM empresas_codigos_ciiu WHERE nit = :nit AND codigo_actividad_economica = :codigo'
                );
                $duplicate->execute(['nit' => $nit, 'codigo' => $activity]);
            }
            if ($rangeProvided || $classificationChanged) {
                $this->replaceIncomeRange($pdo, $nit, $incomeRange);
            }
            $pdo->commit();
        } catch (Throwable $error) {
            $pdo->rollBack();
            throw $error;
        }
        return $this->companyRow($nit);
    }

    private function deleteCompany(string $nit, array $session): array
    {
        $company = $this->companyRow($nit);
        if (($company['estado'] ?? '') === 'INACTIVO') {
            throw new ApiError("La empresa con NIT {$nit} ya está inactiva.", 404);
        }
        $statement = Runtime::database()->prepare(
            "UPDATE empresas SET estado = 'INACTIVO', autorizado_por = :autor WHERE nit = :nit"
        );
        $statement->execute([
            'autor' => $this->actor($session),
            'nit' => $nit,
        ]);
        return [
            'nit' => $nit,
            'estado' => 'INACTIVO',
            'mensaje' => 'Empresa inactivada. Su historial contable se conserva.',
        ];
    }

    private function listCompanies(array $query, string $idUsuario): array
    {
        $pageRaw = $query['page'] ?? '1';
        $limitRaw = $query['limit'] ?? '10';
        if (!preg_match('/^-?[0-9]+$/', (string)$pageRaw) || !preg_match('/^-?[0-9]+$/', (string)$limitRaw)) {
            throw new ApiError("Los parametros de paginacion 'page' y 'limit' deben ser enteros.");
        }
        $page = max(1, (int)$pageRaw);
        $limit = min(100, max(1, (int)$limitRaw));
        $where = [
            "EXISTS (
                SELECT 1
                FROM usuarios_empresas ue
                WHERE ue.nit = empresas.nit
                AND ue.id_usuario = :id_usuario
                AND ue.estado = 'ACTIVO'
            )",
        ];
        $parameters = ['id_usuario' => $idUsuario];
        foreach ([
            'estado' => 'empresas.estado',
            'regimen_fiscal_tributario' => 'empresas.regimen_fiscal_tributario',
        ] as $queryKey => $column) {
            if (!empty($query[$queryKey])) {
                $where[] = "{$column} = :{$queryKey}";
                $parameters[$queryKey] = strtoupper(trim((string)$query[$queryKey]));
            }
        }
        foreach (['ciudad' => 'empresas.ciudad'] as $queryKey => $column) {
            if (!empty($query[$queryKey])) {
                $where[] = "{$column} LIKE :{$queryKey}";
                $parameters[$queryKey] = '%' . trim((string)$query[$queryKey]) . '%';
            }
        }
        if (!empty($query['q'])) {
            $where[] = '(empresas.razon_social LIKE :q1 OR empresas.nombre_comercial LIKE :q2 OR empresas.nit LIKE :q3)';
            $pattern = '%' . trim((string)$query['q']) . '%';
            $parameters['q1'] = $pattern;
            $parameters['q2'] = $pattern;
            $parameters['q3'] = $pattern;
        }
        $whereSql = ' WHERE ' . implode(' AND ', $where);
        $pdo = Runtime::database();
        $count = $pdo->prepare('SELECT COUNT(*) FROM empresas' . $whereSql);
        $count->execute($parameters);
        $total = (int)$count->fetchColumn();
        $statement = $pdo->prepare(
            'SELECT * FROM empresas' . $whereSql
            . ' ORDER BY razon_social ASC LIMIT :limit OFFSET :offset'
        );
        foreach ($parameters as $key => $value) {
            $statement->bindValue(':' . $key, $value);
        }
        $statement->bindValue(':limit', $limit, PDO::PARAM_INT);
        $statement->bindValue(':offset', ($page - 1) * $limit, PDO::PARAM_INT);
        $statement->execute();
        $rows = array_map(fn(array $row): array => $this->serializeCompany($row), $statement->fetchAll());
        return ['total' => $total, 'page' => $page, 'limit' => $limit, 'data' => $rows];
    }

    private function company(string $nit): array
    {
        return $this->companyRow($nit);
    }

    private function dashboard(string $nit): array
    {
        $company = $this->companyRow($nit);
        $pdo = Runtime::database();
        $queries = [
            'ingresos_mes' => [
                "SELECT COALESCE(SUM(total_venta), 0) FROM ventas WHERE nit_empresa = :nit
                AND MONTH(fecha) = MONTH(CURRENT_DATE()) AND YEAR(fecha) = YEAR(CURRENT_DATE())",
                ['nit' => $nit],
            ],
            'gastos_mes' => [
                "SELECT COALESCE(SUM(total_pagado), 0) FROM compras WHERE nit_empresa = :nit
                AND MONTH(fecha_emision) = MONTH(CURRENT_DATE()) AND YEAR(fecha_emision) = YEAR(CURRENT_DATE())",
                ['nit' => $nit],
            ],
            'facturas_pendientes' => [
                "SELECT COUNT(*) FROM ventas WHERE nit_empresa = :nit AND forma_pago = 'CREDITO'",
                ['nit' => $nit],
            ],
            'saldo_apertura' => [
                "SELECT COALESCE(SUM(total_debitos), 0) FROM saldos_iniciales WHERE nit = :nit AND estado = 'ACTIVO'",
                ['nit' => $nit],
            ],
        ];
        $metrics = [];
        foreach ($queries as $name => [$sql, $parameters]) {
            $statement = $pdo->prepare($sql);
            $statement->execute($parameters);
            $value = $statement->fetchColumn();
            $metrics[$name] = $name === 'facturas_pendientes' ? (int)$value : (float)$value;
        }
        $statement = $pdo->prepare(
            "(SELECT CONCAT('Factura de Venta #', id_venta) AS descripcion, total_venta AS monto,
                    'INGRESO' AS tipo, marca_tiempo AS fecha_movimiento
            FROM ventas WHERE nit_empresa = :nit_ventas
            ORDER BY marca_tiempo DESC LIMIT 3)
            UNION ALL
            (SELECT CONCAT('Factura de Compra #', id_compra) AS descripcion, total_pagado AS monto,
                    'EGRESO' AS tipo, fecha_registro AS fecha_movimiento
            FROM compras WHERE nit_empresa = :nit_compras
            ORDER BY fecha_registro DESC LIMIT 3)
            ORDER BY fecha_movimiento DESC LIMIT 5"
        );
        $statement->execute(['nit_ventas' => $nit, 'nit_compras' => $nit]);
        $movements = [];
        foreach ($statement->fetchAll() as $row) {
            $movements[] = [
                'descripcion' => $row['descripcion'],
                'monto' => (float)$row['monto'],
                'tipo' => $row['tipo'],
            ];
        }
        $metrics['balance_general_estimado'] =
            $metrics['saldo_apertura'] + $metrics['ingresos_mes'] - $metrics['gastos_mes'];
        unset($metrics['saldo_apertura']);
        $metrics['ultimos_movimientos'] = $movements;
        return ['empresa' => $company, 'metricas' => $metrics];
    }

    private function companyRow(string $nit, bool $required = true): ?array
    {
        $statement = Runtime::database()->prepare('SELECT * FROM empresas WHERE nit = :nit LIMIT 1');
        $statement->execute(['nit' => $nit]);
        $row = $statement->fetch();
        if ($row === false) {
            if ($required) {
                throw new ApiError("No se encontro ninguna empresa registrada con el NIT {$nit}.", 404);
            }
            return null;
        }
        $company = $this->serializeCompany($row);
        PreparacionCiiu::asegurar(Runtime::database());
        $statement = Runtime::database()->prepare(
            'SELECT codigo_actividad_economica FROM empresas_codigos_ciiu WHERE nit = :nit ORDER BY posicion'
        );
        $statement->execute(['nit' => $nit]);
        $company['codigos_actividad_economica'] = $company['codigo_actividad_economica'] === null
            ? []
            : [$company['codigo_actividad_economica']];
        foreach ($statement->fetchAll() as $additional) {
            $company['codigos_actividad_economica'][] = (string)$additional['codigo_actividad_economica'];
        }
        PreparacionRangoMiPyME::asegurar(Runtime::database());
        $statement = Runtime::database()->prepare(
            'SELECT ingreso_minimo, ingreso_maximo FROM empresas_rango_ingresos_mipyme WHERE nit = :nit'
        );
        $statement->execute(['nit' => $nit]);
        $range = $statement->fetch();
        $company['ingreso_minimo_mipyme'] = $range === false ? null : (string)$range['ingreso_minimo'];
        $company['ingreso_maximo_mipyme'] = $range === false || $range['ingreso_maximo'] === null
            ? null : (string)$range['ingreso_maximo'];
        return $company;
    }

    private function serializeCompany(array $row): array
    {
        $row['nit'] = (string)$row['nit'];
        $row['digito_verificacion'] = (int)$row['digito_verificacion'];
        $row['sigla'] = $this->initials((string)$row['nombre_comercial']);
        $row['regimen_fiscal_tributario'] = $row['regimen_fiscal_tributario'] ?: 'ORDINARIO';
        $row['fecha_inicio_fiscal'] = $row['fecha_inicio_fiscal'] ?: null;
        $row['modo_inicializacion'] = $row['modo_inicializacion'] ?: 'EN_BLANCO';
        $row['apertura_bloqueada'] = (int)($row['apertura_bloqueada'] ?? 0);
        $row['id_clasificacion'] = $row['id_clasificacion'] ?: null;
        $row['estado'] = $row['estado'] ?: 'ACTIVO';
        $row['autorizado_por'] = $row['autorizado_por'] ?: 'sistema';
        foreach (['ciudad', 'codigo_actividad_economica', 'email'] as $nullable) {
            $row[$nullable] = $row[$nullable] ?: null;
        }
        return $row;
    }

    private function listClassifications(): array
    {
        $pdo = Runtime::database();
        $sql = 'SELECT c.id_clasificacion, c.actividad, c.tamano, c.tipo_mipyme,
            v.id_clasificacion AS configuracion_id, v.ingreso_min, v.ingreso_max,
            c.fecha_inicializacion, c.autorizado_por
            FROM clasificacion_mipyme c
            LEFT JOIN clasificacion_mipyme_vigente v ON v.id_clasificacion = c.id_clasificacion
            ORDER BY CAST(c.id_clasificacion AS UNSIGNED) ASC';
        try {
            $statement = $pdo->query($sql);
        } catch (PDOException $error) {
            $missingView = ($error->errorInfo[1] ?? null) === 1146
                && str_contains($error->getMessage(), 'clasificacion_mipyme_vigente');
            $staleViewDefiner = ($error->errorInfo[1] ?? null) === 1449
                || str_contains($error->getMessage(), 'definer');
            if (!$missingView && !$staleViewDefiner) {
                throw $error;
            }
            try {
                PreparacionMiPyME::asegurar($pdo);
                $statement = $pdo->query($sql);
            } catch (PDOException $setupError) {
                error_log('[MiPyME] Error al consultar o preparar la configuración: ' . $setupError->getMessage());
                throw new ApiError(
                    'No se pudo preparar MiPyME automáticamente. Revisa los permisos de la base y el registro del servidor.',
                    503
                );
            }
        }
        $rows = $statement->fetchAll();
        if ($rows === []) {
            throw new ApiError('El catálogo MiPyME está vacío.', 503);
        }
        return array_map(fn(array $row): array => $this->serializeClassification($row), $rows);
    }

    private function listLocations(): array
    {
        $rows = Runtime::database()->query(
            'SELECT DISTINCT departamento, ciudad FROM deptos_ciudades ORDER BY departamento, ciudad'
        )->fetchAll();
        if ($rows === []) {
            throw new ApiError('El catálogo de departamentos y municipios está vacío.', 503);
        }
        return $rows;
    }

    private function resolveCodigoDane(string $department, string $city): string
    {
        $statement = Runtime::database()->prepare(
            'SELECT codigo_dane FROM deptos_ciudades
             WHERE departamento = :departamento AND ciudad = :ciudad'
        );
        $statement->execute(['departamento' => $department, 'ciudad' => $city]);
        $codes = $statement->fetchAll(PDO::FETCH_COLUMN);
        if (count($codes) !== 1 || !is_string($codes[0] ?? null) || trim($codes[0]) === '') {
            throw new ApiError(
                count($codes) > 1
                    ? 'La ciudad seleccionada tiene más de un código DANE en el catálogo. Contacta al administrador.'
                    : 'La ciudad seleccionada no está disponible en el catálogo de ubicaciones.',
                422
            );
        }
        return trim($codes[0]);
    }

    private function listCiiuCodes(): array
    {
        $statement = Runtime::database()->query(
            "SELECT codigo_actividad_economica, descripcion
            FROM codigo_ciiu
            WHERE estado = 'ACTIVO'
            ORDER BY codigo_actividad_economica ASC"
        );
        $rows = $statement->fetchAll();
        if ($rows === []) {
            throw new ApiError('El catálogo CIIU está vacío.', 503);
        }
        return array_map(static fn(array $row): array => [
            'codigo' => (string)$row['codigo_actividad_economica'],
            'desc' => (string)$row['descripcion'],
        ], $rows);
    }

    private function normalizeCiiuCode(string $value): string
    {
        return preg_match('/^([0-9]{1,10})\\s*-\\s*/', $value, $match)
            ? $match[1]
            : $value;
    }

    private function validateCiiuCode(string $value): string
    {
        $code = $this->normalizeCiiuCode($value);
        if ($code === '') {
            return '';
        }
        $statement = Runtime::database()->prepare(
            "SELECT 1 FROM codigo_ciiu
            WHERE codigo_actividad_economica = :codigo AND estado = 'ACTIVO'"
        );
        $statement->execute(['codigo' => $code]);
        if (!$statement->fetchColumn()) {
            throw new ApiError("El código CIIU '{$code}' no está activo en el catálogo.");
        }
        return $code;
    }

    private function validateCiiuCodes(mixed $values): array
    {
        if (!is_array($values) || !array_is_list($values) || count($values) < 1 || count($values) > 4) {
            throw new ApiError('Debe ingresar entre 1 y 4 códigos CIIU.');
        }
        $codes = [];
        foreach ($values as $value) {
            if (!is_string($value) || trim($value) === '') {
                throw new ApiError('Cada código CIIU debe ser texto y no puede estar vacío.');
            }
            $code = $this->validateCiiuCode(trim($value));
            if (in_array($code, $codes, true)) {
                throw new ApiError('No se pueden repetir códigos CIIU.');
            }
            $codes[] = $code;
        }
        return $codes;
    }

    private function replaceAdditionalCiiuCodes(PDO $pdo, string $nit, array $codes): void
    {
        $delete = $pdo->prepare('DELETE FROM empresas_codigos_ciiu WHERE nit = :nit');
        $delete->execute(['nit' => $nit]);
        $insert = $pdo->prepare(
            'INSERT INTO empresas_codigos_ciiu (nit, codigo_actividad_economica, posicion)
             VALUES (:nit, :codigo, :posicion)'
        );
        foreach (array_slice($codes, 1) as $index => $code) {
            $insert->execute(['nit' => $nit, 'codigo' => $code, 'posicion' => $index + 2]);
        }
    }

    private function validateIncomeRange(array $input, ?string $classificationId): ?array
    {
        $hasMinimum = array_key_exists('ingreso_minimo_mipyme', $input);
        $hasMaximum = array_key_exists('ingreso_maximo_mipyme', $input);
        if ($hasMinimum !== $hasMaximum) {
            throw new ApiError('El rango de ingresos debe incluir mínimo y máximo.');
        }
        $minimum = $input['ingreso_minimo_mipyme'] ?? null;
        $maximum = $input['ingreso_maximo_mipyme'] ?? null;
        if ($minimum === null && $maximum === null) {
            return null;
        }
        if ($minimum === null || $classificationId === null) {
            throw new ApiError('El rango de ingresos requiere un mínimo y una clasificación MiPyME.');
        }
        $minimum = $this->normalizeIncome($minimum);
        $maximum = $maximum === null ? null : $this->normalizeIncome($maximum);
        if ($maximum !== null && (float)$maximum < (float)$minimum) {
            throw new ApiError('El máximo de ingresos debe ser mayor o igual al mínimo.');
        }
        $classification = $this->findClassification($classificationId);
        if ($classification === null) {
            throw new ApiError('La clasificación MiPyME no existe.', 422);
        }
        if ($maximum === null && strcasecmp($classification['tamano'], 'grande') !== 0) {
            throw new ApiError('Solo una gran empresa puede tener un rango sin máximo.');
        }
        $activity = $classification['actividad'];
        foreach ([$minimum, $maximum ?? $minimum] as $income) {
            $result = $this->calculateClassification(['actividad' => $activity, 'ingreso_anual' => (string)$income]);
            if ($result['id_clasificacion'] !== $classificationId) {
                throw new ApiError('El rango de ingresos no corresponde a la clasificación MiPyME seleccionada.');
            }
        }
        return ['minimo' => (string)$minimum, 'maximo' => $maximum === null ? null : (string)$maximum];
    }

    private function normalizeIncome(mixed $value): string
    {
        if ((!is_string($value) && !is_int($value))
            || !preg_match('/^[0-9]+$/', (string)$value)) {
            throw new ApiError('Los ingresos MiPyME deben ser enteros no negativos válidos.');
        }
        $value = ltrim((string)$value, '0');
        $value = $value === '' ? '0' : $value;
        if (strlen($value) > 16 || (float)$value > 9007199254740991) {
            throw new ApiError('Los ingresos MiPyME deben ser enteros no negativos válidos.');
        }
        return $value;
    }

    private function replaceIncomeRange(PDO $pdo, string $nit, ?array $range): void
    {
        $delete = $pdo->prepare('DELETE FROM empresas_rango_ingresos_mipyme WHERE nit = :nit');
        $delete->execute(['nit' => $nit]);
        if ($range !== null) {
            $insert = $pdo->prepare(
                'INSERT INTO empresas_rango_ingresos_mipyme (nit, ingreso_minimo, ingreso_maximo)
                 VALUES (:nit, :minimo, :maximo)'
            );
            $insert->execute(['nit' => $nit, 'minimo' => $range['minimo'], 'maximo' => $range['maximo']]);
        }
    }

    private function resolveClassificationId(
        string $activity,
        string $size,
        mixed $classificationId = null
    ): ?string {
        $classificationId = trim((string)($classificationId ?? ''));
        if ($classificationId !== '') {
            if ($this->findClassification($classificationId) === null) {
                throw new ApiError("La clasificacion MiPyME '{$classificationId}' no existe.", 422);
            }
            return $classificationId;
        }

        $activity = trim($activity);
        $size = trim($size);
        if ($activity === '' && $size === '') {
            return null;
        }
        if ($activity === '' || $size === '') {
            throw new ApiError('El sector y el tamaño MiPyME deben enviarse juntos.', 422);
        }
        $statement = Runtime::database()->prepare(
            'SELECT id_clasificacion FROM clasificacion_mipyme '
            . 'WHERE LOWER(actividad) = LOWER(:actividad) AND LOWER(tamano) = LOWER(:tamano) LIMIT 1'
        );
        $statement->execute(['actividad' => $activity, 'tamano' => $size]);
        $result = $statement->fetchColumn();
        if ($result === false) {
            throw new ApiError(
                'La clasificación MiPyME indicada no existe para el sector y tamaño seleccionados.',
                422
            );
        }
        return (string)$result;
    }

    private function findClassification(string $id): ?array
    {
        foreach ($this->listClassifications() as $classification) {
            if ($classification['id_clasificacion'] === trim($id)) {
                return $classification;
            }
        }
        return null;
    }

    private function serializeClassification(array $row): array
    {
        if ($row['configuracion_id'] === null || $row['ingreso_min'] === null
            || ($row['ingreso_max'] === null && strcasecmp((string)$row['tamano'], 'grande') !== 0)) {
            throw new ApiError('Faltan los límites MiPyME o la UVT del año vigente.', 503);
        }
        return [
            'id_clasificacion' => (string)$row['id_clasificacion'],
            'actividad' => (string)$row['actividad'],
            'tamano' => (string)$row['tamano'],
            'tipo_mipyme' => (string)$row['tipo_mipyme'],
            'ingreso_min' => (string)$row['ingreso_min'],
            'ingreso_max' => $row['ingreso_max'] === null ? null : (string)$row['ingreso_max'],
            'fecha_inicializacion' => $row['fecha_inicializacion'] ?: null,
            'autorizado_por' => $row['autorizado_por'] ?: 'sistema',
        ];
    }

    private function calculateClassification(array $input): array
    {
        $activity = trim((string)($input['actividad'] ?? ''));
        if ($activity === '') {
            throw new ApiError(
                'Debe indicar la actividad economica (Manufactura, Servicios o Comercio).'
            );
        }
        $rawIncome = trim((string)($input['ingreso_anual'] ?? '0'));
        if (!preg_match('/^\d+(?:\.\d+)?$/', $rawIncome)) {
            throw new ApiError('El ingreso anual debe ser un valor numerico valido.');
        }
        $income = (float)$rawIncome;
        if (!is_finite($income) || $income < 0) {
            throw new ApiError('El ingreso anual no puede ser negativo.');
        }
        foreach ($this->listClassifications() as $classification) {
            if (strcasecmp($classification['actividad'], $activity) !== 0) {
                continue;
            }
            $minimum = (float)$classification['ingreso_min'];
            if (($minimum === 0.0 ? $income >= 0 : $income > $minimum)
                && ($classification['ingreso_max'] === null || $income <= (float)$classification['ingreso_max'])) {
                return [
                    'id_clasificacion' => $classification['id_clasificacion'],
                    'tamano' => $classification['tamano'],
                    'tipo_mipyme' => $classification['tipo_mipyme'],
                ];
            }
        }
        throw new ApiError(
            "No existe una clasificación MiPyME configurada para '{$activity}' e ingresos {$rawIncome}."
        );
    }

    private static function calculateVerificationDigit(string $nit): int
    {
        $weights = [71, 67, 59, 53, 47, 43, 41, 37, 29, 23, 19, 17, 13, 7, 3];
        $digits = str_split($nit);
        $applicable = array_slice($weights, count($weights) - count($digits));
        $sum = 0;
        foreach ($digits as $index => $digit) {
            $sum += (int)$digit * $applicable[$index];
        }
        $remainder = $sum % 11;
        return in_array($remainder, [0, 1], true) ? $remainder : 11 - $remainder;
    }

    private function firstValue(array $input, array $keys, mixed $default = null): mixed
    {
        foreach ($keys as $key) {
            if (isset($input[$key]) && $input[$key] !== '') {
                return $input[$key];
            }
        }
        return $default;
    }

    private function actor(array $session): string
    {
        $actor = trim((string)($session['autorizado_por'] ?? 'sistema'));
        return $actor === '' ? 'sistema' : $this->truncate($actor, 346);
    }

    private function requiredText(string $value, string $label, int $maxLength): void
    {
        $length = $this->textLength($value);
        if ($length < 1 || $length > $maxLength) {
            $message = match ($label) {
                'nombre comercial' => 'Digite nombre comercial.',
                'razón social' => 'Digite razón social.',
                'país' => 'Digite país.',
                'departamento' => 'Digite departamento.',
                'dirección' => 'Digite direccion.',
                default => 'El nombre del representante legal es obligatorio.',
            };
            throw new ApiError($message);
        }
    }

    private function isIsoDate(string $value): bool
    {
        $date = DateTimeImmutable::createFromFormat('!Y-m-d', $value);
        return $date !== false && $date->format('Y-m-d') === $value;
    }

    private function isValidFiscalDate(string $value): bool
    {
        return $this->isIsoDate($value)
            && $value >= '1900-01-01'
            && $value <= (new DateTimeImmutable('today'))->format('Y-m-d');
    }

    private function validateRepresentativeName(string $value): void
    {
        if (!preg_match('/^[\p{L}\p{M}]+(?:[ \'-][\p{L}\p{M}]+)*$/u', $value)) {
            throw new ApiError(
                'El nombre del representante legal solo puede contener letras, espacios, guiones y apostrofos.'
            );
        }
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

    private function initials(string $name): string
    {
        $words = preg_split('/\s+/u', trim($name), -1, PREG_SPLIT_NO_EMPTY) ?: [];
        if (count($words) >= 2) {
            preg_match('/^./us', $words[0], $first);
            preg_match('/^./us', $words[1], $second);
            return strtoupper(($first[0] ?? '') . ($second[0] ?? ''));
        }
        preg_match_all('/./us', $name, $characters);
        return strtoupper(implode('', array_slice($characters[0], 0, 2)));
    }
}