(function () {
    "use strict";

    const ENTRADA = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.entrada) || "/x";
    const CLAVES_SESION = [
        "token", "token_agw", "usuario", "usuario_agw", "empresas_agw",
        "empresa_activa_agw", "id_empresa_activa", "agw_id_pestana"
    ];

    async function cerrarSesion(evento) {
        if (evento) evento.preventDefault();
        if (!window.confirm("¿Desea cerrar su sesión?")) return;

        const token = sessionStorage.getItem("token_agw") || sessionStorage.getItem("token") || "";
        try {
            await fetch("/agw/logout", {
                method: "POST",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json",
                    ...(token ? { "Authorization": "Bearer " + token } : {})
                },
                body: JSON.stringify(token ? { token } : {})
            });
        } catch (error) {
            return;
        } finally {
            CLAVES_SESION.forEach(clave => sessionStorage.removeItem(clave));
            window.location.replace(new URL(`${ENTRADA}/l`, window.location.origin).toString());
        }
    }

    document.addEventListener("click", evento => {
        if (evento.target.closest("[data-logout]")) cerrarSesion(evento);
    });
})();
