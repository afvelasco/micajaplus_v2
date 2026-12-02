(() => {
    const API_AGW = (window.location.port === "25569" || window.location.port === "8000")
        ? window.location.origin
        : "http://127.0.0.1:25569";

    const RUTA_LOGIN = "index.html";

    const PAGINAS_PUBLICAS = new Set([
        "",
        "index.html",
        "recuperar.html",
        "codigo.html",
        "nuevacontra.html",
        "tutorial.html"
    ]);

    const MODULOS_POR_RUTA = [
        { clave: "empresas", modulo: "empresas" },
        { clave: "ventas", modulo: "ventas" },
        { clave: "compras", modulo: "compras" }
    ];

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

    async function verificarAccesoPagina() {
        if (PAGINAS_PUBLICAS.has(obtenerArchivoActual())) {
            return;
        }

        document.documentElement.style.visibility = "hidden";

        const token = sessionStorage.getItem("token_agw") || sessionStorage.getItem("token");
        if (!token) {
            redirigir(RUTA_LOGIN);
            return;
        }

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
                    token: token
                })
            });

            const datos = await respuesta.json();

            if (!respuesta.ok || !datos.ok) {
                if (respuesta.status === 401) {
                    sessionStorage.clear();
                }
                redirigir(datos.redirigir_a || RUTA_LOGIN);
                return;
            }

            if (datos.token) {
                sessionStorage.setItem("token", datos.token);
                sessionStorage.setItem("token_agw", datos.token);
            }

            document.documentElement.style.visibility = "visible";
        } catch (error) {
            console.error("Error verificando sesión AGW:", error);
            redirigir(RUTA_LOGIN);
        }
    }

    async function cerrarSesionAGW(evento) {
        if (evento && typeof evento.preventDefault === "function") {
            evento.preventDefault();
        }

        try {
            await fetch(`${API_AGW}/agw/logout`, {
                method: "POST",
                credentials: "include",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({})
            });
        } catch (error) {
            console.error("Error cerrando sesión en el servidor AGW:", error);
        } finally {
            sessionStorage.clear();
            window.location.replace(RUTA_LOGIN);
        }
    }

    window.cerrarSesionAGW = cerrarSesionAGW;

    document.addEventListener("DOMContentLoaded", () => {
        document
            .querySelectorAll("[data-logout], #btn-logout, #cerrar-sesion")
            .forEach(elemento => elemento.addEventListener("click", cerrarSesionAGW));
    });

    verificarAccesoPagina();
})();