import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
from configuracion.logger import obtener_logger

_LOGGER = obtener_logger("agw_usuarios")
_CANDADO_ARRANQUE = threading.Lock()
_PROCESO_PHP_USUARIOS: subprocess.Popen | None = None

_RAIZ_PROYECTO = Path(__file__).resolve().parents[3]
_DIR_EMPRESAS = _RAIZ_PROYECTO / "empresas"
_DIR_EMPRESAS_BACKEND = _DIR_EMPRESAS / "backend"
_DIR_USUARIOS_BACKEND = _RAIZ_PROYECTO / "usuarios" / "backend"


def _puerto_activo(puerto: int, host: str = "127.0.0.1") -> bool:
    try:
        with socket.create_connection((host, puerto), timeout=0.25):
            return True
    except OSError:
        return False


def _resolver_python_venv(directorio_modulo: Path) -> str:
    candidatos = (
        directorio_modulo / ".venv" / "Scripts" / "python.exe",
        directorio_modulo / ".venv" / "bin" / "python",
        _DIR_EMPRESAS / ".venv" / "Scripts" / "python.exe",
        _DIR_EMPRESAS / ".venv" / "bin" / "python",
    )
    for ruta in candidatos:
        if ruta.is_file():
            return str(ruta)
    return sys.executable


def _comando_php_base() -> list[str] | None:
    configurado = os.getenv("PHP_BIN", "").strip()
    candidatos = (
        Path(configurado) if configurado else None,
        Path("/opt/lampp/bin/php"),
        Path(r"C:\xampp\php\php.exe"),
    )
    ruta_php = next((str(ruta) for ruta in candidatos if ruta and ruta.is_file()), None)
    if ruta_php is None:
        ruta_php = shutil.which("php")
    if not ruta_php:
        _LOGGER.error("No se encontró el ejecutable 'php' en el PATH.")
        return None

    comando = [ruta_php]
    php_ini = Path(ruta_php).resolve().parent / "php.ini"
    if php_ini.is_file():
        comando.extend(["-c", str(php_ini)])
    return comando


def _comando_entrada_web(puerto_web: int = 8080) -> list[str] | None:
    base = _comando_php_base()
    if not base:
        return None
    return base + [
        "-S", f"127.0.0.1:{puerto_web}",
        "-t", "frontend",
        "backend/php/entrada_web.php",
    ]


def _comando_php_usuarios(puerto_php: int = 8010) -> list[str] | None:
    base = _comando_php_base()
    if not base:
        return None
    return base + [
        "-S", f"127.0.0.1:{puerto_php}",
        "-t", ".",
        "php/router.php",
    ]


def _resolver_servidor_iva() -> tuple[Path, Path, Path] | None:
    candidatos = (
        (
            _DIR_EMPRESAS_BACKEND / "ms-07-gestion-iva" / "servidor_iva.py",
            _DIR_EMPRESAS_BACKEND / "ms-07-gestion-iva",
            _DIR_EMPRESAS,
        ),
        (_DIR_EMPRESAS_BACKEND / "servidores" / "servidor_iva.py", _DIR_EMPRESAS_BACKEND, _DIR_EMPRESAS),
    )
    for script, cwd, dir_modulo in candidatos:
        if script.is_file():
            return script, cwd, dir_modulo
    return None


def _lanzar_proceso(comando: list[str], cwd: Path, env: dict | None = None) -> None:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        comando,
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
    )


def _esperar_puertos(puertos: tuple[int, ...], timeout_seg: float = 5.0) -> bool:
    limite = time.monotonic() + timeout_seg
    while time.monotonic() < limite:
        if all(_puerto_activo(p) for p in puertos):
            return True
        time.sleep(0.15)
    return all(_puerto_activo(p) for p in puertos)


def asegurar_php_usuarios_activo(puerto: int = 8010) -> bool:
    """Inicia el router PHP de Usuarios si todavía no escucha en su puerto."""
    global _PROCESO_PHP_USUARIOS
    if not (_DIR_USUARIOS_BACKEND / "php" / "router.php").is_file():
        _LOGGER.error("No se encontró php/router.php en %s", _DIR_USUARIOS_BACKEND)
        return False

    with _CANDADO_ARRANQUE:
        if _puerto_activo(puerto):
            return True

        comando = _comando_php_usuarios(puerto)
        if not comando:
            return False

        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            _PROCESO_PHP_USUARIOS = subprocess.Popen(
                comando,
                cwd=str(_DIR_USUARIOS_BACKEND),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
        except Exception:
            _LOGGER.exception("No se pudo iniciar el router PHP de Usuarios")
            return False

    if not _esperar_puertos((puerto,)):
        _LOGGER.error("El router PHP de Usuarios no inició en el puerto %s", puerto)
        return False
    return True


def detener_php_usuarios() -> None:
    """Detiene el router PHP cuando pertenece a este proceso AGW."""
    global _PROCESO_PHP_USUARIOS
    proceso = _PROCESO_PHP_USUARIOS
    _PROCESO_PHP_USUARIOS = None
    if proceso is None or proceso.poll() is not None:
        return
    proceso.terminate()
    try:
        proceso.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proceso.kill()
        proceso.wait(timeout=2)


def asegurar_empresas_activo() -> bool:
    if not _DIR_EMPRESAS_BACKEND.is_dir():
        _LOGGER.error("No existe el directorio de empresas en %s", _DIR_EMPRESAS)
        return False

    with _CANDADO_ARRANQUE:
        python_empresas = _resolver_python_venv(_DIR_EMPRESAS)
        env_empresas = os.environ.copy()
        env_empresas["PYTHONPATH"] = str(_DIR_EMPRESAS_BACKEND)
        env_empresas["PUERTO_MS_EMPRESAS"] = "3000"

        servicios_python = (
            (3000, "servidores/servidor_empresas.py"),
            (8002, "servidores/servidor_saldo_inicial.py"),
            (8003, "servidores/servidor_articulos.py"),
            (8009, "servidores/servidor_reportes.py"),
        )

        try:
            if not _puerto_activo(8080):
                cmd_php = _comando_entrada_web(8080)
                if cmd_php:
                    _lanzar_proceso(cmd_php, cwd=_DIR_EMPRESAS)

            if not _puerto_activo(8010) and (_DIR_USUARIOS_BACKEND / "php").is_dir():
                cmd_php_usuarios = _comando_php_usuarios(8010)
                if cmd_php_usuarios:
                    _lanzar_proceso(cmd_php_usuarios, cwd=_DIR_USUARIOS_BACKEND)

            for puerto, script in servicios_python:
                ruta_script = _DIR_EMPRESAS_BACKEND / script
                if not _puerto_activo(puerto) and ruta_script.is_file():
                    _lanzar_proceso(
                        [python_empresas, script],
                        cwd=_DIR_EMPRESAS_BACKEND,
                        env=env_empresas,
                    )

            if not _puerto_activo(8008):
                iva_info = _resolver_servidor_iva()
                if iva_info:
                    script_iva, cwd_iva, dir_mod_iva = iva_info
                    env_iva = os.environ.copy()
                    env_iva["PYTHONPATH"] = str(cwd_iva)
                    _lanzar_proceso(
                        [_resolver_python_venv(dir_mod_iva), str(script_iva)],
                        cwd=cwd_iva,
                        env=env_iva,
                    )
        except Exception:
            _LOGGER.exception("Error al iniciar automáticamente los servicios de empresas")
            return False

    return _esperar_puertos((8080, 3000), timeout_seg=5.0)
