(function () {
    "use strict";

    const URL_BASE = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.compras) || "http://127.0.0.1:8001/compras";

    function obtenerTokenSesion() {
        return (
            sessionStorage.getItem("token_agw") ||
            sessionStorage.getItem("token") ||
            "sesion-local-dev"
        ).trim();
    }

    function obtenerNitEmpresaActiva() {
        const session = window.AppAPI && window.AppAPI.session;
        if (session && typeof session.getNit === "function") {
            const nitApp = String(session.getNit() || "").trim();
            if (nitApp) return nitApp;
        }
        return (
            sessionStorage.getItem("empresa_activa_agw") ||
            sessionStorage.getItem("id_empresa_activa") ||
            ""
        ).trim();
    }

    function formatearCOP(valor) {
        const numero = Number(valor || 0);
        if (!Number.isFinite(numero)) return "$ 0,00";
        return new Intl.NumberFormat("es-CO", {
            style: "currency",
            currency: "COP",
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }).format(numero);
    }

    async function peticionCompras(ruta, opciones = {}) {
        const metodo = opciones.metodo || "GET";
        const parametros = opciones.parametros || {};
        const datos = opciones.datos || null;

        const url = new URL(`${URL_BASE}${ruta}`);
        Object.entries(parametros).forEach(([clave, valor]) => {
            if (valor !== null && valor !== undefined && String(valor).trim() !== "") {
                url.searchParams.set(clave, String(valor).trim());
            }
        });

        const headers = {
            "Accept": "application/json",
            "Authorization": `Bearer ${obtenerTokenSesion()}`
        };
        const config = {
            method: metodo,
            headers,
            cache: "no-store"
        };
        if (datos !== null) {
            headers["Content-Type"] = "application/json; charset=utf-8";
            config.body = JSON.stringify(datos);
        }

        const respuesta = await fetch(url.toString(), config);
        const resultado = await respuesta.json();
        if (!respuesta.ok || !resultado || resultado.ok !== true) {
            const mensaje = (resultado && (resultado.error || resultado.mensaje)) || `Error HTTP ${respuesta.status}`;
            const err = new Error(mensaje);
            err.codigo = respuesta.status;
            throw err;
        }
        return resultado;
    }

    window.ComprasDatosAPI = Object.freeze({
        URL_BASE,
        obtenerNitEmpresaActiva,
        formatearCOP,
        peticion: peticionCompras
    });
})();
