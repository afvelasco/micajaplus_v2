import atexit
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from configuracion.logger import obtener_logger

_LOGGER = obtener_logger("agw_usuarios")
_CANDADO_ARRANQUE = threading.Lock()
_PROCESOS_INICIADOS: list[subprocess.Popen] = []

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
        _RAIZ_PROYECTO / ".venv" / "Scripts" / "python.exe",
        _RAIZ_PROYECTO / ".venv" / "bin" / "python",
    )
    for ruta in candidatos:
        if ruta.is_file():
            return str(ruta)
    return sys.executable


def _comando_php_base() -> list[str] | None:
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
        (_DIR_EMPRESAS_BACKEND / "servidores" / "servidor_iva.py", _DIR_EMPRESAS_BACKEND, _DIR_EMPRESAS),
        (_RAIZ_PROYECTO / "iva" / "backend" / "servidor_iva.py", _RAIZ_PROYECTO / "iva" / "backend", _RAIZ_PROYECTO / "iva"),
        (_RAIZ_PROYECTO / "iva" / "backend" / "servidores" / "servidor_iva.py", _RAIZ_PROYECTO / "iva" / "backend", _RAIZ_PROYECTO / "iva"),
        (_RAIZ_PROYECTO / "iva" / "servidor_iva.py", _RAIZ_PROYECTO / "iva", _RAIZ_PROYECTO / "iva"),
    )
    for script, cwd, dir_modulo in candidatos:
        if script.is_file():
            return script, cwd, dir_modulo
    return None


def _lanzar_proceso(comando: list[str], cwd: Path, env: dict | None = None) -> subprocess.Popen:
    kwargs: dict = {
        "cwd": str(cwd),
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:
        kwargs["start_new_session"] = True

    proceso = subprocess.Popen(comando, **kwargs)
    _PROCESOS_INICIADOS.append(proceso)
    return proceso


def _terminar_proceso_arbol(proceso: subprocess.Popen, timeout_seg: float = 2.0) -> None:
    if proceso.poll() is not None:
        return

    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proceso.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                timeout=timeout_seg,
                check=False,
            )
            if proceso.poll() is None:
                proceso.terminate()
        else:
            os.killpg(proceso.pid, signal.SIGTERM)
            try:
                proceso.wait(timeout=timeout_seg)
            except subprocess.TimeoutExpired:
                os.killpg(proceso.pid, signal.SIGKILL)
    except OSError:
        pass
    finally:
        try:
            proceso.wait(timeout=1.0)
        except (OSError, subprocess.TimeoutExpired):
            pass


def detener_servicios_iniciados(timeout_seg: float = 2.0) -> None:
    with _CANDADO_ARRANQUE:
        procesos = list(_PROCESOS_INICIADOS)
        _PROCESOS_INICIADOS.clear()

    for proceso in reversed(procesos):
        _terminar_proceso_arbol(proceso, timeout_seg=timeout_seg)


atexit.register(detener_servicios_iniciados)


def _esperar_puertos(puertos: tuple[int, ...], timeout_seg: float = 5.0) -> bool:
    limite = time.monotonic() + timeout_seg
    while time.monotonic() < limite:
        if all(_puerto_activo(p) for p in puertos):
            return True
        time.sleep(0.15)
    return all(_puerto_activo(p) for p in puertos)


def asegurar_empresas_activo() -> bool:
    if not _DIR_EMPRESAS_BACKEND.is_dir():
        _LOGGER.error("No existe el directorio de empresas en %s", _DIR_EMPRESAS)
        return False

    with _CANDADO_ARRANQUE:
        _PROCESOS_INICIADOS[:] = [p for p in _PROCESOS_INICIADOS if p.poll() is None]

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

    puertos_clave = (8080, 3000, 8010) if (_DIR_USUARIOS_BACKEND / "php").is_dir() else (8080, 3000)
    return _esperar_puertos(puertos_clave, timeout_seg=5.0)