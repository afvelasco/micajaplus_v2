(function () {
    "use strict";

    window.MI_CAJA_API_BASES = Object.freeze({
        entrada: "/x",
        agw: "/agw",
        compras: "/api/v1/compras",
        clientes: "/api/v1/clientes",
        ventas: "/api/v1/ventas"
    });

    const URL_BASE = "/api/v1/compras";

    function leerPrimerValor(claves) {
        for (const clave of claves) {
            const valor = sessionStorage.getItem(clave) || localStorage.getItem(clave);
            if (valor && String(valor).trim()) return String(valor).trim();
        }
        return "";
    }

    function obtenerTokenSesion() {
        const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ""));
        const tokenHash = hashParams.get("token") || "";
        if (tokenHash) {
            sessionStorage.setItem("token", tokenHash);
            sessionStorage.setItem("token_agw", tokenHash);
            window.history.replaceState({}, "", window.location.pathname + window.location.search);
        }

        const token = leerPrimerValor(["token_agw", "token", "micajaplus.token", "micajaplus_token"]);
        if (!token) return "";
        try {
            return String(token || "").trim();
        } catch (error) {
            return "";
        }
    }

    function obtenerNitEmpresaActiva() {
        const session = window.AppAPI && window.AppAPI.session;
        if (session && typeof session.getNit === "function") {
            const nitApp = String(session.getNit() || "").trim();
            if (nitApp) return nitApp;
        }
        const nit = leerPrimerValor([
            "id_empresa_activa",
            "empresa_activa_agw",
            "micajaplus.nit",
            "micajaplus_nit_empresa"
        ]);
        return /^\d{1,11}$/.test(nit) ? nit : "";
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

    async function verificarSesionCompras() {
        const token = obtenerTokenSesion();
        const nit = obtenerNitEmpresaActiva();
        if (!token) return false;

        try {
            const respuesta = await fetch("/agw/verificar-acceso", {
                method: "POST",
                credentials: "include",
                cache: "no-store",
                headers: {
                    "Accept": "application/json",
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ token, modulo: "compras", nit })
            });
            const resultado = await respuesta.json();
            if (!respuesta.ok || !resultado.ok) return false;

            if (resultado.token) {
                sessionStorage.setItem("token", resultado.token);
                sessionStorage.setItem("token_agw", resultado.token);
            }
            const nitAutorizado = String(resultado.nit_autorizado || resultado.nit || "").trim();
            if (/^\d{1,11}$/.test(nitAutorizado)) {
                sessionStorage.setItem("id_empresa_activa", nitAutorizado);
                sessionStorage.setItem("empresa_activa_agw", nitAutorizado);
            }
            return true;
        } catch (error) {
            return false;
        }
    }

    async function peticionCompras(ruta, opciones = {}) {
        const metodo = opciones.metodo || "GET";
        const parametros = opciones.parametros || {};
        const datos = opciones.datos || null;

        const token = obtenerTokenSesion();
        if (!token) throw new Error("Sesion no iniciada o token expirado.");

        const url = new URL(URL_BASE + ruta, window.location.origin);
        url.searchParams.set("token", token);
        Object.entries(parametros).forEach(([clave, valor]) => {
            if (valor !== null && valor !== undefined && String(valor).trim() !== "") {
                url.searchParams.set(clave, String(valor).trim());
            }
        });

        const headers = {
            "Accept": "application/json"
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
            err.datos = resultado || null;
            throw err;
        }
        return resultado;
    }

    window.ComprasDatosAPI = Object.freeze({
        URL_BASE,
        obtenerNitEmpresaActiva,
        obtenerTokenSesion,
        verificarSesion: verificarSesionCompras,
        formatearCOP,
        peticion: peticionCompras
    });
})();
