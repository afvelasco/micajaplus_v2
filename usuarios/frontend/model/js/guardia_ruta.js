(() => {
    "use strict";

    const API_AGW = "";
    const RUTA_LOGIN = "index.html";
    const CANAL_SESION = "micajaplus_sesion_unica";
    const CLAVE_EVENTO_LS = "agw_sesion_unica_evento";
    const INTERVALO_VERIFICACION_MS = 15000;

    const ID_PESTANA = (window.crypto && typeof window.crypto.randomUUID === "function")
        ? window.crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`;

    const PAGINAS_PUBLICAS = new Set([
        "",
        "index.html",
        "login.html",
        "recuperar.html",
        "codigo.html",
        "nuevacontra.html"
    ]);

    const MODULOS_POR_RUTA = [
        { clave: "empresas", modulo: "empresas" },
        { clave: "ventas", modulo: "ventas" },
        { clave: "compras", modulo: "compras" }
    ];

    const canal = typeof BroadcastChannel !== "undefined"
        ? new BroadcastChannel(CANAL_SESION)
        : null;

    let verificando = false;

    function obtenerArchivoActual() {
        return window.location.pathname.split("/").pop().toLowerCase();
    }

    function resolverModuloActual() {
        const ruta = window.location.pathname.toLowerCase();
        const coincidencia = MODULOS_POR_RUTA.find(({ clave }) => ruta.includes(clave));
        return coincidencia ? coincidencia.modulo : "usuarios";
    }

    function redirigir(destino = RUTA_LOGIN) {
        const rutaActual = window.location.pathname.toLowerCase();
        const destinoLimpio = (typeof destino === "string" && destino.trim())
            ? destino.trim()
            : RUTA_LOGIN;
        const destinoFinal = destinoLimpio.toLowerCase() === rutaActual
            ? RUTA_LOGIN
            : destinoLimpio;
        window.location.replace(destinoFinal);
    }

    function emitirEventoSesion(tipo) {
        const evento = { tipo, id: ID_PESTANA, ts: Date.now() };
        if (canal) {
            try { canal.postMessage(evento); } catch { /* noop */ }
        }
        try {
            localStorage.setItem(CLAVE_EVENTO_LS, JSON.stringify(evento));
        } catch { /* noop */ }
    }

    function expulsarPestana() {
        sessionStorage.clear();
        window.location.replace(RUTA_LOGIN);
    }

    function manejarEventoRemoto(evento) {
        if (!evento || typeof evento !== "object") return;
        if (PAGINAS_PUBLICAS.has(obtenerArchivoActual())) return;
        if (evento.tipo === "CERRAR_TODAS") {
            expulsarPestana();
            return;
        }
        if ((evento.tipo === "RECLAMAR_PESTANA" || evento.tipo === "NUEVA_SESION") && evento.id !== ID_PESTANA) {
            expulsarPestana();
        }
    }

    if (canal) {
        canal.addEventListener("message", (e) => manejarEventoRemoto(e.data));
    }
    window.addEventListener("storage", (e) => {
        if (e.key !== CLAVE_EVENTO_LS || !e.newValue) return;
        try {
            manejarEventoRemoto(JSON.parse(e.newValue));
        } catch { /* noop */ }
    });

    function vinoDesdeMismoOrigen() {
        if (!document.referrer) return false;
        try {
            return new URL(document.referrer).origin === window.location.origin;
        } catch {
            return false;
        }
    }

    async function validarSesionServidor() {
        if (verificando) return false;
        const token = sessionStorage.getItem("token_agw") || sessionStorage.getItem("token");
        if (!token) {
            expulsarPestana();
            return false;
        }

        verificando = true;
        try {
            const respuesta = await fetch(`${API_AGW}/agw/verificar-acceso`, {
                method: "POST",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${encodeURIComponent(token)}`
                },
                body: JSON.stringify({
                    modulo: resolverModuloActual(),
                    token
                })
            });

            const datos = await respuesta.json();
            if (!respuesta.ok || !datos.ok) {
                if (respuesta.status === 401) sessionStorage.clear();
                redirigir(datos.redirigir_a || RUTA_LOGIN);
                return false;
            }

            if (datos.token) {
                sessionStorage.setItem("token", datos.token);
                sessionStorage.setItem("token_agw", datos.token);
            }
            return true;
        } catch {
            redirigir(RUTA_LOGIN);
            return false;
        } finally {
            verificando = false;
        }
    }

    async function verificarAccesoPagina() {
        const archivo = obtenerArchivoActual();
        if (PAGINAS_PUBLICAS.has(archivo)) {
            if (archivo === "recuperar.html" && !vinoDesdeMismoOrigen()) {
                window.location.replace(RUTA_LOGIN);
            }
            return;
        }

        document.documentElement.style.visibility = "hidden";

        if (!vinoDesdeMismoOrigen()) {
            expulsarPestana();
            return;
        }

        const ok = await validarSesionServidor();
        if (!ok) return;

        emitirEventoSesion("RECLAMAR_PESTANA");
        document.documentElement.style.visibility = "visible";

        setInterval(() => {
            if (!document.hidden) validarSesionServidor();
        }, INTERVALO_VERIFICACION_MS);

        window.addEventListener("focus", () => validarSesionServidor());
        document.addEventListener("visibilitychange", () => {
            if (!document.hidden) validarSesionServidor();
        });
    }

    let confirmacionLogoutAbierta = false;

    function confirmarCierreSesion() {
        if (confirmacionLogoutAbierta) return Promise.resolve(false);
        confirmacionLogoutAbierta = true;
        return new Promise(resolver => {
            const dialogo = document.createElement("dialog");
            dialogo.className = "alerta-empresa";
            const contenido = document.createElement("div");
            contenido.className = "alerta-empresa__contenido";
            const titulo = document.createElement("h2");
            titulo.textContent = "¿Deseas cerrar sesión?";
            const mensaje = document.createElement("p");
            mensaje.id = "alerta-empresa-mensaje";
            mensaje.textContent = "Se cerrará la sesión en este dispositivo.";
            const acciones = document.createElement("div");
            acciones.className = "alerta-empresa__acciones";

            const cancelar = document.createElement("button");
            cancelar.type = "button";
            cancelar.className = "alerta-empresa__boton alerta-empresa__boton--secundario";
            cancelar.textContent = "Cancelar";
            const confirmar = document.createElement("button");
            confirmar.type = "button";
            confirmar.className = "alerta-empresa__boton alerta-empresa__boton--peligro";
            confirmar.textContent = "Cerrar sesión";

            const cerrar = resultado => {
                confirmacionLogoutAbierta = false;
                if (dialogo.open) dialogo.close();
                dialogo.remove();
                resolver(resultado);
            };
            cancelar.addEventListener("click", () => cerrar(false));
            confirmar.addEventListener("click", () => cerrar(true));
            dialogo.addEventListener("cancel", evento => {
                evento.preventDefault();
                cerrar(false);
            });
            acciones.append(cancelar, confirmar);
            contenido.append(titulo, mensaje, acciones);
            dialogo.append(contenido);
            document.body.append(dialogo);
            dialogo.showModal();
            confirmar.focus();
        });
    }

    async function cerrarSesionAGW(evento) {
        if (evento && typeof evento.preventDefault === "function") evento.preventDefault();
        if (!await confirmarCierreSesion()) return;

        const token = sessionStorage.getItem("token_agw") || sessionStorage.getItem("token") || "";
        try {
            await fetch(`${API_AGW}/agw/logout`, {
                method: "POST",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json",
                    ...(token ? { "Authorization": `Bearer ${encodeURIComponent(token)}` } : {})
                },
                body: JSON.stringify({})
            });
        } catch { /* noop */ } finally {
            emitirEventoSesion("CERRAR_TODAS");
            expulsarPestana();
        }
    }

    window.cerrarSesionAGW = cerrarSesionAGW;
    window.notificarEventoSesionAGW = emitirEventoSesion;

    document.addEventListener("click", evento => {
        if (evento.target?.closest?.("[data-logout], #btn-logout, #cerrar-sesion")) {
            cerrarSesionAGW(evento);
        }
    });

    verificarAccesoPagina();
})();
