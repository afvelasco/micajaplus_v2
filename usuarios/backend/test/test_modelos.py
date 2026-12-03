import pytest
from modelos.usuario_modelo import UsuarioModelo
from modelos.usuario_empresa_modelo import UsuarioEmpresaModelo


def test_usuario_modelo_valido():
    usuario = UsuarioModelo(
        id_usuario="USR000001",
        nombre="Johan Rua",
        identificacion="1234567890",
        correo_electronico="johan@ejemplo.com",
        contrasena="hash_de_prueba_valido",
        rol="CONTADOR",
        estado="ACTIVO",
    )
    assert usuario.id_usuario == "USR000001"
    assert usuario.estado == "ACTIVO"


def test_usuario_modelo_es_inmutable():
    usuario = UsuarioModelo(
        id_usuario="USR000001",
        nombre="Johan Rua",
        identificacion="1234567890",
        correo_electronico="johan@ejemplo.com",
        contrasena="hash_de_prueba_valido",
        rol="CONTADOR",
    )
    with pytest.raises(Exception):
        usuario.nombre = "Otro Nombre"


def test_usuario_empresa_modelo_valido():
    vinculo = UsuarioEmpresaModelo(
        id_usuario_empresa="UE1234567",
        id_usuario="USR000001",
        nit="900123456",
        rol="CONTADOR",
        estado="ACTIVO",
    )
    assert vinculo.nit == "900123456"
    assert vinculo.estado == "ACTIVO"