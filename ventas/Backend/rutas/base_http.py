import os
import re
import json
import traceback
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

import mysql.connector
from dotenv import load_dotenv

_RUTA_VENTAS_BACKEND = Path(__file__).resolve().parent.parent
_RAIZ_PROYECTO = _RUTA_VENTAS_BACKEND.parent.parent
for ruta_env in (
    _RUTA_VENTAS_BACKEND / ".env",
    _RAIZ_PROYECTO / ".env",
    _RAIZ_PROYECTO / "empresas" / ".env",
):
    if ruta_env.exists():
        load_dotenv(dotenv_path=ruta_env)
        break

URL_AGW = os.getenv("URL_AGW_USUARIOS", "http://127.0.0.1:8000/agw/verificar-acceso")


def obtener_conexion():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "mi_caja_plus"),
        charset="utf8mb4",
        autocommit=False,
    )


def generar_consecutivo_9_chars(cursor, tabla: str, columna: str, prefijo: str) -> str:
    pref = prefijo.strip().upper()[:2]
    cursor.execute(
        f"SELECT {columna} FROM {tabla} WHERE {columna} LIKE %s ORDER BY {columna} DESC LIMIT 1",
        (f"{pref}%",),
    )
    fila = cursor.fetchone()
    if not fila:
        siguiente = 1
    else:
        ultimo_id = fila[columna] if isinstance(fila, dict) else fila[0]
        parte_num = "".join(ch for ch in str(ultimo_id)[len(pref):] if ch.isdigit())
        siguiente = int(parte_num) + 1 if parte_num else 1

    digitos = 9 - len(pref)
    return f"{pref}{siguiente:0{digitos}d}"


@dataclass
class ContextoPeticion:
    metodo: str
    ruta: str
    headers: dict
    query: dict
    body: dict
    params: dict = field(default_factory=dict)

    @property
    def token(self) -> str:
        if isinstance(self.body.get("token"), str) and self.body["token"].strip():
            return unquote(self.body["token"].strip())
        auth = self.headers.get("Authorization") or self.headers.get("authorization") or ""
        return unquote(auth.removeprefix("Bearer ").strip()) if auth.startswith("Bearer ") else ""

    @property
    def nit_empresa(self) -> str:
        return (
            self.headers.get("X-Nit-Empresa")
            or self.headers.get("x-nit-empresa")
            or self.query.get("nit_empresa")
            or self.body.get("nit_empresa")
            or ""
        ).strip()


class ErrorHTTP(Exception):
    def __init__(self, mensaje: str, codigo: int = 400):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo


def validar_sesion_agw(ctx: ContextoPeticion, modulo: str = "ventas", requerir_nit: bool = True) -> dict:
    """
    Delega el 100% de la autenticación, permisos de rol y vinculación de empresa
    al servidor AGW oficial del equipo de Login (MS-01 en puerto 8000).
    """
    token = ctx.token
    nit = ctx.nit_empresa

    if not token:
        raise ErrorHTTP("Acceso denegado: token de sesión no proporcionado.", 401)
    if requerir_nit and not nit:
        raise ErrorHTTP("El NIT de la empresa (X-Nit-Empresa) es obligatorio.", 400)

    cuerpo_agw = {
        "token": token,
        "modulo": modulo,
        "nit": nit,
    }

    req = Request(
        URL_AGW,
        data=json.dumps(cuerpo_agw).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(req, timeout=5) as resp:
            respuesta = json.loads(resp.read().decode("utf-8"))
    except HTTPError as err:
        try:
            detalle_json = json.loads(err.read().decode("utf-8", errors="ignore"))
            mensaje = detalle_json.get("error", "Acceso denegado por el servicio de Login.")
        except Exception:
            mensaje = "Acceso denegado por el servicio de Login."
        raise ErrorHTTP(mensaje, err.code) from err
    except URLError as err:
        raise ErrorHTTP(
            "El servicio oficial de Login/AGW (puerto 8000) no está disponible.", 503
        ) from err

    if not respuesta.get("ok"):
        raise ErrorHTTP(
            respuesta.get("error", "Sesión inválida o sin permisos."),
            int(respuesta.get("codigo", 401)),
        )

    return {
        "id_usuario": respuesta.get("id_usuario"),
        "nit_empresa": (
            respuesta.get("nit_autorizado")
            or respuesta.get("nit")
            or respuesta.get("nit_empresa")
            or nit
        ),
        "rol": respuesta.get("rol_en_empresa") or respuesta.get("rol"),
        "autorizado_por": respuesta.get("autorizado_por")
            or str(respuesta.get("id_usuario")),
        "token_renovado": respuesta.get("token"),
    }


def obtener_id_usuario_empresa_activo(cursor, nit_empresa: str, id_usuario: str) -> str | None:
    nit = str(nit_empresa or "").strip()
    usuario = str(id_usuario or "").strip()
    if not nit or not usuario:
        return None

    cursor.execute(
        """
        SELECT id_usuario_empresa
        FROM usuarios_empresas
        WHERE nit = %s AND id_usuario = %s AND estado = 'ACTIVO'
        LIMIT 1
        """,
        (nit, usuario),
    )
    vinculo = cursor.fetchone()
    if not isinstance(vinculo, dict):
        return None
    id_vinculo = str(vinculo.get("id_usuario_empresa") or "").strip()
    return id_vinculo or None


class EnrutadorHTTP:
    def __init__(self):
        self._rutas: list[tuple[str, re.Pattern, callable]] = []

    def ruta(self, metodo: str, patron: str):
        regex_str = "^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", patron) + "$"
        regex = re.compile(regex_str)

        def decorador(func):
            self._rutas.append((metodo.upper(), regex, func))
            return func

        return decorador

    def incluir(self, otro: "EnrutadorHTTP") -> None:
        self._rutas.extend(otro._rutas)

    def despachar(self, ctx: ContextoPeticion) -> tuple[int, dict]:
        for metodo, regex, handler in self._rutas:
            if metodo == ctx.metodo:
                match = regex.match(ctx.ruta)
                if match:
                    ctx.params = match.groupdict()
                    resultado = handler(ctx)
                    codigo = resultado.get("codigo", 200) if isinstance(resultado, dict) else 200
                    return codigo, resultado
        return 404, {"ok": False, "codigo": 404, "error": f"Ruta no encontrada: {ctx.metodo} {ctx.ruta}"}


def iniciar_servidor_modulo(
    nombre_servicio: str,
    enrutador: EnrutadorHTTP,
    env_host: str,
    env_puerto: str,
    puerto_defecto: int,
) -> None:
    host = os.getenv(env_host, "0.0.0.0")
    puerto = int(os.getenv(env_puerto, str(puerto_defecto)))

    class ManejadorHTTP(BaseHTTPRequestHandler):
        def _enviar_cors(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Nit-Empresa")

        def _responder_json(self, codigo: int, payload: dict):
            cuerpo = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self._enviar_cors()
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_OPTIONS(self):
            self.send_response(204)
            self._enviar_cors()
            self.end_headers()

        def _procesar(self, metodo: str):
            parsed = urlparse(self.path)
            query = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}
            longitud = int(self.headers.get("Content-Length", 0))
            body = {}
            if longitud > 0:
                raw = self.rfile.read(longitud).decode("utf-8", errors="ignore")
                try:
                    body = json.loads(raw) if raw.strip() else {}
                except json.JSONDecodeError:
                    self._responder_json(400, {"ok": False, "error": "JSON malformado en el cuerpo."})
                    return

            ctx = ContextoPeticion(
                metodo=metodo,
                ruta=parsed.path,
                headers=dict(self.headers.items()),
                query=query,
                body=body if isinstance(body, dict) else {},
            )
            try:
                codigo, respuesta = enrutador.despachar(ctx)
            except ErrorHTTP as err:
                codigo = err.codigo
                respuesta = {
                    "ok": False,
                    "codigo": err.codigo,
                    "error": err.mensaje,
                }
            except Exception:
                traceback.print_exc()
                codigo = 500
                respuesta = {
                    "ok": False,
                    "codigo": 500,
                    "error": f"Error interno inesperado en '{nombre_servicio}'.",
                }
            self._responder_json(codigo, respuesta)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._enviar_cors()
            self.end_headers()

        def do_GET(self) -> None:
            self._procesar("GET")

        def do_POST(self) -> None:
            self._procesar("POST")

        def do_PUT(self) -> None:
            self._procesar("PUT")

        def do_PATCH(self) -> None:
            self._procesar("PATCH")

        def do_DELETE(self) -> None:
            self._procesar("DELETE")

    ManejadorHTTP.__name__ = f"Manejador_{nombre_servicio}"
    servidor = ThreadingHTTPServer((host, puerto), ManejadorHTTP)
    print(f"Servidor '{nombre_servicio}' activo en http://{host}:{puerto}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print(f"\nApagando servidor '{nombre_servicio}' de forma segura...")
        servidor.server_close()