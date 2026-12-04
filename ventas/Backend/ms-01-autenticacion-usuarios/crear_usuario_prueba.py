"""
Crea un usuario CONTADOR de prueba y lo vincula a una empresa YA existente.

Se guarda en la carpeta ms-01-autenticacion-usuarios (junto a servidor_agw.py) y se ejecuta:
    ../venv/Scripts/python.exe crear_usuario_prueba.py
"""
from configuracion import obtener_conexion
from modelos import UsuarioModelo, UsuarioEmpresaModelo
from seguridad import generar_hash_contrasena
from repositorios.usuario_repositorio import crear_usuario
from repositorios.empresa_asignacion_repo import asignar_usuario_a_empresa

# ====== EDITA ESTO ======
NIT_EMPRESA = "800765432"                       # un NIT que ya exista en la tabla empresas
ID_USUARIO = "USR00001"                # 6 a 9 caracteres
NOMBRE = "Usuario Contador de Prueba"  # minimo 15 caracteres
IDENTIFICACION = "1234567890"          # con esto haras login (6 a 15 caracteres)
CORREO = "usuario.contador.de.prueba.micaja@ejemplo-correo.com"  # minimo 50 caracteres
CONTRASENA = "Prueba2026*"
ID_ASIGNACION = "UE0000001"            # hasta 9 caracteres
# ========================


def listar_empresas():
    conexion = obtener_conexion()
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT nit, nombre_comercial, estado FROM empresas LIMIT 20")
        return cursor.fetchall()
    finally:
        cursor.close()
        conexion.close()


empresas = listar_empresas()
print("Empresas en la base de datos:", empresas if empresas else "NINGUNA")

if not empresas:
    raise SystemExit("\nNo hay empresas. Primero hay que crear una en la tabla 'empresas'.")
if NIT_EMPRESA not in [str(fila[0]) for fila in empresas]:
    raise SystemExit("\nEscribe en NIT_EMPRESA (arriba en este archivo) uno de los NIT de la lista.")

usuario = UsuarioModelo(
    id_usuario=ID_USUARIO, nombre=NOMBRE, identificacion=IDENTIFICACION,
    correo_electronico=CORREO, contrasena=generar_hash_contrasena(CONTRASENA),
    rol="CONTADOR", estado="ACTIVO", autorizado_por="sistema",
)
print("Usuario creado:", crear_usuario(usuario))

asignacion = UsuarioEmpresaModelo(
    id_usuario_empresa=ID_ASIGNACION, id_usuario=ID_USUARIO,
    nit=NIT_EMPRESA, rol="CONTADOR", estado="ACTIVO",
)
print("Vinculado a la empresa:", asignar_usuario_a_empresa(asignacion))
print("\nListo. Login -> identificacion:", IDENTIFICACION, "| contrasena:", CONTRASENA)