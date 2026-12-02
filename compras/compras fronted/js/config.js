// js/config.js
export const API_COMPRAS = Object.freeze({
    URL_BASE: "http://127.0.0.1:8001/compras",
    TIEMPO_ESPERA: 10000,
    MAX_BYTES_PETICION: 65536,
    RUTAS: Object.freeze({
        SALUD: "/salud",
        PROVEEDORES: "/proveedores",
        PRODUCTOS_SERVICIOS: "/productos-servicios",
        FACTURAS: "/facturas",
        NOTAS_CONTABLES: "/notas-contables"
    }),
    METODOS: Object.freeze({
        GET: "GET",
        POST: "POST",
        PATCH: "PATCH"
    }),
    CABECERAS: Object.freeze({
        "Content-Type": "application/json",
        "Accept": "application/json"
    })
});

export const CONFIG_SESION_COMPRAS = Object.freeze({
    URL_VERIFICAR_ACCESO: "http://127.0.0.1:8000/agw/verificar-acceso",
    MODULO: "compras",
    CLAVES: Object.freeze({
        TOKEN: "token_agw",
        TOKEN_ALTERNATIVO: "token",
        USUARIO: "usuario_agw",
        USUARIO_ALTERNATIVO: "usuario",
        EMPRESAS: "empresas_agw",
        EMPRESA_ACTIVA: "empresa_activa_agw"
    })
});