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
    const RUTA_LOGIN = "/x/l";
    const RUTA_SELECTOR_EMPRESA = "/dashboard_principal.html";

    function ocultarDocumento() {
        if (document.documentElement) {
            document.documentElement.style.visibility = "hidden";
        }
    }

    function mostrarDocumento() {
        if (document.documentElement) {
            document.documentElement.style.visibility = "visible";
        }
    }

    function limpiarSesionLocal() {
        [
            "token",
            "token_agw",
            "usuario",
            "usuario_agw",
            "empresas_agw",
            "empresa_activa_agw",
            "id_empresa_activa",
            "rol_compras",
            "rol_global_agw",
            "micajaplus.token",
            "micajaplus_token",
            "micajaplus.nit",
            "micajaplus_nit_empresa"
        ].forEach(clave => {
            sessionStorage.removeItem(clave);
            localStorage.removeItem(clave);
        });
    }

    function redirigirALogin() {
        const retorno = encodeURIComponent(window.location.href);
        window.location.replace(`${RUTA_LOGIN}?return_to=${retorno}`);
    }

    function redirigirASelectorEmpresa() {
        window.location.replace(RUTA_SELECTOR_EMPRESA);
    }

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
            if (/^\d{1,11}$/.test(nitApp)) return nitApp;
        }
        const nit = leerPrimerValor([
            "id_empresa_activa",
            "empresa_activa_agw",
            "micajaplus.nit",
            "micajaplus_nit_empresa"
        ]);
        return /^\d{1,11}$/.test(nit) ? nit : "";
    }

    function leerRolDesdeUsuarioAlmacenado() {
        for (const clave of ["usuario_agw", "usuario"]) {
            const crudo = sessionStorage.getItem(clave) || localStorage.getItem(clave);
            if (!crudo) continue;
            try {
                const parsed = JSON.parse(crudo);
                const rol = String(parsed?.rol || parsed?.rol_en_empresa || "").trim().toUpperCase();
                if (rol) return rol;
            } catch {
                /* noop */
            }
        }
        return "";
    }

    function obtenerRolActual() {
        const rolVerificado = String(sessionStorage.getItem("rol_compras") || "").trim().toUpperCase();
        if (rolVerificado) return rolVerificado;

        const nitActivo = obtenerNitEmpresaActiva();
        const empresasRaw = sessionStorage.getItem("empresas_agw") || localStorage.getItem("empresas_agw");
        if (nitActivo && empresasRaw) {
            try {
                const lista = JSON.parse(empresasRaw);
                if (Array.isArray(lista)) {
                    const encontrada = lista.find(e => String(e?.nit || "").trim() === nitActivo);
                    const rolEmp = String(encontrada?.rol_en_empresa || encontrada?.rol || "").trim().toUpperCase();
                    if (rolEmp) return rolEmp;
                }
            } catch {
                /* noop */
            }
        }

        return leerRolDesdeUsuarioAlmacenado();
    }

    function obtenerRolGlobal() {
        const rolGlobal = String(sessionStorage.getItem("rol_global_agw") || "").trim().toUpperCase();
        if (rolGlobal) return rolGlobal;
        return leerRolDesdeUsuarioAlmacenado() || obtenerRolActual();
    }

    function esContador() {
        return obtenerRolActual() === "CONTADOR";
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

    let promesaVerificacionSesion = null;

    async function ejecutarVerificacionSesionCompras() {
        const token = obtenerTokenSesion();
        if (!token) {
            redirigirALogin();
            return false;
        }

        const nit = obtenerNitEmpresaActiva();
        if (!nit) {
            redirigirASelectorEmpresa();
            return false;
        }

        try {
            const respuesta = await fetch("/agw/verificar-acceso", {
                method: "POST",
                credentials: "include",
                cache: "no-store",
                headers: {
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${encodeURIComponent(token)}`
                },
                body: JSON.stringify({ token, modulo: "compras", nit })
            });
            const resultado = await respuesta.json();
            const codigo = respuesta.status || Number(resultado && resultado.codigo);

            if (!respuesta.ok || !resultado || resultado.ok !== true) {
                if (codigo === 401) {
                    limpiarSesionLocal();
                    redirigirALogin();
                    return false;
                }
                window.alert(
                    (resultado && resultado.error) ||
                    "No tienes permisos para acceder al módulo de Compras en esta empresa."
                );
                redirigirASelectorEmpresa();
                return false;
            }

            if (resultado.token) {
                sessionStorage.setItem("token", resultado.token);
                sessionStorage.setItem("token_agw", resultado.token);
            }
            const nitAutorizado = String(resultado.nit_autorizado || resultado.nit || nit).trim();
            if (/^\d{1,11}$/.test(nitAutorizado)) {
                sessionStorage.setItem("id_empresa_activa", nitAutorizado);
                sessionStorage.setItem("empresa_activa_agw", nitAutorizado);
            }
            const rolGlobal = String(resultado.rol || resultado.rol_en_empresa || "").trim().toUpperCase();
            const rolEfectivo = String(resultado.rol_en_empresa || resultado.rol || "").trim().toUpperCase();
            if (rolEfectivo && !["CONTADOR", "AUXILIAR", "ALMACEN"].includes(rolEfectivo)) {
                window.alert(`El rol '${rolEfectivo}' en esta empresa no tiene autorización para operar en Compras.`);
                redirigirASelectorEmpresa();
                return false;
            }
            if (rolGlobal) {
                sessionStorage.setItem("rol_global_agw", rolGlobal);
            }
            if (rolEfectivo) {
                sessionStorage.setItem("rol_compras", rolEfectivo);
            }
            window.dispatchEvent(new CustomEvent("compras:sesion-verificada", {
                detail: { rol: rolEfectivo, rol_global: rolGlobal, nit: nitAutorizado }
            }));
            mostrarDocumento();
            return true;
        } catch (error) {
            window.alert("No fue posible validar la sesión de acceso a Compras.");
            redirigirALogin();
            return false;
        }
    }

    function verificarSesionCompras() {
        if (!promesaVerificacionSesion) {
            promesaVerificacionSesion = ejecutarVerificacionSesionCompras().finally(() => {
                promesaVerificacionSesion = null;
            });
        }
        return promesaVerificacionSesion;
    }

    async function peticionCompras(ruta, opciones = {}) {
        const metodo = opciones.metodo || "GET";
        const parametros = opciones.parametros || {};
        const datos = opciones.datos || null;

        const token = obtenerTokenSesion();
        if (!token) {
            redirigirALogin();
            throw new Error("Sesion no iniciada o token expirado.");
        }

        const nit = obtenerNitEmpresaActiva();
        if (!nit) {
            redirigirASelectorEmpresa();
            throw new Error("Debe seleccionar una empresa activa antes de ingresar a compras.");
        }

        const url = new URL(URL_BASE + ruta, window.location.origin);
        url.searchParams.set("nit_empresa", nit);
        Object.entries(parametros).forEach(([clave, valor]) => {
            if (valor !== null && valor !== undefined && String(valor).trim() !== "") {
                url.searchParams.set(clave, String(valor).trim());
            }
        });

        const headers = {
            "Accept": "application/json",
            "Authorization": `Bearer ${encodeURIComponent(token)}`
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
            if (respuesta.status === 401) {
                limpiarSesionLocal();
                redirigirALogin();
            } else if (respuesta.status === 403 && resultado && resultado.redirigir_a) {
                redirigirASelectorEmpresa();
            }
            const mensaje = (resultado && (resultado.error || resultado.mensaje)) || `Error HTTP ${respuesta.status}`;
            const err = new Error(mensaje);
            err.codigo = respuesta.status;
            err.datos = resultado || null;
            throw err;
        }
        return resultado;
    }

    ocultarDocumento();
    if (!obtenerTokenSesion()) {
        redirigirALogin();
    } else if (!obtenerNitEmpresaActiva()) {
        redirigirASelectorEmpresa();
    } else {
        verificarSesionCompras();
    }

    window.ComprasDatosAPI = Object.freeze({
        URL_BASE,
        obtenerNitEmpresaActiva,
        obtenerTokenSesion,
        obtenerRolActual,
        obtenerRolGlobal,
        esContador,
        verificarSesion: verificarSesionCompras,
        formatearCOP,
        peticion: peticionCompras
    });
})();
