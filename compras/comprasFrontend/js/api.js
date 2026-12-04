
import { API_COMPRAS, CONFIG_SESION_COMPRAS } from "./config.js";
import { ESTADO_COMPRAS } from "./state.js";
export class ErrorAPI extends Error {
    constructor(mensaje, codigo = 0, detalles = null) {
        super(mensaje);
        this.name = "ErrorAPI";
        this.codigo = codigo;
        this.detalles = detalles;
    }
}

export function construirURL(ruta, parametros = {}) {
    if (typeof ruta !== "string" || !ruta.startsWith("/")) {
        throw new ErrorAPI("La ruta de la API no es valida.");
    }
    const url_base = new URL(API_COMPRAS.URL_BASE);
    const url = new URL(`${API_COMPRAS.URL_BASE}${ruta}`);
    if (url.origin !== url_base.origin || !url.pathname.startsWith(`${url_base.pathname}/`)) {
        throw new ErrorAPI("La ruta no pertenece a la API de compras.");
    }
    for (const [clave, valor] of Object.entries(parametros)) {
        if (valor !== null && valor !== undefined && valor !== "") {
            url.searchParams.set(clave, String(valor));
        }
    }
    return url.toString();
}

export function construirCabeceras(autenticacion = true, datos = null) {
    const cabeceras = { ...API_COMPRAS.CABECERAS };
    if (datos === null) {
        delete cabeceras["Content-Type"];
    }
    if (autenticacion) {
        const token = ESTADO_COMPRAS.sesion.token;
        if (typeof token !== "string" || !token.trim()) {
            throw new ErrorAPI("No existe una sesion activa.", 401);
        }
        cabeceras["Authorization"] = `Bearer ${token.trim()}`;
    }
    return cabeceras;
}

export async function solicitarAPI(ruta, opciones = {}) {
    const {
        metodo = API_COMPRAS.METODOS.GET,
        parametros = {},
        datos = null,
        autenticacion = true,
        controlador = null
    } = opciones;

    if (!Object.values(API_COMPRAS.METODOS).includes(metodo)) {
        throw new ErrorAPI(`Metodo HTTP no permitido: ${metodo}`);
    }
    if (metodo === API_COMPRAS.METODOS.GET && datos !== null) {
        throw new ErrorAPI("Una peticion GET no debe contener un cuerpo.");
    }
    if (metodo !== API_COMPRAS.METODOS.GET && (datos === null || typeof datos !== "object" || Array.isArray(datos))) {
        throw new ErrorAPI("La peticion requiere un objeto JSON valido.");
    }

    const url = construirURL(ruta, parametros);
    const cabeceras = construirCabeceras(autenticacion, datos);
    let cuerpo = null;

    if (datos !== null) {
        try {
            cuerpo = JSON.stringify(datos);
        } catch (error) {
            throw new ErrorAPI("No fue posible convertir los datos a JSON.");
        }
    }

    if (cuerpo !== null && new TextEncoder().encode(cuerpo).length > API_COMPRAS.MAX_BYTES_PETICION) {
        throw new ErrorAPI("Los datos enviados superan el limite de 64 KiB.", 413);
    }

    const control_peticion = controlador || new AbortController();
    let tiempo_agotado = false;
    const temporizador = setTimeout(() => {
        if (!control_peticion.signal.aborted) {
            tiempo_agotado = true;
            control_peticion.abort();
        }
    }, API_COMPRAS.TIEMPO_ESPERA);

    const configuracion = {
        method: metodo,
        headers: cabeceras,
        signal: control_peticion.signal,
        credentials: "omit",
        redirect: "error",
        cache: "no-store"
    };

    if (cuerpo !== null) {
        configuracion.body = cuerpo;
    }

    try {
        const respuesta = await fetch(url, configuracion);
        let resultado;
        try {
            resultado = await respuesta.json();
        } catch (error) {
            if (error.name !== "SyntaxError") throw error;
            throw new ErrorAPI("El servidor no devolvio una respuesta JSON valida.", respuesta.status);
        }

        if (resultado === null || typeof resultado !== "object" || Array.isArray(resultado)) {
            throw new ErrorAPI("La estructura de la respuesta no es valida.", respuesta.status);
        }
        if (!respuesta.ok || resultado.ok !== true) {
            const mensaje = typeof resultado.error === "string"
                ? resultado.error
                : typeof resultado.mensaje === "string"
                    ? resultado.mensaje
                    : `Error HTTP ${respuesta.status}`;
            throw new ErrorAPI(mensaje, respuesta.status, resultado);
        }
        return resultado;
    } catch (error) {
        if (tiempo_agotado) throw new ErrorAPI("El servidor supero el tiempo maximo de espera.", 408);
        if (error.name === "AbortError" || error instanceof ErrorAPI) throw error;
        if (error instanceof TypeError) throw new ErrorAPI("No fue posible establecer comunicacion con el servidor de compras.");
        throw error;
    } finally {
        clearTimeout(temporizador);
    }
}

export async function verificarServidorCompras() {
    return solicitarAPI(API_COMPRAS.RUTAS.SALUD, { autenticacion: false });
}

export function recuperarSesionCompras() {
    const claves = CONFIG_SESION_COMPRAS.CLAVES;
    let token, usuario, empresas, nit_activo;
    try {
        token = sessionStorage.getItem(claves.TOKEN) || sessionStorage.getItem(claves.TOKEN_ALTERNATIVO);
        const datos_usuario = sessionStorage.getItem(claves.USUARIO) || sessionStorage.getItem(claves.USUARIO_ALTERNATIVO);
        usuario = JSON.parse(datos_usuario || "null");
        empresas = JSON.parse(sessionStorage.getItem(claves.EMPRESAS) || "[]");
        nit_activo = sessionStorage.getItem(claves.EMPRESA_ACTIVA);
    } catch (error) {
        throw new ErrorAPI("No fue posible recuperar la sesion del AGW.", 401);
    }

    if (typeof token !== "string" || !token.trim()) throw new ErrorAPI("Debe iniciar sesion para acceder a compras.", 401);
    if (!usuario || typeof usuario !== "object" || Array.isArray(usuario) || !usuario.id_usuario) {
        throw new ErrorAPI("La informacion del usuario no es valida.", 401);
    }
    if (!Array.isArray(empresas) || empresas.length === 0) throw new ErrorAPI("El usuario no tiene empresas asignadas.", 403);

    const empresas_activas = empresas.filter(empresa => empresa && empresa.nit && empresa.estado_asignacion === "ACTIVO");
    if (empresas_activas.length === 0) throw new ErrorAPI("El usuario no tiene empresas activas.", 403);

    nit_activo = String(nit_activo || "").trim();
    if (!nit_activo && empresas_activas.length === 1) nit_activo = String(empresas_activas[0].nit).trim();
    if (!nit_activo) throw new ErrorAPI("Debe seleccionar una empresa antes de ingresar a compras.", 403);

    const empresa = empresas_activas.find(registro => String(registro.nit).trim() === nit_activo);
    if (!empresa) {
        sessionStorage.removeItem(claves.EMPRESA_ACTIVA);
        throw new ErrorAPI("La empresa seleccionada no esta asignada o activa.", 403);
    }

    ESTADO_COMPRAS.sesion = {
        token: token.trim(),
        usuario,
        nit_empresa: nit_activo,
        nombre_empresa: empresa.nombre_comercial || empresa.razon_social || `Empresa ${nit_activo}`,
        rol_en_empresa: empresa.rol_en_empresa || null
    };

    console.info("MiCaja+ | Informacion local de sesion recuperada.");
    return ESTADO_COMPRAS.sesion;
}

export async function verificarAccesoCompras() {
    const { token, nit_empresa, usuario } = ESTADO_COMPRAS.sesion;
    if (!token || !nit_empresa || !usuario) throw new ErrorAPI("No existe una sesion o empresa seleccionada.", 401);

    const controlador = new AbortController();
    const temporizador = setTimeout(() => controlador.abort(), API_COMPRAS.TIEMPO_ESPERA);

    try {
        const respuesta = await fetch(CONFIG_SESION_COMPRAS.URL_VERIFICAR_ACCESO, {
            method: API_COMPRAS.METODOS.POST,
            headers: construirCabeceras(true, {}),
            body: JSON.stringify({ modulo: CONFIG_SESION_COMPRAS.MODULO, nit: nit_empresa }),
            signal: controlador.signal,
            credentials: "omit",
            redirect: "error",
            cache: "no-store"
        });
        const resultado = await respuesta.json();
        if (!respuesta.ok || resultado?.ok !== true) {
            throw new ErrorAPI(resultado?.error || "El AGW denego el acceso a compras.", respuesta.status, resultado);
        }
        if (String(resultado.nit_autorizado || "").trim() !== nit_empresa) throw new ErrorAPI("El AGW no autorizo la empresa seleccionada.", 403);
        if (String(resultado.id_usuario || "") !== String(usuario.id_usuario)) throw new ErrorAPI("El usuario no coincide con la identidad autorizada.", 401);

        ESTADO_COMPRAS.sesion.rol_en_empresa = resultado.rol_en_empresa || null;
        if (resultado.nombre) ESTADO_COMPRAS.sesion.usuario.nombre = resultado.nombre;

        sessionStorage.setItem(CONFIG_SESION_COMPRAS.CLAVES.EMPRESA_ACTIVA, nit_empresa);
        console.info("MiCaja+ | Acceso autorizado por el AGW.");
        return resultado;
    } catch (error) {
        if (error instanceof ErrorAPI) throw error;
        if (error.name === "AbortError") throw new ErrorAPI("El AGW supero el tiempo maximo de espera.", 408);
        if (error instanceof SyntaxError) throw new ErrorAPI("El AGW devolvio una respuesta JSON invalida.", 502);
        if (error instanceof TypeError) throw new ErrorAPI("No fue posible establecer comunicacion con el AGW.", 503);
        throw error;
    } finally {
        clearTimeout(temporizador);
    }
}