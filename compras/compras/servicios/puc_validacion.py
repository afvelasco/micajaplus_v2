from compras.repositorios.referencias_repo import obtener_subcuenta_puc
from compras.validadores import validar_texto_obligatorio


def validar_cuenta_con_subcuenta(codigo_cuenta: object, subcuenta: str | None) -> dict | None:
    """Valida que `codigo_cuenta` (PUC, 4 digitos) corresponda a la `subcuenta` indicada.

    La BD solo almacena la subcuenta; la cuenta se deriva de `subcuenta_puc.cod_cuenta`.
    Si no se envia `codigo_cuenta` no hay nada que validar.
    """
    if codigo_cuenta is None or (isinstance(codigo_cuenta, str) and not codigo_cuenta.strip()):
        return None

    codigo = validar_texto_obligatorio(codigo_cuenta, "codigo_cuenta", 1, 4)
    if subcuenta is None:
        return {
            "ok": False,
            "codigo": 400,
            "error": "Debe enviar la 'subcuenta' junto con 'codigo_cuenta'.",
        }

    info = obtener_subcuenta_puc(subcuenta)
    if not info:
        return {
            "ok": False,
            "codigo": 404,
            "error": f"La subcuenta PUC '{subcuenta}' no existe o esta INACTIVA.",
        }
    if str(info.get("cod_cuenta")) != codigo:
        return {
            "ok": False,
            "codigo": 400,
            "error": (
                f"La subcuenta '{subcuenta}' pertenece a la cuenta "
                f"'{info.get('cod_cuenta')}', no a '{codigo}'."
            ),
        }
    return None
