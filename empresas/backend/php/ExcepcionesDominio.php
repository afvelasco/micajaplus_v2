<?php
declare(strict_types=1);

class ExcepcionDominio extends RuntimeException
{
    public function __construct(
        string $message,
        public readonly int $httpStatus = 400,
        public readonly array $details = []
    ) {
        parent::__construct($message);
    }
}

final class ApiError extends ExcepcionDominio
{
}

final class ExcepcionNoAutorizado extends ExcepcionDominio
{
    public function __construct(string $message = 'Sesión inválida.')
    {
        parent::__construct($message, 401);
    }
}

final class ExcepcionAccesoProhibido extends ExcepcionDominio
{
    public function __construct(string $message = 'No autorizado para esta operación.')
    {
        parent::__construct($message, 403);
    }
}

final class ExcepcionNoEncontrado extends ExcepcionDominio
{
    public function __construct(string $message = 'El dato solicitado no existe.')
    {
        parent::__construct($message, 404);
    }
}

final class ExcepcionConflicto extends ExcepcionDominio
{
    public function __construct(string $message = 'El dato ya existe.')
    {
        parent::__construct($message, 409);
    }
}

final class ExcepcionEntidadNoProcesable extends ExcepcionDominio
{
    public function __construct(
        string $message = 'La entidad no cumple las reglas de negocio.',
        array $details = []
    ) {
        parent::__construct($message, 422, $details);
    }
}

final class ExcepcionRecursoBloqueado extends ExcepcionDominio
{
    public function __construct(string $message = 'El recurso está bloqueado.')
    {
        parent::__construct($message, 423);
    }
}
