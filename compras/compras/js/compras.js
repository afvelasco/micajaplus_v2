"use strict";

const API_COMPRAS = Object.freeze({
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

const ESTADO_COMPRAS = {
    // Informacion de la sesion activa
    sesion: {
        token: null,
        usuario: null,
        nit_empresa: null,
        nombre_empresa: null,
        rol_en_empresa: null
    },
    // Estado de la interfaz
    interfaz: {
        seccion_activa: "historial_compras",
        cargando: false,
        guardando: false,
        disponible: false
    },
    // Filtros del historial
    filtros: {
        busqueda: "",
        tipo: "",
        fecha_desde: "",
        fecha_hasta: ""
    },
    // Informacion obtenida del backend
    compras: [],
    proveedores: [],
    productos_servicios: [],
    cuentas_puc: [],
    // Registros seleccionados
    proveedor_seleccionado: null,
    compra_seleccionada: null,
    // Compra en proceso de registro
    nueva_compra: {
        id_compra: null,
        numero_factura: "",
        fecha_emision: "",
        fecha_vencimiento: "",
        forma_pago: null,
        metodo_pago: null,
        elementos: [],
        soporte: null
    },
    // Valores calculados
    totales: {
        subtotal: 0,
        iva: 0,
        retencion_fuente: 0,
        rete_iva: 0,
        rete_ica: 0,
        total_retenciones: 0,
        total_pagar: 0
    },
    // Informacion contable
    contabilidad: {
        movimientos: [],
        total_debe: 0,
        total_haber: 0,
        diferencia: 0,
        cuadrado: false
    },
    // Control de procesos asincronos
    control: {
        temporizador_proveedores: null,
        temporizador_busqueda: null,
        peticion_proveedores: null,
        peticion_historial: null,
        peticion_catalogo: null,
        peticion_detalle: null
    }
};

const DOM_COMPRAS = {
    // Barra superior
    barra_superior: {
        contenedor: document.getElementById("barra_superior"),
        nombre_empresa: document.getElementById("nombre_empresa")
    },
    // Navegacion
    navegacion: {
        btn_nueva_compra: document.getElementById("btn_nueva_compra"),
        btn_volver_historial: document.getElementById("btn_volver_historial"),
        btn_cancelar_compra: document.getElementById("btn_cancelar_compra")
    },
    // Filtros de busqueda
    filtros: {
        contenedor: document.getElementById("filtros_busqueda"),
        busqueda: document.getElementById("busqueda"),
        tipo: document.getElementById("filtro_tipo"),
        fecha_desde: document.getElementById("fecha_desde"),
        fecha_hasta: document.getElementById("fecha_hasta")
    },
    // Historial
    historial: {
        contenedor: document.getElementById("historial_compras"),
        encabezado: document.getElementById("agg_compras"),
        contador: document.getElementById("contador_compras"),
        estado: document.getElementById("estado_historial"),
        lista: document.getElementById("lista_compras"),
        plantilla: document.getElementById("plantilla_compra")
    },
    // Detalle de compra
    detalle: {
        contenedor: document.getElementById("detalle_compra"),
        contenido: document.getElementById("contenido_detalle_compra"),
        btn_cerrar: document.getElementById("btn_cerrar_detalle")
    },
    // Formulario de compra
    formulario: {
        contenedor: document.getElementById("nueva_compra"),
        formulario: document.getElementById("formulario_nueva_compra"),
        estado: document.getElementById("estado_formulario"),
        nit_empresa: document.getElementById("nit_empresa"),
        id_compra: document.getElementById("id_compra"),
        numero_factura: document.getElementById("numero_factura"),
        fecha_emision: document.getElementById("fecha_emision"),
        fecha_vencimiento: document.getElementById("fecha_vencimiento"),
        pago_contado: document.getElementById("pago_contado"),
        pago_credito: document.getElementById("pago_credito"),
        metodo_pago: document.getElementById("metodo_pago"),
        soporte: document.getElementById("soporte_compra"),
        btn_registrar: document.getElementById("btn_registrar_compra")
    },
    // Proveedores
    proveedores: {
        contenedor: document.getElementById("seleccion_proveedor"),
        buscador: document.getElementById("buscar_proveedor"),
        documento: document.getElementById("proveedor_documento"),
        lista: document.getElementById("lista_proveedores"),
        estado: document.getElementById("estado_proveedor")
    },
    // Productos y servicios
    items: {
        contenedor: document.getElementById("informacion_compra"),
        tabla: document.getElementById("tabla_items"),
        lista: document.getElementById("lista_items"),
        plantilla: document.getElementById("items"),
        estado_catalogo: document.getElementById("estado_catalogo"),
        btn_agregar: document.getElementById("btn_agregar_item")
    },
    // Retenciones tributarias
    retenciones: {
        contenedor: document.getElementById("seccion_retenciones"),
        activar: document.getElementById("activar_retenciones"),
        aplicables: document.getElementById("retenciones_aplicables"),
        aviso: document.getElementById("aviso_retenciones"),
        fuente: {
            aplicar: document.getElementById("aplicar_rte_fte"),
            informacion: document.getElementById("informacion_retencion_fuente"),
            porcentaje: document.getElementById("porcentaje_retencion_fuente"),
            valor: document.getElementById("valor_retencion_fuente")
        },
        iva: {
            aplicar: document.getElementById("aplicar_rte_iva"),
            informacion: document.getElementById("informacion_rte_iva"),
            porcentaje: document.getElementById("porcentaje_rte_iva"),
            valor: document.getElementById("valor_rte_iva")
        },
        ica: {
            aplicar: document.getElementById("aplicar_rte_ica"),
            informacion: document.getElementById("informacion_rte_ica"),
            porcentaje: document.getElementById("porcentaje_rte_ica"),
            valor: document.getElementById("valor_rte_ica")
        }
    },
    // Resumen de la compra
    resumen: {
        contenedor: document.getElementById("resumen_compra"),
        subtotal: document.getElementById("valor_subtotal"),
        iva: document.getElementById("valor_iva"),
        retenciones: document.getElementById("valor_total_retenciones"),
        total_pagar: document.getElementById("valor_total_pagar")
    },
    // Asiento contable
    contabilidad: {
        contenedor: document.getElementById("asiento_contable"),
        tabla: document.getElementById("tabla_asiento_contable"),
        lista: document.getElementById("lista_movimientos_contables"),
        plantilla: document.getElementById("plantilla_movimiento_contable"),
        total_debe: document.getElementById("total_debe"),
        total_haber: document.getElementById("total_haber"),
        estado: document.getElementById("estado_asiento")
    }
};

// 03.1. Selectores de elementos dinamicos
const SELECTORES_COMPRAS = Object.freeze({
    historial: Object.freeze({
        tarjeta: ".tarjeta_compra",
        proveedor: ".nombre_proveedor",
        id_compra: ".id_compra",
        fecha: ".fecha_compra",
        forma_pago: ".forma_pago",
        total: ".total_compra",
        btn_detalle: ".btn_detalle_compra"
    }),
    items: Object.freeze({
        fila: ".fila_item",
        id_elemento: ".id_elemento_factura",
        producto: ".selector_producto",
        descripcion: ".descripcion_compra",
        puc: ".puc",
        btn_buscar_puc: ".btn_buscar_puc",
        sugerencias_puc: ".lista_sugerencias_puc",
        cantidad: ".cantidad",
        unitario: ".unitario",
        iva: ".selector_iva",
        subtotal: ".valor_subtotal",
        btn_acciones: ".btn_acciones",
        lista_acciones: ".lista_acciones",
        btn_editar: ".accion_editar",
        btn_eliminar: ".accion_eliminar"
    }),
    contabilidad: Object.freeze({
        fila: ".fila_movimiento",
        codigo_cuenta: ".codigo_cuenta",
        nombre_cuenta: ".nombre_cuenta",
        nombre_tercero: ".nombre_tercero",
        debe: ".valor_debe",
        haber: ".valor_haber"
    })
});

// 03.2. Validar referencias al DOM
function validarReferenciasDOM() {
    const faltantes = [];
    function recorrerReferencias(objeto, ruta = "DOM_COMPRAS") {
        for (const [clave, valor] of Object.entries(objeto)) {
            const referencia = `${ruta}.${clave}`;
            if (valor instanceof Element) {
                continue;
            }
            if (valor === null || valor === undefined) {
                faltantes.push({
                    tipo: "Elemento HTML",
                    referencia
                });
            } else if (typeof valor === "object") {
                recorrerReferencias(valor, referencia);
            } else {
                faltantes.push({
                    tipo: "Referencia invalida",
                    referencia
                });
            }
        }
    }
    recorrerReferencias(DOM_COMPRAS);
    const plantillas = [
        {
            nombre: "historial",
            id: "plantilla_compra",
            elemento: DOM_COMPRAS.historial.plantilla,
            selectores: SELECTORES_COMPRAS.historial
        },
        {
            nombre: "items",
            id: "items",
            elemento: DOM_COMPRAS.items.plantilla,
            selectores: SELECTORES_COMPRAS.items
        },
        {
            nombre: "contabilidad",
            id: "plantilla_movimiento_contable",
            elemento: DOM_COMPRAS.contabilidad.plantilla,
            selectores: SELECTORES_COMPRAS.contabilidad
        }
    ];
    for (const plantilla of plantillas) {
        if (!(plantilla.elemento instanceof HTMLTemplateElement)) {
            faltantes.push({
                tipo: "Plantilla HTML",
                referencia: `#${plantilla.id}`
            });
            continue;
        }
        for (const [clave, selector] of Object.entries(plantilla.selectores)) {
            if (!plantilla.elemento.content.querySelector(selector)) {
                faltantes.push({
                    tipo: "Selector dinamico",
                    referencia: `SELECTORES_COMPRAS.${plantilla.nombre}.${clave}`,
                    selector,
                    plantilla: plantilla.id
                });
            }
        }
    }
    if (faltantes.length > 0) {
        console.error(`MiCaja+ | ${faltantes.length} referencias invalidas.`);
        console.table(faltantes);
        return false;
    }
    console.info("MiCaja+ | Referencias al DOM verificadas correctamente.");
    return true;
}

// 04.1. Clase personalizada de errores
class ErrorAPI extends Error {
    constructor(mensaje, codigo = 0, detalles = null) {
        super(mensaje);
        this.name = "ErrorAPI";
        this.codigo = codigo;
        this.detalles = detalles;
    }
}

// 04.2. Construir URL
function construirURL(ruta, parametros = {}) {
    if (typeof ruta !== "string" || !ruta.startsWith("/")) {
        throw new ErrorAPI("La ruta de la API no es valida.");
    }
    const url_base = new URL(API_COMPRAS.URL_BASE);
    const url = new URL(`${API_COMPRAS.URL_BASE}${ruta}`);
    if (
        url.origin !== url_base.origin ||
        !url.pathname.startsWith(`${url_base.pathname}/`)
    ) {
        throw new ErrorAPI("La ruta no pertenece a la API de compras.");
    }
    for (const [clave, valor] of Object.entries(parametros)) {
        if (valor !== null && valor !== undefined && valor !== "") {
            url.searchParams.set(clave, String(valor));
        }
    }
    return url.toString();
}

// 04.3. Construir cabeceras HTTP
function construirCabeceras(autenticacion = true, datos = null) {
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

// 04.4. Funcion central de comunicacion
async function solicitarAPI(ruta, opciones = {}) {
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
    if (
        metodo !== API_COMPRAS.METODOS.GET &&
        (datos === null || typeof datos !== "object" || Array.isArray(datos))
    ) {
        throw new ErrorAPI("La peticion requiere un objeto JSON valido.");
    }
    const url = construirURL(ruta, parametros);
    const cabeceras = construirCabeceras(autenticacion, datos);
    let cuerpo = null;
    if (datos !== null) {
        try {
            cuerpo = JSON.stringify(datos);
            if (typeof cuerpo !== "string") {
                throw new Error("JSON invalido.");
            }
        } catch (error) {
            throw new ErrorAPI("No fue posible convertir los datos a JSON.");
        }
    }
    if (
        cuerpo !== null &&
        new TextEncoder().encode(cuerpo).length > API_COMPRAS.MAX_BYTES_PETICION
    ) {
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
            if (error.name !== "SyntaxError") {
                throw error;
            }
            throw new ErrorAPI(
                "El servidor no devolvio una respuesta JSON valida.",
                respuesta.status
            );
        }
        if (
            resultado === null ||
            typeof resultado !== "object" ||
            Array.isArray(resultado)
        ) {
            throw new ErrorAPI("La estructura de la respuesta no es valida.", respuesta.status);
        }
        if (!respuesta.ok || resultado.ok !== true) {
            const mensaje =
                typeof resultado.error === "string"
                    ? resultado.error
                    : typeof resultado.mensaje === "string"
                        ? resultado.mensaje
                        : `Error HTTP ${respuesta.status}`;
            throw new ErrorAPI(mensaje, respuesta.status, resultado);
        }
        return resultado;
    } catch (error) {
        if (tiempo_agotado) {
            throw new ErrorAPI("El servidor supero el tiempo maximo de espera.", 408);
        }
        if (error.name === "AbortError" || error instanceof ErrorAPI) {
            throw error;
        }
        if (error instanceof TypeError) {
            throw new ErrorAPI("No fue posible establecer comunicacion con el servidor de compras.");
        }
        throw error;
    } finally {
        clearTimeout(temporizador);
    }
}

// 04.5. Verificar disponibilidad del servidor
async function verificarServidorCompras() {
    return solicitarAPI(API_COMPRAS.RUTAS.SALUD, {
        autenticacion: false
    });
}

// 05.1. Configuracion de la sesion AGW
const CONFIG_SESION_COMPRAS = Object.freeze({
    URL_VERIFICAR_ACCESO: "http://127.0.0.1:8000/agw/verificar-acceso",
    MODULO: "compras",
    CLAVES: Object.freeze({
        TOKEN: "token_agw",
        TOKEN_ALTERNATIVO: "token",
        USUARIO: "usuario_agw",
        USUARIO_ALTERNATIVO: "usuario",
        EMPRESAS: "empresas_agw",
        EMPRESA_ACTIVA: "empresa_activa_agw",
        EMPRESA_ACTIVA_EMPRESAS: "id_empresa_activa"
    })
});

// 05.2. Recuperar la sesion activa
function recuperarSesionCompras() {
    const claves = CONFIG_SESION_COMPRAS.CLAVES;
    let token, usuario, empresas, nit_activo;
    try {
        token = sessionStorage.getItem(claves.TOKEN)
            || sessionStorage.getItem(claves.TOKEN_ALTERNATIVO);
        const datos_usuario = sessionStorage.getItem(claves.USUARIO)
            || sessionStorage.getItem(claves.USUARIO_ALTERNATIVO);
        usuario = JSON.parse(datos_usuario || "null");
        empresas = JSON.parse(sessionStorage.getItem(claves.EMPRESAS) || "[]");
        nit_activo = sessionStorage.getItem(claves.EMPRESA_ACTIVA)
            || sessionStorage.getItem(claves.EMPRESA_ACTIVA_EMPRESAS);
    } catch (error) {
        throw new ErrorAPI("No fue posible recuperar la sesion del AGW.", 401);
    }
    if (typeof token !== "string" || !token.trim()) {
        throw new ErrorAPI("Debe iniciar sesion para acceder a compras.", 401);
    }
    if (!usuario || typeof usuario !== "object" || Array.isArray(usuario) || !usuario.id_usuario) {
        throw new ErrorAPI("La informacion del usuario no es valida.", 401);
    }
    if (!Array.isArray(empresas) || empresas.length === 0) {
        throw new ErrorAPI("El usuario no tiene empresas asignadas.", 403);
    }
    const empresas_activas = empresas.filter(empresa =>
        empresa && empresa.nit && empresa.estado_asignacion === "ACTIVO"
    );
    if (empresas_activas.length === 0) {
        throw new ErrorAPI("El usuario no tiene empresas activas.", 403);
    }
    nit_activo = String(nit_activo || "").trim();
    if (!nit_activo && empresas_activas.length === 1) {
        nit_activo = String(empresas_activas[0].nit).trim();
    }
    if (!nit_activo) {
        throw new ErrorAPI("Debe seleccionar una empresa antes de ingresar a compras.", 403);
    }
    const empresa = empresas_activas.find(registro =>
        String(registro.nit).trim() === nit_activo
    );
    if (!empresa) {
        sessionStorage.removeItem(claves.EMPRESA_ACTIVA);
        sessionStorage.removeItem(claves.EMPRESA_ACTIVA_EMPRESAS);
        throw new ErrorAPI("La empresa seleccionada no esta asignada o activa.", 403);
    }
    ESTADO_COMPRAS.sesion = {
        token: token.trim(),
        usuario,
        nit_empresa: nit_activo,
        nombre_empresa: empresa.nombre_comercial
            || empresa.razon_social
            || `Empresa ${nit_activo}`,
        rol_en_empresa: empresa.rol_en_empresa || null
    };
    console.info("MiCaja+ | Informacion local de sesion recuperada.");
    return ESTADO_COMPRAS.sesion;
}

// 05.3. Verificar acceso mediante el AGW
async function verificarAccesoCompras() {
    const { token, nit_empresa, usuario } = ESTADO_COMPRAS.sesion;
    if (!token || !nit_empresa || !usuario) {
        throw new ErrorAPI("No existe una sesion o empresa seleccionada.", 401);
    }
    const controlador = new AbortController();
    const temporizador = setTimeout(() => {
        controlador.abort();
    }, API_COMPRAS.TIEMPO_ESPERA);
    try {
        const respuesta = await fetch(CONFIG_SESION_COMPRAS.URL_VERIFICAR_ACCESO, {
            method: API_COMPRAS.METODOS.POST,
            headers: construirCabeceras(true, {}),
            body: JSON.stringify({
                modulo: CONFIG_SESION_COMPRAS.MODULO,
                nit: nit_empresa
            }),
            signal: controlador.signal,
            credentials: "omit",
            redirect: "error",
            cache: "no-store"
        });
        const resultado = await respuesta.json();
        if (!respuesta.ok || resultado?.ok !== true) {
            throw new ErrorAPI(
                resultado?.error || "El AGW denego el acceso a compras.",
                respuesta.status,
                resultado
            );
        }
        if (String(resultado.nit_autorizado || "").trim() !== nit_empresa) {
            throw new ErrorAPI("El AGW no autorizo la empresa seleccionada.", 403);
        }
        if (String(resultado.id_usuario || "") !== String(usuario.id_usuario)) {
            throw new ErrorAPI("El usuario no coincide con la identidad autorizada.", 401);
        }
        ESTADO_COMPRAS.sesion.rol_en_empresa = resultado.rol_en_empresa || null;
        if (resultado.nombre) {
            ESTADO_COMPRAS.sesion.usuario.nombre = resultado.nombre;
        }
        sessionStorage.setItem(
            CONFIG_SESION_COMPRAS.CLAVES.EMPRESA_ACTIVA,
            nit_empresa
        );
        sessionStorage.setItem(
            CONFIG_SESION_COMPRAS.CLAVES.EMPRESA_ACTIVA_EMPRESAS,
            nit_empresa
        );
        console.info("MiCaja+ | Acceso autorizado por el AGW.");
        return resultado;
    } catch (error) {
        if (error instanceof ErrorAPI) {
            throw error;
        }
        if (error.name === "AbortError") {
            throw new ErrorAPI("El AGW supero el tiempo maximo de espera.", 408);
        }
        if (error instanceof SyntaxError) {
            throw new ErrorAPI("El AGW devolvio una respuesta JSON invalida.", 502);
        }
        if (error instanceof TypeError) {
            throw new ErrorAPI("No fue posible establecer comunicacion con el AGW.", 503);
        }
        throw error;
    } finally {
        clearTimeout(temporizador);
    }
}

// 05.4. Obtener fecha local
function obtenerFechaLocal() {
    const fecha = new Date();
    const anio = fecha.getFullYear();
    const mes = String(fecha.getMonth() + 1).padStart(2, "0");
    const dia = String(fecha.getDate()).padStart(2, "0");
    return `${anio}-${mes}-${dia}`;
}

// 05.5. Formatear moneda
function formatearMoneda(valor) {
    if (valor === null || valor === undefined || valor === "") {
        return "—";
    }
    const monto = Number(valor);
    if (!Number.isFinite(monto)) {
        return "—";
    }
    return new Intl.NumberFormat("es-CO", {
        style: "currency",
        currency: "COP",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(monto);
}

// 05.6. Mostrar empresa activa
function mostrarEmpresaActiva() {
    const { nit_empresa, nombre_empresa } = ESTADO_COMPRAS.sesion;
    DOM_COMPRAS.barra_superior.nombre_empresa.textContent = nombre_empresa;
    DOM_COMPRAS.formulario.nit_empresa.value = nit_empresa;
}

// 05.7. Inicializar filtros
function inicializarFiltrosCompras() {
    ESTADO_COMPRAS.filtros = {
        busqueda: "",
        tipo: "",
        fecha_desde: "",
        fecha_hasta: ""
    };
    DOM_COMPRAS.filtros.busqueda.value = "";
    DOM_COMPRAS.filtros.tipo.value = "";
    DOM_COMPRAS.filtros.fecha_desde.value = "";
    DOM_COMPRAS.filtros.fecha_hasta.value = "";
}

// 05.8. Inicializar formulario
function inicializarFormularioCompra() {
    const fecha_actual = obtenerFechaLocal();
    const formulario = DOM_COMPRAS.formulario;
    formulario.formulario.reset();
    // Cancelar consultas anteriores
    clearTimeout(ESTADO_COMPRAS.control.temporizador_proveedores);
    ESTADO_COMPRAS.control.peticion_proveedores?.abort();
    ESTADO_COMPRAS.control.peticion_catalogo?.abort();
    ESTADO_COMPRAS.control.temporizador_proveedores = null;
    ESTADO_COMPRAS.control.peticion_proveedores = null;
    ESTADO_COMPRAS.control.peticion_catalogo = null;
    // Restablecer la compra
    ESTADO_COMPRAS.nueva_compra = {
        id_compra: null,
        numero_factura: "",
        fecha_emision: fecha_actual,
        fecha_vencimiento: fecha_actual,
        forma_pago: "CONTADO",
        metodo_pago: null,
        elementos: [],
        soporte: null
    };
    ESTADO_COMPRAS.proveedor_seleccionado = null;
    ESTADO_COMPRAS.proveedores = [];
    ESTADO_COMPRAS.productos_servicios = [];
    ESTADO_COMPRAS.cuentas_puc = [];
    // Restablecer campos del formulario
    formulario.nit_empresa.value = ESTADO_COMPRAS.sesion.nit_empresa || "";
    formulario.id_compra.value = "";
    formulario.numero_factura.value = "";
    formulario.fecha_emision.value = fecha_actual;
    formulario.fecha_vencimiento.value = fecha_actual;
    formulario.pago_contado.checked = true;
    formulario.pago_credito.checked = false;
    formulario.metodo_pago.value = "";
    formulario.soporte.value = "";
    // Limpiar proveedor
    DOM_COMPRAS.proveedores.buscador.value = "";
    DOM_COMPRAS.proveedores.buscador.setCustomValidity("");
    DOM_COMPRAS.proveedores.documento.value = "";
    DOM_COMPRAS.proveedores.lista.replaceChildren();
    DOM_COMPRAS.proveedores.lista.hidden = true;
    DOM_COMPRAS.proveedores.estado.textContent = "";
    // Limpiar productos y servicios
    DOM_COMPRAS.items.lista.replaceChildren();
    DOM_COMPRAS.items.estado_catalogo.textContent =
        "Selecciona un proveedor para cargar su catalogo.";
    // Deshabilitar funciones pendientes
    DOM_COMPRAS.items.btn_agregar.disabled = true;
    formulario.btn_registrar.disabled = true;
    formulario.numero_factura.disabled = true;
    formulario.soporte.disabled = true;
    DOM_COMPRAS.retenciones.activar.checked = false;
    DOM_COMPRAS.retenciones.activar.disabled = true;
    DOM_COMPRAS.retenciones.aplicables.disabled = true;
    formulario.estado.textContent = "";
}

// 05.9. Inicializar totales
function inicializarTotalesCompra() {
    ESTADO_COMPRAS.totales = {
        subtotal: 0,
        iva: 0,
        retencion_fuente: 0,
        rete_iva: 0,
        rete_ica: 0,
        total_retenciones: 0,
        total_pagar: 0
    };
    const valor_inicial = formatearMoneda(0);
    DOM_COMPRAS.resumen.subtotal.value = valor_inicial;
    DOM_COMPRAS.resumen.iva.value = valor_inicial;
    DOM_COMPRAS.resumen.retenciones.value = valor_inicial;
    DOM_COMPRAS.resumen.total_pagar.value = valor_inicial;
    const grupos = [
        DOM_COMPRAS.retenciones.fuente,
        DOM_COMPRAS.retenciones.iva,
        DOM_COMPRAS.retenciones.ica
    ];
    for (const retencion of grupos) {
        retencion.aplicar.checked = false;
        retencion.porcentaje.value = "0 %";
        retencion.valor.value = valor_inicial;
    }
}

// 05.10. Inicializar asiento contable
function inicializarAsientoContable() {
    ESTADO_COMPRAS.contabilidad = {
        movimientos: [],
        total_debe: 0,
        total_haber: 0,
        diferencia: 0,
        cuadrado: false
    };
    DOM_COMPRAS.contabilidad.lista.replaceChildren();
    DOM_COMPRAS.contabilidad.total_debe.value = formatearMoneda(0);
    DOM_COMPRAS.contabilidad.total_haber.value = formatearMoneda(0);
    DOM_COMPRAS.contabilidad.estado.textContent = "No existen movimientos contables.";
}

// 05.11. Preparar interfaz inicial
function prepararInterfazInicial() {
    ESTADO_COMPRAS.interfaz.seccion_activa = "historial_compras";
    ESTADO_COMPRAS.interfaz.guardando = false;
    ESTADO_COMPRAS.compras = [];
    ESTADO_COMPRAS.compra_seleccionada = null;
    DOM_COMPRAS.historial.contenedor.hidden = false;
    DOM_COMPRAS.historial.encabezado.hidden = false;
    DOM_COMPRAS.filtros.contenedor.hidden = false;
    DOM_COMPRAS.formulario.contenedor.hidden = true;
    DOM_COMPRAS.detalle.contenedor.hidden = true;
    DOM_COMPRAS.historial.lista.hidden = false;
    DOM_COMPRAS.historial.lista.replaceChildren();
    DOM_COMPRAS.detalle.contenido.replaceChildren();
    DOM_COMPRAS.historial.contador.textContent = "Documentos encontrados: 0";
    DOM_COMPRAS.historial.estado.textContent = "Inicializando modulo de compras...";
}

// 05.12. Controlar estado de carga
function establecerEstadoCarga(cargando, mensaje = "") {
    ESTADO_COMPRAS.interfaz.cargando = Boolean(cargando);
    DOM_COMPRAS.historial.estado.textContent = mensaje;
    DOM_COMPRAS.historial.contenedor.setAttribute("aria-busy", String(Boolean(cargando)));
    const deshabilitar = Boolean(cargando) || !ESTADO_COMPRAS.interfaz.disponible;
    DOM_COMPRAS.filtros.busqueda.disabled = deshabilitar;
    DOM_COMPRAS.filtros.tipo.disabled = deshabilitar;
    DOM_COMPRAS.filtros.fecha_desde.disabled = deshabilitar;
    DOM_COMPRAS.filtros.fecha_hasta.disabled = deshabilitar;
}

// 05.13. Controlar disponibilidad del modulo
function establecerDisponibilidadModulo(disponible) {
    ESTADO_COMPRAS.interfaz.disponible = Boolean(disponible);
    const boton = DOM_COMPRAS.navegacion.btn_nueva_compra;
    boton.setAttribute("aria-disabled", String(!disponible));
    boton.tabIndex = disponible ? 0 : -1;
    const deshabilitar = !disponible || ESTADO_COMPRAS.interfaz.cargando;
    DOM_COMPRAS.filtros.busqueda.disabled = deshabilitar;
    DOM_COMPRAS.filtros.tipo.disabled = deshabilitar;
    DOM_COMPRAS.filtros.fecha_desde.disabled = deshabilitar;
    DOM_COMPRAS.filtros.fecha_hasta.disabled = deshabilitar;
    if (!disponible) {
        DOM_COMPRAS.items.btn_agregar.disabled = true;
        DOM_COMPRAS.formulario.btn_registrar.disabled = true;
    }
}

// 05.14. Manejar errores de inicializacion
function manejarErrorInicializacion(error) {
    const mensaje = error.message || "No fue posible inicializar el modulo.";
    console.error("MiCaja+ | Error de inicializacion:", mensaje);
    establecerDisponibilidadModulo(false);
    establecerEstadoCarga(false, mensaje);
    if (error.codigo === 401 || error.codigo === 403) {
        ESTADO_COMPRAS.sesion = {
            token: null,
            usuario: null,
            nit_empresa: null,
            nombre_empresa: null,
            rol_en_empresa: null
        };
        DOM_COMPRAS.formulario.nit_empresa.value = "";
        DOM_COMPRAS.barra_superior.nombre_empresa.textContent = "MiCaja+";
    }
    DOM_COMPRAS.formulario.estado.textContent = mensaje;
}

// 05.15. Inicializacion principal
async function inicializarModuloCompras() {
    console.info("MiCaja+ | Inicializando modulo de compras.");

    if (ESTADO_COMPRAS.interfaz.cargando || ESTADO_COMPRAS.interfaz.disponible) {
        return false;
    }

    if (!validarReferenciasDOM()) {
        console.error("MiCaja+ | Error en la estructura del HTML.");
        if (DOM_COMPRAS.historial.estado) {
            DOM_COMPRAS.historial.estado.textContent = "Error en la estructura del modulo.";
        }
        if (DOM_COMPRAS.formulario.contenedor) {
            DOM_COMPRAS.formulario.contenedor.hidden = true;
        }
        if (DOM_COMPRAS.formulario.btn_registrar) {
            DOM_COMPRAS.formulario.btn_registrar.disabled = true;
        }
        DOM_COMPRAS.navegacion.btn_nueva_compra?.setAttribute("aria-disabled", "true");
        return false;
    }

    try {
        prepararInterfazInicial();
        establecerDisponibilidadModulo(false);
        establecerEstadoCarga(true, "Recuperando sesion del usuario...");
        recuperarSesionCompras();
        establecerEstadoCarga(true, "Verificando permisos de acceso...");
        await verificarAccesoCompras();
        establecerEstadoCarga(true, "Verificando servidor de compras...");
        await verificarServidorCompras();
        console.info("MiCaja+ | Servidor de compras disponible.");
        mostrarEmpresaActiva();
        inicializarFiltrosCompras();
        inicializarFormularioCompra();
        inicializarTotalesCompra();
        inicializarAsientoContable();
        establecerDisponibilidadModulo(true);
        establecerEstadoCarga(false, "Modulo preparado. Historial pendiente de cargar.");
        console.info("MiCaja+ | Modulo inicializado correctamente.");
        console.log("Empresa activa:", ESTADO_COMPRAS.sesion.nombre_empresa);
        console.log("Rol en la empresa:", ESTADO_COMPRAS.sesion.rol_en_empresa);
        return true;
    } catch (error) {
        manejarErrorInicializacion(error);
        return false;
    }
}

// 06.1. Cambiar seccion activa
function cambiarSeccionCompras(seccion) {
    const secciones_validas = [
        "historial_compras",
        "nueva_compra",
        "detalle_compra"
    ];
    if (!secciones_validas.includes(seccion)) {
        console.warn("MiCaja+ | Seccion no valida:", seccion);
        return false;
    }
    if (ESTADO_COMPRAS.interfaz.guardando) {
        return false;
    }
    if (seccion !== "historial_compras" && !ESTADO_COMPRAS.interfaz.disponible) {
        return false;
    }
    const es_historial = seccion === "historial_compras";
    const es_nueva_compra = seccion === "nueva_compra";
    const es_detalle = seccion === "detalle_compra";
    // Actualizar visibilidad
    DOM_COMPRAS.historial.contenedor.hidden = es_nueva_compra;
    DOM_COMPRAS.historial.encabezado.hidden = !es_historial;
    DOM_COMPRAS.filtros.contenedor.hidden = !es_historial;
    DOM_COMPRAS.historial.lista.hidden = es_detalle;
    DOM_COMPRAS.formulario.contenedor.hidden = !es_nueva_compra;
    DOM_COMPRAS.detalle.contenedor.hidden = !es_detalle;
    // Actualizar estado
    ESTADO_COMPRAS.interfaz.seccion_activa = seccion;
    window.scrollTo(0, 0);
    console.info("MiCaja+ | Seccion activa:", seccion);
    return true;
}

// 06.2. Comprobar cambios sin guardar
function existeCompraSinGuardar() {
    const compra = ESTADO_COMPRAS.nueva_compra;
    const formulario = DOM_COMPRAS.formulario;
    return (
        ESTADO_COMPRAS.proveedor_seleccionado !== null ||
        DOM_COMPRAS.proveedores.buscador.value.trim() !== "" ||
        DOM_COMPRAS.proveedores.documento.value !== "" ||
        compra.elementos.length > 0 ||
        DOM_COMPRAS.items.lista.querySelector(".fila_item") !== null ||
        formulario.numero_factura.value.trim() !== "" ||
        formulario.fecha_emision.value !== compra.fecha_emision ||
        formulario.fecha_vencimiento.value !== compra.fecha_vencimiento ||
        formulario.pago_credito.checked ||
        formulario.metodo_pago.value !== "" ||
        formulario.soporte.files.length > 0 ||
        DOM_COMPRAS.retenciones.activar.checked
    );
}

// 06.3. Mostrar formulario de nueva compra
function mostrarNuevaCompra() {
    if (!ESTADO_COMPRAS.interfaz.disponible) {
        return false;
    }
    if (ESTADO_COMPRAS.interfaz.cargando || ESTADO_COMPRAS.interfaz.guardando) {
        return false;
    }
    if (ESTADO_COMPRAS.interfaz.seccion_activa === "nueva_compra") {
        return true;
    }
    cerrarDetalleCompra(false);
    inicializarFormularioCompra();
    inicializarTotalesCompra();
    inicializarAsientoContable();
    if (cambiarSeccionCompras("nueva_compra")) {
        DOM_COMPRAS.proveedores.buscador.focus();
        return true;
    }
    return false;
}

// 06.4. Mostrar historial de compras
function mostrarHistorial() {
    if (ESTADO_COMPRAS.interfaz.guardando) {
        return false;
    }
    if (ESTADO_COMPRAS.interfaz.seccion_activa === "nueva_compra") {
        return cancelarCompra();
    }
    cerrarDetalleCompra(false);
    const resultado = cambiarSeccionCompras("historial_compras");
    if (resultado && ESTADO_COMPRAS.interfaz.disponible) {
        DOM_COMPRAS.navegacion.btn_nueva_compra.focus();
    }
    return resultado;
}

// 06.5. Cancelar nueva compra
function cancelarCompra() {
    if (ESTADO_COMPRAS.interfaz.guardando) {
        DOM_COMPRAS.formulario.estado.textContent =
            "Existe una operacion de registro en proceso.";
        return false;
    }
    if (ESTADO_COMPRAS.interfaz.seccion_activa !== "nueva_compra") {
        return false;
    }
    if (existeCompraSinGuardar()) {
        const confirmar = window.confirm(
            "La compra contiene informacion sin guardar. ¿Deseas cancelar el registro?"
        );
        if (!confirmar) {
            return false;
        }
    }
    inicializarFormularioCompra();
    inicializarTotalesCompra();
    inicializarAsientoContable();
    const resultado = cambiarSeccionCompras("historial_compras");
    if (resultado && ESTADO_COMPRAS.interfaz.disponible) {
        DOM_COMPRAS.navegacion.btn_nueva_compra.focus();
    }
    return resultado;
}

// 06.6. Mostrar seccion de detalle
function mostrarDetalleCompra() {
    if (!ESTADO_COMPRAS.interfaz.disponible) {
        return false;
    }
    if (ESTADO_COMPRAS.interfaz.seccion_activa === "nueva_compra") {
        return false;
    }
    if (cambiarSeccionCompras("detalle_compra")) {
        DOM_COMPRAS.detalle.btn_cerrar.focus();
        return true;
    }
    return false;
}

// 06.7. Cerrar detalle de compra
function cerrarDetalleCompra(volver_historial = true) {
    ESTADO_COMPRAS.control.peticion_detalle?.abort();
    ESTADO_COMPRAS.control.peticion_detalle = null;
    ESTADO_COMPRAS.compra_seleccionada = null;
    DOM_COMPRAS.detalle.contenido.replaceChildren();
    DOM_COMPRAS.detalle.contenedor.hidden = true;
    if (volver_historial) {
        return mostrarHistorial();
    }
    return true;
}

// 06.8. Eventos de navegacion
function inicializarEventosNavegacion() {
    DOM_COMPRAS.navegacion.btn_nueva_compra.addEventListener("click", evento => {
        evento.preventDefault();
        mostrarNuevaCompra();
    });
    DOM_COMPRAS.navegacion.btn_volver_historial.addEventListener("click", evento => {
        evento.preventDefault();
        mostrarHistorial();
    });
    DOM_COMPRAS.navegacion.btn_cancelar_compra.addEventListener("click", evento => {
        evento.preventDefault();
        cancelarCompra();
    });
    DOM_COMPRAS.detalle.btn_cerrar.addEventListener("click", evento => {
        evento.preventDefault();
        cerrarDetalleCompra();
    });
    // Impedir el envio nativo del formulario
    DOM_COMPRAS.formulario.formulario.addEventListener("submit", evento => {
        evento.preventDefault();
    });
}

async function ejecutarModuloCompras() {
    const inicializado = await inicializarModuloCompras();
    if (inicializado) {
        inicializarEventosNavegacion();
    } else {
        DOM_COMPRAS.navegacion.btn_nueva_compra?.addEventListener("click", evento => {
            evento.preventDefault();
        });
        DOM_COMPRAS.formulario.formulario?.addEventListener("submit", evento => {
            evento.preventDefault();
        });
    }
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", ejecutarModuloCompras, { once: true });
} else {
    ejecutarModuloCompras();
}

const btnNuevaCompra = document.querySelector("#btn_nueva_compra");
const btnVolverHistorial = document.querySelector("#btn_volver_historial");
const btnCancelarCompra = document.querySelector("#btn_cancelar_compra");

const nuevaCompra = document.querySelector("#nueva_compra");
const historialCompras = document.querySelector("#historial_compras");
const filtrosBusqueda = document.querySelector("#filtros_busqueda");
const aggCompras = document.querySelector("#agg_compras");

function mostrarNuevaCompra() {
    nuevaCompra.hidden = false;
    historialCompras.hidden = true;
    filtrosBusqueda.hidden = true;
    aggCompras.hidden = true;

    window.scrollTo(0, 0);
}

function mostrarHistorial() {
    nuevaCompra.hidden = true;
    historialCompras.hidden = false;
    filtrosBusqueda.hidden = false;
    aggCompras.hidden = false;

    window.scrollTo(0, 0);
}

btnNuevaCompra.addEventListener("click", (e) => {
    e.preventDefault();
    mostrarNuevaCompra();
});

btnVolverHistorial.addEventListener("click", (e) => {
    e.preventDefault();
    mostrarHistorial();
});

btnCancelarCompra.addEventListener("click", mostrarHistorial);