""" COMANDOS PARA EJECUTAR MICAJA+ DESDE LA RAIZ DEL PROYECTO (micajaplus_v2)

 LINUX / MACOS:
   1. Crear entorno virtual (solo la primera vez):
        python3 -m venv .venv
   2. Instalar dependencias (solo la primera vez):
        .venv/bin/pip install mysql-connector-python python-dotenv requests reportlab pyyaml
   3. Iniciar todos los microservicios:
        .venv/bin/python iniciar_sistema.py

 WINDOWS (PowerShell):
   1. Crear entorno virtual (solo la primera vez):
        python -m venv .venv
   2. Instalar dependencias (solo la primera vez):
        .\.venv\Scripts\pip install mysql-connector-python python-dotenv requests reportlab pyyaml
   3. Iniciar todos los microservicios:
        .\.venv\Scripts\python.exe iniciar_sistema.py

 ENTRADA WEB EN EL NAVEGADOR:
   http://127.0.0.1:8080/x/l

 COMANDOS DENTRO DE LA CONSOLA (micajaplus>):
   estado | parar <servicio|puerto|modulo> | iniciar <...> | reiniciar <...> | recargar | salir
 """

"""Orquestador de microservicios de MiCaja+ basado en PyYAML y servicios.yml."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time

try:
    import yaml
except ImportError as exc:
    raise SystemExit(
        "Falta la libreria PyYAML. Instalala con:\n"
        "  .venv/bin/pip install pyyaml          (Linux)\n"
        "  .\\.venv\\Scripts\\pip install pyyaml   (Windows)"
    ) from exc


RAIZ = Path(__file__).resolve().parent
RUTA_YML_DEFECTO = RAIZ / "servicios.yml"


@dataclass
class Servicio:
    nombre: str
    modulo: str
    puerto: int
    host: str
    comando: list[str]
    depende_de: list[str] = field(default_factory=list)
    proceso: subprocess.Popen | None = None


def detectar_python() -> str:
    for ruta in (RAIZ / ".venv" / "bin" / "python", RAIZ / ".venv" / "Scripts" / "python.exe"):
        if ruta.is_file():
            return str(ruta)
    return sys.executable


def detectar_php() -> str:
    env_php = os.getenv("PHP_BIN", "").strip()
    if env_php and Path(env_php).is_file():
        return env_php

    for ruta in (Path("/opt/lampp/bin/php"), Path(r"C:\xampp\php\php.exe")):
        if ruta.is_file():
            return str(ruta)

    en_path = shutil.which("php")
    if en_path:
        return en_path

    raise RuntimeError(
        "No se encontro PHP. Instala XAMPP o define la variable PHP_BIN con la ruta a php."
    )


def puerto_abierto(puerto: int, host: str = "127.0.0.1") -> bool:
    destino = "127.0.0.1" if host in ("0.0.0.0", "") else host
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.25)
        return sock.connect_ex((destino, puerto)) == 0


def ordenar_por_dependencias(servicios: list[Servicio]) -> list[Servicio]:
    mapa = {s.nombre: s for s in servicios}
    visitados: dict[str, int] = {}
    ordenados: list[Servicio] = []

    def visitar(nombre: str) -> None:
        estado = visitados.get(nombre, 0)
        if estado == 2 or nombre not in mapa:
            return
        if estado == 1:
            raise ValueError(f"Dependencia circular detectada en '{nombre}' dentro de servicios.yml.")
        visitados[nombre] = 1
        for dep in mapa[nombre].depende_de:
            visitar(dep)
        visitados[nombre] = 2
        ordenados.append(mapa[nombre])

    for srv in servicios:
        visitar(srv.nombre)
    return ordenados


def cargar_servicios_yml(ruta_yml: Path, py: str, php: str) -> tuple[str, list[Servicio]]:
    if not ruta_yml.is_file():
        raise FileNotFoundError(f"No existe el archivo de configuracion: {ruta_yml}")

    with ruta_yml.open("r", encoding="utf-8") as archivo:
        config = yaml.safe_load(archivo) or {}

    sistema = config.get("sistema") or {}
    host = str(sistema.get("host", "127.0.0.1")).strip() or "127.0.0.1"
    url_entrada = str(sistema.get("url_entrada", f"http://{host}:8080/x/l")).strip()

    definiciones = config.get("servicios") or {}
    if not isinstance(definiciones, dict) or not definiciones:
        raise ValueError("servicios.yml no contiene una seccion 'servicios' valida.")

    servicios: list[Servicio] = []
    for nombre, cfg in definiciones.items():
        if not isinstance(cfg, dict) or not cfg.get("habilitado", True):
            continue

        puerto = int(cfg["puerto"])
        ruta_script = RAIZ / str(cfg["script"])
        if not ruta_script.is_file():
            raise FileNotFoundError(f"El script de '{nombre}' no existe: {ruta_script}")

        tipo = str(cfg["tipo"]).strip().lower()
        if tipo == "python":
            comando = [py, str(ruta_script)]
        elif tipo == "php":
            comando = [php, "-S", f"{host}:{puerto}"]
            if cfg.get("docroot"):
                ruta_docroot = RAIZ / str(cfg["docroot"])
                comando.extend(["-t", str(ruta_docroot)])
            comando.append(str(ruta_script))
        else:
            raise ValueError(f"Tipo '{tipo}' no soportado en el servicio '{nombre}'.")

        servicios.append(
            Servicio(
                nombre=str(nombre),
                modulo=str(cfg.get("modulo", "general")).strip(),
                puerto=puerto,
                host=host,
                comando=comando,
                depende_de=[str(d) for d in (cfg.get("depende_de") or [])],
            )
        )

    return url_entrada, ordenar_por_dependencias(servicios)


def buscar_servicios(servicios: list[Servicio], criterio: str) -> list[Servicio]:
    limpio = criterio.strip().lower()
    if limpio == "todos":
        return list(servicios)
    return [
        srv
        for srv in servicios
        if srv.nombre.lower() == limpio
        or str(srv.puerto) == limpio
        or srv.modulo.lower() == limpio
    ]


def cargar_env_raiz() -> dict[str, str]:
    """Lee el .env de la raiz para que cada inicio/reinicio tome los valores actuales."""
    env = os.environ.copy()
    ruta_env = RAIZ / ".env"
    if not ruta_env.is_file():
        return env
    for linea in ruta_env.read_text(encoding="utf-8").splitlines():
        limpia = linea.strip()
        if not limpia or limpia.startswith("#") or "=" not in limpia:
            continue
        clave, _, valor = limpia.partition("=")
        clave = clave.strip()
        valor = valor.strip()
        if len(valor) >= 2 and ((valor[0] == '"' and valor[-1] == '"') or (valor[0] == "'" and valor[-1] == "'")):
            valor = valor[1:-1]
        if clave:
            env[clave] = valor
    return env


def iniciar_servicio(srv: Servicio) -> None:
    if srv.proceso is not None and srv.proceso.poll() is None:
        print(f"  [OK] {srv.nombre} (:{srv.puerto}) ya esta activo (PID {srv.proceso.pid}).")
        return
    if puerto_abierto(srv.puerto, srv.host):
        print(f"  [AVISO] :{srv.puerto} ({srv.nombre}) ya esta ocupado por un proceso externo.")
        return

    srv.proceso = subprocess.Popen(
        srv.comando,
        cwd=str(RAIZ),
        env=cargar_env_raiz(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    for _ in range(25):
        if srv.proceso.poll() is not None:
            print(f"  [ERROR] {srv.nombre} (:{srv.puerto}) fallo al arrancar (codigo {srv.proceso.returncode}).")
            return
        if puerto_abierto(srv.puerto, srv.host):
            print(f"  [ACTIVO] {srv.nombre:<21} ({srv.modulo:<8}) -> http://{srv.host}:{srv.puerto} (PID {srv.proceso.pid})")
            return
        time.sleep(0.15)

    print(f"  [INICIADO] {srv.nombre:<19} ({srv.modulo:<8}) -> :{srv.puerto} (PID {srv.proceso.pid})")


def detener_servicio(srv: Servicio) -> None:
    if srv.proceso is None or srv.proceso.poll() is not None:
        srv.proceso = None
        print(f"  [DETENIDO] {srv.nombre} (:{srv.puerto}) no estaba iniciado por este orquestador.")
        return

    pid = srv.proceso.pid
    srv.proceso.terminate()
    try:
        srv.proceso.wait(timeout=4)
    except subprocess.TimeoutExpired:
        srv.proceso.kill()
        srv.proceso.wait(timeout=2)
    srv.proceso = None
    print(f"  [APAGADO] {srv.nombre} (:{srv.puerto}, PID {pid})")


def mostrar_estado(servicios: list[Servicio]) -> None:
    print("\nSERVICIO               MODULO     PUERTO  ESTADO    PID")
    print("-" * 60)
    for srv in servicios:
        vivo = srv.proceso is not None and srv.proceso.poll() is None
        if vivo:
            estado = "ACTIVO"
            pid_txt = str(srv.proceso.pid)
        elif puerto_abierto(srv.puerto, srv.host):
            estado = "EXTERNO"
            pid_txt = "-"
        else:
            estado = "DETENIDO"
            pid_txt = "-"
        print(f"{srv.nombre:<22} {srv.modulo:<10} {srv.puerto:<7} {estado:<9} {pid_txt}")
    print()


def mostrar_ayuda() -> None:
    print(
        "\nComandos disponibles:\n"
        "  estado                           Ver tabla de los microservicios\n"
        "  parar <servicio|puerto|modulo>   Apagar uno o un modulo (ej: parar 8011, parar compras)\n"
        "  iniciar <servicio|puerto|modulo> Prender uno o un modulo (ej: iniciar compras)\n"
        "  reiniciar <servicio|puerto|mod>  Reiniciar uno o un modulo (ej: reiniciar agw)\n"
        "  recargar                         Releer servicios.yml y aplicar cambios\n"
        "  salir  (o Ctrl + C)              Apagar todos los microservicios y salir\n"
    )


def main() -> None:
    ruta_yml = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else RUTA_YML_DEFECTO
    py = detectar_python()
    php = detectar_php()
    url_entrada, servicios = cargar_servicios_yml(ruta_yml, py, php)

    print(f"Configuracion YAML : {ruta_yml}")
    print(f"Ejecutable Python  : {py}")
    print(f"Ejecutable PHP     : {php}")
    print(f"Iniciando {len(servicios)} microservicios en orden de dependencias...\n")

    for srv in servicios:
        iniciar_servicio(srv)

    print(f"\nSistema listo en: {url_entrada}")
    mostrar_ayuda()

    def apagar_todo() -> None:
        print("\nDeteniendo todos los microservicios...")
        for srv in reversed(servicios):
            if srv.proceso is not None and srv.proceso.poll() is None:
                detener_servicio(srv)
        print("Todos los microservicios fueron detenidos.")

    def lanzar_interrupcion(*_args) -> None:
        raise KeyboardInterrupt()

    signal.signal(signal.SIGINT, lanzar_interrupcion)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lanzar_interrupcion)

    try:
        if not sys.stdin or not sys.stdin.isatty():
            print("Modo en segundo plano activo (usa Ctrl + C o detiene el proceso para apagar todo).", flush=True)
            while True:
                time.sleep(1)

        while True:
            try:
                linea = input("micajaplus> ").strip()
            except EOFError:
                while True:
                    time.sleep(1)
            if not linea:
                continue

            partes = linea.split(maxsplit=1)
            accion = partes[0].lower()
            objetivo = partes[1].strip() if len(partes) > 1 else ""

            if accion in ("salir", "exit", "quit"):
                break
            if accion == "estado":
                mostrar_estado(servicios)
            elif accion in ("ayuda", "help"):
                mostrar_ayuda()
            elif accion == "recargar":
                procesos_vivos = {
                    s.nombre: s.proceso
                    for s in servicios
                    if s.proceso is not None and s.proceso.poll() is None
                }
                url_entrada, nuevos = cargar_servicios_yml(ruta_yml, py, php)
                nombres_nuevos = {s.nombre for s in nuevos}
                for s in reversed(servicios):
                    if s.nombre not in nombres_nuevos and s.proceso is not None:
                        detener_servicio(s)
                for s in nuevos:
                    s.proceso = procesos_vivos.get(s.nombre)
                    if s.proceso is None:
                        iniciar_servicio(s)
                servicios = nuevos
                print(f"Configuracion recargada desde {ruta_yml.name}. Entrada: {url_entrada}")
            elif accion in ("parar", "iniciar", "reiniciar"):
                if not objetivo:
                    print(f"Indica servicio, puerto o modulo. Ejemplo: {accion} compras")
                    continue
                coincidencias = buscar_servicios(servicios, objetivo)
                if not coincidencias:
                    print(f"No hay coincidencias para '{objetivo}'. Usa 'estado' para consultar nombres.")
                    continue
                if accion == "parar":
                    for srv in reversed(coincidencias):
                        detener_servicio(srv)
                elif accion == "iniciar":
                    for srv in coincidencias:
                        iniciar_servicio(srv)
                else:
                    for srv in reversed(coincidencias):
                        detener_servicio(srv)
                    for srv in coincidencias:
                        iniciar_servicio(srv)
            else:
                print(f"Comando no reconocido: '{accion}'. Escribe 'ayuda' para ver opciones.")
    except KeyboardInterrupt:
        pass
    finally:
        apagar_todo()


if __name__ == "__main__":
    main()
