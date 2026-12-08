(function () {
    "use strict";

    const ENTRADA = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.entrada) || "/x";
    const CLAVES_SESION = [
        "token", "token_agw", "usuario", "usuario_agw", "empresas_agw",
        "empresa_activa_agw", "id_empresa_activa", "agw_id_pestana"
    ];

    let confirmacionAccionAbierta = false;

    function confirmarAccionEmpresa({ titulo, mensaje, textoConfirmar }) {
        if (confirmacionAccionAbierta) return Promise.resolve(false);
        confirmacionAccionAbierta = true;
        return new Promise(resolver => {
            const dialogo = document.createElement("dialog");
            dialogo.className = "alerta-empresa";
            const contenido = document.createElement("div");
            contenido.className = "alerta-empresa__contenido";

            const encabezado = document.createElement("h2");
            encabezado.textContent = titulo;
            const texto = document.createElement("p");
            texto.id = "alerta-empresa-mensaje";
            texto.textContent = mensaje;

            const acciones = document.createElement("div");
            acciones.className = "alerta-empresa__acciones";

            const cancelar = document.createElement("button");
            cancelar.type = "button";
            cancelar.className = "alerta-empresa__boton alerta-empresa__boton--secundario";
            cancelar.dataset.accion = "cancelar";
            cancelar.textContent = "Cancelar";

            const confirmar = document.createElement("button");
            confirmar.type = "button";
            confirmar.className = "alerta-empresa__boton alerta-empresa__boton--peligro";
            confirmar.dataset.accion = "confirmar";
            confirmar.textContent = textoConfirmar;

            acciones.append(cancelar, confirmar);
            contenido.append(encabezado, texto, acciones);
            dialogo.append(contenido);

            const cerrar = resultado => {
                confirmacionAccionAbierta = false;
                if (dialogo.open) dialogo.close();
                dialogo.remove();
                resolver(resultado);
            };

            dialogo.addEventListener("click", evento => {
                const boton = evento.target instanceof Element ? evento.target.closest("[data-accion]") : null;
                if (!boton) return;
                cerrar(boton.dataset.accion === "confirmar");
            });

            dialogo.addEventListener("cancel", evento => {
                evento.preventDefault();
                cerrar(false);
            });

            document.body.append(dialogo);
            dialogo.showModal();
            confirmar.focus();
        });
    }

    async function cerrarSesion(evento) {
        if (evento && typeof evento.preventDefault === "function") evento.preventDefault();

        const confirmado = await confirmarAccionEmpresa({
            titulo: "¿Deseas cerrar sesión?",
            mensaje: "Se cerrará la sesión en este dispositivo.",
            textoConfirmar: "Cerrar sesión"
        });
        if (!confirmado) return;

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
        if (evento.target?.closest?.("[data-logout], #btn-logout, #cerrar-sesion")) {
            cerrarSesion(evento);
        }
    });
})();
