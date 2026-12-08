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

_RAIZ_PROYECTO = Path(__file__).resolve().parents[3]
_DIR_EMPRESAS = _RAIZ_PROYECTO / "empresas"
_DIR_EMPRESAS_BACKEND = _DIR_EMPRESAS / "backend"


def _puerto_activo(puerto: int, host: str = "127.0.0.1") -> bool:
    try:
        with socket.create_connection((host, puerto), timeout=0.25):
            return True
    except OSError:
        return False


def _resolver_python_empresas() -> str:
    candidatos = (
        _DIR_EMPRESAS / ".venv" / "Scripts" / "python.exe",
        _DIR_EMPRESAS / ".venv" / "bin" / "python",
    )
    for ruta in candidatos:
        if ruta.is_file():
            return str(ruta)
    return sys.executable


def _comando_entrada_web(puerto_web: int = 8080) -> list[str] | None:
    ruta_php = shutil.which("php")
    if not ruta_php:
        _LOGGER.error("No se encontró el ejecutable 'php' en el PATH para levantar entrada_web.php.")
        return None

    comando = [ruta_php]
    php_ini = Path(ruta_php).resolve().parent / "php.ini"
    if php_ini.is_file():
        comando.extend(["-c", str(php_ini)])

    comando.extend([
        "-S", f"127.0.0.1:{puerto_web}",
        "-t", "frontend",
        "backend/php/entrada_web.php",
    ])
    return comando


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


def asegurar_empresas_activo() -> bool:
    if not _DIR_EMPRESAS_BACKEND.is_dir():
        _LOGGER.error("No existe el directorio de empresas en %s", _DIR_EMPRESAS)
        return False

    with _CANDADO_ARRANQUE:
        python_empresas = _resolver_python_empresas()
        env_python = os.environ.copy()
        env_python["PYTHONPATH"] = str(_DIR_EMPRESAS_BACKEND)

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

            for puerto, script in servicios_python:
                ruta_script = _DIR_EMPRESAS_BACKEND / script
                if not _puerto_activo(puerto) and ruta_script.is_file():
                    _lanzar_proceso(
                        [python_empresas, script],
                        cwd=_DIR_EMPRESAS_BACKEND,
                        env=env_python,
                    )
        except Exception:
            _LOGGER.exception("Error al iniciar automáticamente los servicios de empresas")
            return False

    return _esperar_puertos((8080, 3000), timeout_seg=5.0)