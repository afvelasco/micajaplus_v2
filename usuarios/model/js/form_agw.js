(function () {
    if (window.location.pathname.endsWith("nuevacontra.html")) {
        const parametros = new URLSearchParams(window.location.search);
        const token = parametros.get("token");
        if (token) {
            sessionStorage.setItem("token_recuperacion", token);
            window.history.replaceState({}, document.title, window.location.pathname);
        }
    }
})();

const API = window.location.port === "8000"
    ? window.location.origin
    : "http://127.0.0.1:8000";

const AGW_ICONOS_DIALOGO = {
    error: '<svg viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 4.5a1 1 0 0 1 1 1V13a1 1 0 1 1-2 0V8.5a1 1 0 0 1 1-1Zm0 8.4a1.15 1.15 0 1 1 0 2.3 1.15 1.15 0 0 1 0-2.3Z"/></svg>',
    exito: '<svg viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm4.7 6.9-5.4 5.4a1 1 0 0 1-1.4 0l-2.4-2.4a1 1 0 1 1 1.4-1.4l1.7 1.7 4.7-4.7a1 1 0 0 1 1.4 1.4Z"/></svg>',
    info: '<svg viewBox="0 0 24 24"><path d="M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 4a1.15 1.15 0 1 1 0 2.3A1.15 1.15 0 0 1 12 7Zm1 10a1 1 0 0 1-2 0v-5a1 1 0 1 1 2 0Z"/></svg>'
};

function agwObtenerDialogo() {

    let dialogo = document.getElementById("agw-dialogo");

    if (dialogo) return dialogo;

    dialogo = document.createElement("dialog");
    dialogo.id = "agw-dialogo";
    dialogo.className = "agw-dialogo";

    dialogo.innerHTML = `
        <form method="dialog" class="agw-dialogo__caja">
            <span class="agw-dialogo__icono" aria-hidden="true"></span>
            <h2 class="agw-dialogo__titulo"></h2>
            <p class="agw-dialogo__mensaje"></p>
            <div class="agw-dialogo__acciones">
                <button type="submit" value="cancelar" class="agw-dialogo__btn agw-dialogo__btn--cancelar">Cancelar</button>
                <button type="submit" value="aceptar" class="agw-dialogo__btn agw-dialogo__btn--aceptar">Aceptar</button>
            </div>
        </form>
    `;

    document.body.append(dialogo);

    return dialogo;

}

function agwMostrarDialogo(opciones) {

    const dialogo = agwObtenerDialogo();

    const tipo = opciones.tipo || "info";

    const icono = dialogo.querySelector(".agw-dialogo__icono");
    const titulo = dialogo.querySelector(".agw-dialogo__titulo");
    const mensaje = dialogo.querySelector(".agw-dialogo__mensaje");
    const botonAceptar = dialogo.querySelector(".agw-dialogo__btn--aceptar");
    const botonCancelar = dialogo.querySelector(".agw-dialogo__btn--cancelar");

    dialogo.dataset.tipo = tipo;
    icono.innerHTML = AGW_ICONOS_DIALOGO[tipo] || AGW_ICONOS_DIALOGO.info;

    titulo.textContent = opciones.titulo || "";
    titulo.hidden = !opciones.titulo;

    mensaje.textContent = opciones.mensaje || "";

    botonAceptar.textContent = opciones.textoAceptar || "Aceptar";
    botonCancelar.textContent = opciones.textoCancelar || "Cancelar";
    botonCancelar.hidden = opciones.soloAceptar === true;

    return new Promise((resolver) => {

        const alCerrar = () => {
            dialogo.removeEventListener("close", alCerrar);
            resolver(dialogo.returnValue === "aceptar");
        };

        dialogo.addEventListener("close", alCerrar);
        dialogo.returnValue = "";
        dialogo.showModal();
        botonAceptar.focus();

    });

}

function agwAlerta(mensaje, tipo = "info", titulo = "") {

    return agwMostrarDialogo({
        tipo: tipo,
        titulo: titulo,
        mensaje: mensaje,
        soloAceptar: true
    }).then(() => undefined);

}

function agwConfirmar(mensaje, opciones = {}) {

    return agwMostrarDialogo({
        tipo: opciones.tipo || "info",
        titulo: opciones.titulo || "",
        mensaje: mensaje,
        textoAceptar: opciones.textoAceptar || "Aceptar",
        textoCancelar: opciones.textoCancelar || "Cancelar",
        soloAceptar: false
    });

}

window.agwAlerta = agwAlerta;
window.agwConfirmar = agwConfirmar;

const PAGINAS_MICAJA_PERMITIDAS = new Set([
    "/dashboard_principal.html",
    "/dashboard_empresa.html",
    "/crear_empresa.html",
    "/añadir_producto_servicio.html",
    "/detalle_producto_servicio.html",
    "/formulario_historico.html",
    "/formulario_nueva.html",
    "/informacion_empresa.html",
    "/servicios_productos.html"
]);
const ORIGENES_MICAJA_CONFIGURADOS = new Set(
    window.MI_CAJA_ORIGENES_PERMITIDOS || []
);

function obtenerRetornoMiCaja() {
    const retorno = new URLSearchParams(window.location.search).get("return_to");

    try {
        const origenPorDefecto = ORIGENES_MICAJA_CONFIGURADOS.values().next().value
            || `${window.location.protocol}//${window.location.hostname}:8080`;
        const destino = retorno
            ? new URL(retorno)
            : new URL("/dashboard_principal.html", origenPorDefecto);
        const rutaDestino = decodeURIComponent(destino.pathname);
        const hostsPermitidos = new Set([window.location.hostname]);
        if (window.location.hostname === "localhost") {
            hostsPermitidos.add("127.0.0.1");
        } else if (window.location.hostname === "127.0.0.1") {
            hostsPermitidos.add("localhost");
        }
        const origenesPermitidos = new Set(
            Array.from(hostsPermitidos, host => `${window.location.protocol}//${host}:8080`)
        );
        ORIGENES_MICAJA_CONFIGURADOS.forEach(origen => origenesPermitidos.add(origen));
        if (!origenesPermitidos.has(destino.origin) || !PAGINAS_MICAJA_PERMITIDAS.has(rutaDestino)) {
            return null;
        }
        destino.hash = "";
        return destino;
    } catch {
        return null;
    }
}

document.addEventListener("DOMContentLoaded", () => {

    const formularioLogin = document.querySelector("#formulario-sesion")
        || document.querySelector("#form-login");

    if (formularioLogin) {

        const mensajeSesion = document.querySelector("#mensaje-sesion");
        if (new URLSearchParams(window.location.search).get("error_sesion") === "1" && mensajeSesion) {
            mensajeSesion.textContent = "La sesión de MiCaja+ expiró o no pudo validarse. Inicia sesión nuevamente.";
        }

        const campoIdentificacion = formularioLogin.querySelector("#identificacion");
        const campoContrasenaLogin = formularioLogin.querySelector("#contrasena")
            || formularioLogin.querySelector("#contraseña");
        const mensajeErrorContrasena = formularioLogin.querySelector("#error-contrasena");

        const validarContrasena = () => {
            if (!campoContrasenaLogin) return true;

            const valor = campoContrasenaLogin.value.trim();
            let error = "";

            if (valor === "") {
                error = "La contraseña es obligatoria.";
            } else if (!/^\d+$/.test(valor)) {
                error = "La contraseña solo debe contener números.";
            } else if (valor.length !== 10) {
                error = "La contraseña debe tener exactamente 10 dígitos.";
            }

            campoContrasenaLogin.setCustomValidity(error);
            if (mensajeErrorContrasena) {
                mensajeErrorContrasena.textContent = error;
            }

            return error === "";
        };

        if (campoContrasenaLogin) {
            campoContrasenaLogin.addEventListener("input", validarContrasena);
        }

        formularioLogin.addEventListener("submit", async (evento) => {

            evento.preventDefault();

            if (!validarContrasena()) {
                campoContrasenaLogin.focus();
                return;
            }

            const identificacion = campoIdentificacion
                ? campoIdentificacion.value.trim()
                : "";

            const contrasena = campoContrasenaLogin
                ? campoContrasenaLogin.value
                : "";

            try {

                const respuesta = await fetch(`${API}/agw/login`, {
                    method: "POST",
                    credentials: "include",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        identificacion: identificacion,
                        contrasena: contrasena,
                        plataforma: "WEB"
                    })
                });

                const datos = await respuesta.json();

                if (!respuesta.ok || !datos.ok) {
                    await agwAlerta(
                        datos.error || "Documento o contraseña incorrectos.",
                        "error",
                        "No se pudo iniciar sesión"
                    );
                    return;
                }

                sessionStorage.setItem("token", datos.token);
                sessionStorage.setItem("token_agw", datos.token);
                sessionStorage.setItem("usuario", JSON.stringify(datos.usuario));
                sessionStorage.setItem("usuario_agw", JSON.stringify(datos.usuario));
                sessionStorage.setItem("empresas_agw", JSON.stringify(datos.empresas || []));

                const retornoMiCaja = obtenerRetornoMiCaja();
                if (!retornoMiCaja) {
                    alert("No se pudo determinar una dirección segura para abrir MiCaja+. Revisa la configuración del origen permitido.");
                    return;
                }

                retornoMiCaja.hash = new URLSearchParams({ token: datos.token }).toString();
                window.location.replace(retornoMiCaja.toString());

            } catch (error) {

                console.error("Error de conexión:", error);

                await agwAlerta(
                    "Error de conexión con el servidor AGW (Puerto 8000).",
                    "error",
                    "Sin conexión"
                );

            }

        });

    }

    const contrasena = document.getElementById("contrasena");
    const alternarContrasena = document.getElementById("alternar-contrasena")
        || document.getElementById("toggle-contrasena");

    const ojoAbierto = document.getElementById("ojo-abierto");
    const ojoCerrado = document.getElementById("ojo-cerrado");

    if (contrasena && alternarContrasena && ojoAbierto && ojoCerrado) {

        ojoCerrado.hidden = false;
        ojoCerrado.style.display = "block";
        ojoAbierto.hidden = true;
        ojoAbierto.style.display = "none";

        alternarContrasena.addEventListener("click", () => {

            const visible = contrasena.type === "password";

            contrasena.type = visible ? "text" : "password";

            ojoAbierto.hidden = !visible;
            ojoAbierto.style.display = visible ? "block" : "none";

            ojoCerrado.hidden = visible;
            ojoCerrado.style.display = visible ? "none" : "block";

            alternarContrasena.setAttribute(
                "aria-label",
                visible ? "Ocultar contraseña" : "Mostrar contraseña"
            );

            alternarContrasena.setAttribute(
                "aria-pressed",
                String(visible)
            );

        });

    }

    const formularioRecuperar = document.querySelector("#form-recuperar")
        || document.querySelector("#formulario_recu form");

    if (formularioRecuperar) {

        formularioRecuperar.addEventListener("submit", async (evento) => {

            evento.preventDefault();

            const campoCorreo = formularioRecuperar.querySelector("#correo_electronico")
                || formularioRecuperar.querySelector("#correo")
                || formularioRecuperar.querySelector('input[name="gmail"]')
                || formularioRecuperar.querySelector('input[type="email"]');

            const correo = campoCorreo ? campoCorreo.value.trim() : "";

            const campoMensaje = document.querySelector("#mensaje_recuperar");

            const botonEnviar = formularioRecuperar.querySelector('button[type="submit"]');

            const mostrarAviso = (texto) => {

                if (campoMensaje) campoMensaje.textContent = texto || "";

            };

            if (!correo) {

                mostrarAviso("Debe ingresar su correo electrónico.");

                return;

            }

            if (botonEnviar) botonEnviar.disabled = true;

            mostrarAviso("");

            try {

                const respuesta = await fetch(`${API}/agw/enviar-codigo`, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        correo_electronico: correo
                    })
                });

                const datos = await respuesta.json();

                const espera = Number(datos.cooldown_segundos) > 0
                    ? Math.floor(Number(datos.cooldown_segundos))
                    : 0;

                if (!respuesta.ok || !datos.ok) {

                    if (respuesta.status === 429) {

                        sessionStorage.setItem("correo_recuperacion", correo);
                        sessionStorage.setItem("espera_recuperacion", String(espera));
                        window.location.href = "codigo.html";

                        return;

                    }

                    mostrarAviso(datos.error || "No fue posible validar el correo.");

                    return;

                }

                sessionStorage.setItem("correo_recuperacion", correo);
                sessionStorage.setItem("espera_recuperacion", String(espera));
                window.location.href = "codigo.html";

            } catch (error) {

                console.error("Error al solicitar el código:", error);

                mostrarAviso("Error de conexión con el servidor. Inténtalo nuevamente.");

            } finally {

                if (botonEnviar) botonEnviar.disabled = false;

            }

        });

    }

    const formularioCodigo = document.querySelector("#form-codigo")
        || document.querySelector("#formulario_codigo form");

    if (formularioCodigo) {

        const parametros = new URLSearchParams(window.location.search);

        const correo = (
            parametros.get("correo")
            || sessionStorage.getItem("correo_recuperacion")
            || ""
        ).trim();

        const esperaUrl = Number(parametros.get("espera")) || 0;
        const esperaAlmacenada = Number(sessionStorage.getItem("espera_recuperacion")) || 0;

        if (window.location.search) {
            window.history.replaceState({}, document.title, window.location.pathname);
        }

        const campoMensaje = formularioCodigo.querySelector("#mensaje");

        const camposCodigo = Array.from(formularioCodigo.querySelectorAll(".codigo"));

        const botonVerificar = formularioCodigo.querySelector('button[type="submit"]');

        const botonReenviar = document.querySelector("#reenviar-codigo");

        const TEXTO_REENVIAR = "Reenviar código";

        let temporizador = null;

        const mostrarMensaje = (texto) => {

            if (campoMensaje) campoMensaje.textContent = texto || "";

        };

        const iniciarEspera = (segundos) => {

            if (!botonReenviar) return;

            const total = Number(segundos);

            if (!Number.isFinite(total) || total <= 0) return;

            if (temporizador) clearInterval(temporizador);

            let restante = Math.floor(total);

            botonReenviar.disabled = true;

            const actualizar = () => {

                if (restante <= 0) {

                    clearInterval(temporizador);

                    temporizador = null;

                    botonReenviar.disabled = false;

                    botonReenviar.textContent = TEXTO_REENVIAR;

                    return;

                }

                botonReenviar.textContent = `Reenviar en ${restante}s`;

                restante -= 1;

            };

            actualizar();

            temporizador = setInterval(actualizar, 1000);

        };

        if (!correo) {

            window.location.replace("recuperar.html");

            return;

        }

        sessionStorage.setItem("correo_recuperacion", correo);

        camposCodigo.forEach((campo, indice) => {

            campo.addEventListener("input", () => {

                campo.value = campo.value.replace(/\D/g, "").slice(-1);

                if (campo.value && indice < camposCodigo.length - 1) {

                    camposCodigo[indice + 1].focus();

                }

            });

            campo.addEventListener("keydown", (evento) => {

                if (evento.key === "Backspace" && !campo.value && indice > 0) {

                    camposCodigo[indice - 1].focus();

                }

            });

            campo.addEventListener("paste", (evento) => {

                const pegado = (evento.clipboardData || window.clipboardData)
                    .getData("text")
                    .replace(/\D/g, "");

                if (!pegado) return;

                evento.preventDefault();

                const digitos = pegado.slice(0, camposCodigo.length - indice).split("");

                digitos.forEach((digito, posicion) => {

                    const destino = camposCodigo[indice + posicion];

                    if (destino) destino.value = digito;

                });

                const siguiente = camposCodigo[
                    Math.min(indice + digitos.length, camposCodigo.length - 1)
                ];

                if (siguiente) siguiente.focus();

            });

        });

        formularioCodigo.addEventListener("submit", async (evento) => {

            evento.preventDefault();

            const codigo = camposCodigo.map(campo => campo.value).join("");

            if (codigo.length !== 4) {

                mostrarMensaje("Ingresa los 4 dígitos del código.");

                return;

            }

            if (botonVerificar) botonVerificar.disabled = true;

            mostrarMensaje("");

            try {

                const respuesta = await fetch(`${API}/agw/verificar-codigo`, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        correo_electronico: correo,
                        codigo: codigo
                    })
                });

                const datos = await respuesta.json();

                if (!respuesta.ok || !datos.ok) {

                    mostrarMensaje(
                        datos.error || "El código es incorrecto o ha expirado. Solicita uno nuevo."
                    );

                    return;

                }

                sessionStorage.setItem("token_recuperacion", datos.token_recuperacion);

                window.location.href =
                    `nuevacontra.html?token=${encodeURIComponent(datos.token_recuperacion)}`;

            } catch (error) {

                console.error("Error al verificar el código:", error);

                mostrarMensaje("Error de conexión con el servidor. Inténtalo nuevamente.");

            } finally {

                if (botonVerificar) botonVerificar.disabled = false;

            }

        });

        if (botonReenviar) {

            botonReenviar.addEventListener("click", async () => {

                botonReenviar.disabled = true;

                mostrarMensaje("");

                try {

                    const respuesta = await fetch(`${API}/agw/enviar-codigo`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({
                            correo_electronico: correo
                        })
                    });

                    const datos = await respuesta.json();

                    const espera = Number(datos.cooldown_segundos) > 0
                        ? Math.floor(Number(datos.cooldown_segundos))
                        : 0;

                    if (!respuesta.ok || !datos.ok) {

                        if (espera > 0) {

                            iniciarEspera(espera);

                        } else {

                            botonReenviar.disabled = false;

                        }

                        mostrarMensaje(datos.error || "No fue posible reenviar el código.");

                        return;

                    }

                    iniciarEspera(espera);

                    mostrarMensaje(datos.mensaje || "Código reenviado a tu correo.");

                } catch (error) {

                    console.error("Error al reenviar el código:", error);

                    botonReenviar.disabled = false;

                    mostrarMensaje("Error de conexión con el servidor. Inténtalo nuevamente.");

                }

            });

        }

        iniciarEspera(esperaUrl || esperaAlmacenada);
        sessionStorage.removeItem("espera_recuperacion");

        if (camposCodigo[0]) camposCodigo[0].focus();

    }

    const formularioNuevaClave = document.querySelector("#form-nueva-clave")
        || document.querySelector("#form-nuevacontra")
        || document.querySelector("#formulario_crear form");

    if (formularioNuevaClave) {

        formularioNuevaClave.addEventListener("submit", async (evento) => {

            evento.preventDefault();

            const campoNueva = document.querySelector("#contrasena")
                || document.querySelector("#nueva_contrasena");

            const campoConfirmar = document.querySelector("#confirmar")
                || document.querySelector("#confirmar_contrasena");

            const nuevaContrasena = campoNueva
                ? campoNueva.value
                : "";

            const confirmarContrasena = campoConfirmar
                ? campoConfirmar.value
                : "";

            const parametrosUrl = new URLSearchParams(window.location.search);

            const token = parametrosUrl.get("token")
                || sessionStorage.getItem("token_recuperacion")
                || sessionStorage.getItem("token_recuperacion_agw")
                || "";

            if (nuevaContrasena !== confirmarContrasena) {

                await agwAlerta(
                    "Las contraseñas no coinciden.",
                    "error",
                    "Contraseñas distintas"
                );

                return;

            }

            if (!token) {

                await agwAlerta(
                    "El enlace de recuperación es inválido o expiró. Solicítalo nuevamente.",
                    "error",
                    "Enlace inválido"
                );

                window.location.href = "recuperar.html";

                return;

            }

            try {

                const respuesta = await fetch(`${API}/agw/nueva-clave`, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        token_recuperacion: token,
                        nueva_contrasena: nuevaContrasena
                    })
                });

                const datos = await respuesta.json();

                if (!respuesta.ok || !datos.ok) {

                    await agwAlerta(
                        datos.error || "No fue posible cambiar la contraseña.",
                        "error",
                        "No se pudo actualizar"
                    );

                    if (datos.redirigir_a) {

                        window.location.href = datos.redirigir_a;

                    }

                    return;

                }

                sessionStorage.removeItem("token_recuperacion");
                sessionStorage.removeItem("token_recuperacion_agw");

                await agwAlerta(
                    datos.mensaje || "Contraseña actualizada exitosamente.",
                    "exito",
                    "Contraseña actualizada"
                );

                window.location.href = "index.html";

            } catch (error) {

                console.error("Error al cambiar la contraseña:", error);

                await agwAlerta(
                    "Error de conexión con el servidor AGW (Puerto 8000).",
                    "error",
                    "Sin conexión"
                );

            }

        });

    }

    const listaUsuarios = document.getElementById("lista-usuarios");

    async function cargarUsuarios() {

        if (!listaUsuarios) return;

        try {

            const respuesta = await fetch("php/consultar_usuarios.php", {
                cache: "no-store",
                credentials: "same-origin"
            });

            const datos = await respuesta.json();

            if (!respuesta.ok) {

                throw new Error(
                    datos.error || `Error HTTP ${respuesta.status}`
                );

            }

            if (!Array.isArray(datos)) {

                throw new Error("La respuesta de usuarios no es una lista válida.");

            }

            listaUsuarios.replaceChildren();

            if (datos.length === 0) {

                listaUsuarios.textContent = "No hay usuarios registrados.";

                return;

            }

            for (const usuario of datos) {

                const activo = usuario.estado === "ACTIVO";

                const tarjeta = document.createElement("article");

                tarjeta.className = "tarjeta-usuario";

                const datosUsuario = document.createElement("div");

                datosUsuario.className = "datos-usuario";

                const informacion = document.createElement("div");

                informacion.className = "informacion-usuario";

                const nombre = document.createElement("h3");

                nombre.textContent = usuario.nombre ?? "";

                const correo = document.createElement("p");

                correo.className = "correo-usuario";

                correo.textContent = usuario.correo_electronico ?? "";

                const identificacion = document.createElement("p");

                identificacion.className = "identificacion-usuario";

                identificacion.textContent =
                    `Identificación: ${usuario.identificacion ?? ""}`;

                informacion.append(
                    nombre,
                    correo,
                    identificacion
                );

                const estado = document.createElement("span");

                estado.className =
                    `estado-usuario ${activo ? "activo" : "inactivo"}`;

                estado.textContent = activo ? "ACTIVO" : "INACTIVO";

                datosUsuario.append(informacion, estado);

                const acciones = document.createElement("div");

                acciones.className = "acciones-usuario";

                const textoAcceso = document.createElement("span");

                textoAcceso.textContent = "Acceso al sistema";

                const interruptor = document.createElement("button");

                interruptor.type = "button";

                interruptor.className =
                    `interruptor ${activo ? "activo" : "inactivo"}`;

                interruptor.setAttribute("role", "switch");

                interruptor.setAttribute(
                    "aria-checked",
                    String(activo)
                );

                interruptor.setAttribute(
                    "aria-label",
                    `Cambiar acceso de ${usuario.nombre}`
                );

                const circulo = document.createElement("span");

                circulo.className = "circulo-interruptor";

                interruptor.append(circulo);

                interruptor.addEventListener("click", () => {

                    cambiarEstado(
                        usuario.id_usuario,
                        interruptor
                    );

                });

                acciones.append(textoAcceso, interruptor);

                tarjeta.append(datosUsuario, acciones);

                listaUsuarios.append(tarjeta);

            }

        } catch (error) {

            console.error("Error al cargar usuarios:", error);

            listaUsuarios.textContent =
                "No se pudieron cargar los usuarios.";

        }

    }

    async function cambiarEstado(idUsuario, interruptor) {

        if (!idUsuario || interruptor.disabled) return;

        interruptor.disabled = true;

        try {

            const respuesta = await fetch("php/cambiar_estado.php", {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    id_usuario: String(idUsuario)
                })
            });

            const resultado = await respuesta.json();

            if (!respuesta.ok || !resultado.correcto) {

                throw new Error(
                    resultado.error || `Error HTTP ${respuesta.status}`
                );

            }

            await cargarUsuarios();

        } catch (error) {

            console.error("Error al cambiar estado:", error);

            await agwAlerta(
                error.message ||
                "No fue posible cambiar el estado del usuario.",
                "error",
                "No se pudo cambiar el estado"
            );

            interruptor.disabled = false;

        }

    }

    if (listaUsuarios) {

        cargarUsuarios();

    }

});

document.addEventListener("DOMContentLoaded", () => {

    if (!document.getElementById("selectEmpresa")) return;

    const selectEmpresa = document.getElementById("selectEmpresa");
    const btnSelect = document.getElementById("btnSelect");
    const menuEmpresas = document.getElementById("menuEmpresas");
    const buscarEmpresa = document.getElementById("buscarEmpresa");
    const listaEmpresas = document.getElementById("listaEmpresas");

    const textoSeleccionado = document.getElementById("textoSeleccionado");
    const empresaInfo = document.getElementById("empresaInfo");
    const nombreEmpresa = document.getElementById("nombreEmpresa");
    const datosEmpresa = document.getElementById("datosEmpresa");
    const nitEmpresa = document.getElementById("nitEmpresa");

    let empresas = [];
    let empresaSeleccionada = null;

    async function cargarEmpresas() {

        btnSelect.disabled = true;

        textoSeleccionado.textContent = "Cargando empresas...";

        try {

            const token = sessionStorage.getItem("token_agw")
                || sessionStorage.getItem("token")
                || "";
            const respuesta = await fetch("php/obtener_empresas.php", {
                cache: "no-store",
                headers: token
                    ? { "Authorization": `Bearer ${encodeURIComponent(token)}` }
                    : {}
            });

            if (!respuesta.ok) {

                throw new Error("Error en la solicitud");

            }

            const datos = await respuesta.json();

            if (!datos.success) {

                throw new Error(datos.mensaje);

            }

            empresas = datos.empresas;

            renderizarEmpresas(empresas);

            textoSeleccionado.textContent = empresas.length
                ? "Seleccionar empresa"
                : "No hay empresas registradas";

        } catch (error) {

            console.error(error);

            textoSeleccionado.textContent =
                "Error al cargar empresas";

        } finally {

            btnSelect.disabled = false;

        }

    }

    function renderizarEmpresas(lista) {

        listaEmpresas.replaceChildren();

        if (lista.length === 0) {

            const mensaje = document.createElement("div");

            mensaje.className = "sin-resultados";

            mensaje.textContent = "No se encontraron empresas";

            listaEmpresas.appendChild(mensaje);

            return;

        }

        lista.forEach(empresa => {

            const opcion = document.createElement("button");

            opcion.type = "button";

            opcion.className = "opcion-empresa";

            if (empresaSeleccionada?.nit === empresa.nit) {

                opcion.classList.add("seleccionada");

            }

            const nombre = document.createElement("strong");

            nombre.textContent = empresa.nombre_comercial;

            const detalle = document.createElement("small");

            detalle.textContent = `NIT ${formatearNit(empresa.nit)}`
                + (empresa.digito_verificacion ? `-${empresa.digito_verificacion}` : "");

            opcion.append(nombre, detalle);

            opcion.addEventListener("click", () => {

                seleccionarEmpresa(empresa);

            });

            listaEmpresas.appendChild(opcion);

        });

    }

    function seleccionarEmpresa(empresa) {

        if (btnSelect.disabled) return;

        empresaSeleccionada = empresa;

        textoSeleccionado.textContent = empresa.nombre_comercial;

        nitEmpresa.value = empresa.nit;

        nombreEmpresa.textContent = empresa.nombre_comercial;

        datosEmpresa.textContent =
            `NIT ${formatearNit(empresa.nit)}`
            + (empresa.digito_verificacion ? `-${empresa.digito_verificacion}` : "")
            + (empresa.ciudad ? ` · ${empresa.ciudad}` : "");

        empresaInfo.hidden = false;

        cerrarSelect();

        nitEmpresa.dispatchEvent(new Event("change"));

        btnSelect.focus();

    }

    function formatearNit(nit) {

        return String(nit)
            .replace(/\B(?=(\d{3})+(?!\d))/g, ".");

    }

    function normalizar(texto) {

        return String(texto ?? "")
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase()
            .trim();

    }

    buscarEmpresa.addEventListener("input", () => {

        const busqueda = normalizar(buscarEmpresa.value);

        const filtradas = empresas.filter(empresa => {

            const nombre = normalizar(empresa.nombre_comercial);

            const razon = normalizar(empresa.razon_social);

            const nit = `${empresa.nit}`;

            const nitCompleto =
                `${nit}-${empresa.digito_verificacion}`;

            const busquedaNit = busqueda.replace(/\./g, "");

            return nombre.includes(busqueda)
                || razon.includes(busqueda)
                || nit.includes(busquedaNit)
                || nitCompleto.includes(busquedaNit);

        });

        renderizarEmpresas(filtradas);

    });

    function abrirSelect() {

        menuEmpresas.hidden = false;

        btnSelect.classList.add("activo");

        btnSelect.setAttribute("aria-expanded", "true");

        buscarEmpresa.value = "";

        renderizarEmpresas(empresas);

        buscarEmpresa.focus();

    }

    function cerrarSelect() {

        menuEmpresas.hidden = true;

        btnSelect.classList.remove("activo");

        btnSelect.setAttribute("aria-expanded", "false");

    }

    btnSelect.addEventListener("click", () => {

        if (menuEmpresas.hidden) {

            abrirSelect();

        } else {

            cerrarSelect();

        }

    });

    document.addEventListener("click", event => {

        if (!selectEmpresa.contains(event.target)) {

            cerrarSelect();

        }

    });

    selectEmpresa.addEventListener("keydown", event => {

        if (event.key === "Escape") {

            cerrarSelect();

            btnSelect.focus();

        }

    });

    inicializarEquipo();

    cargarEmpresas();

    function inicializarEquipo() {

        const equipo = document.getElementById("equipo_empresa");

        if (!equipo) return;

        const btn_vincular = document.getElementById("btn_vincular");
        const texto_vincular = document.getElementById("texto_vincular");

        const form_vincular = document.getElementById("form_vincular");
        const usuario_vincular = document.getElementById("usuario_vincular");
        const btn_confirmar = document.getElementById("btn_confirmar");

        const buscar_usuario = document.getElementById("buscar_usuario");
        const lista_equipo = document.getElementById("lista_equipo");

        let usuarios_equipo = [];
        let usuarios_disponibles = [];

        let csrfToken = "";
        let procesando = false;
        let cargando = false;
        let solicitudActual = 0;

        async function consultarPHP(url, opciones = {}) {

            const token = sessionStorage.getItem("token_agw")
                || sessionStorage.getItem("token");

            const respuesta = await fetch(url, {

                cache: "no-store",
                credentials: "same-origin",

                ...opciones,

                headers: {
                    ...opciones.headers,
                    ...(token ? {
                        "Authorization": `Bearer ${encodeURIComponent(token)}`
                    } : {})
                }

            });

            let datos;

            try {

                datos = await respuesta.json();

            } catch {

                throw new Error(
                    `PHP no devolvió JSON válido (HTTP ${respuesta.status}).`
                );

            }

            if (!respuesta.ok || !datos.success) {

                throw new Error(
                    datos.mensaje ||
                    datos.error ||
                    `Error HTTP ${respuesta.status}`
                );

            }

            return datos;

        }

        function crearElemento(etiqueta, clase, texto = "") {

            const elemento = document.createElement(etiqueta);

            elemento.className = clase;

            elemento.textContent = texto ?? "";

            return elemento;

        }

        function mostrarMensaje(mensaje) {

            lista_equipo.replaceChildren(

                crearElemento(
                    "p",
                    "mensaje_equipo",
                    mensaje
                )

            );

        }

        function actualizarControles() {

            const bloqueado =
                procesando || cargando || !csrfToken;

            btn_vincular.disabled = bloqueado;

            buscar_usuario.disabled = bloqueado;

            usuario_vincular.disabled =
                bloqueado || usuarios_disponibles.length === 0;

            btn_confirmar.disabled =
                bloqueado || !usuario_vincular.value;

            lista_equipo.querySelectorAll("button").forEach(boton => {

                boton.disabled =
                    bloqueado || boton.dataset.noPermitido === "true";

            });

        }

        function mostrarDisponibles(usuarios) {

            usuario_vincular.replaceChildren(

                new Option(

                    usuarios.length
                        ? "Selecciona un usuario"
                        : "No hay usuarios disponibles",

                    ""

                )

            );

            usuarios.forEach(usuario => {

                usuario_vincular.add(

                    new Option(
                        `${usuario.nombre} - ${usuario.rol}`,
                        usuario.id_usuario
                    )

                );

            });

            actualizarControles();

        }

        async function cargarEquipo() {

            const nit = nitEmpresa.value;

            if (!nit) return false;

            const solicitud = ++solicitudActual;

            cargando = true;

            csrfToken = "";

            usuarios_equipo = [];

            usuarios_disponibles = [];

            mostrarDisponibles([]);

            mostrarMensaje("Cargando usuarios...");

            try {

                const parametros = new URLSearchParams({
                    accion: "listar",
                    nit: nit
                });

                const datos = await consultarPHP(
                    `php/gestionar_equipo.php?${parametros}`
                );

                if (
                    solicitud !== solicitudActual ||
                    nit !== nitEmpresa.value
                ) {

                    return false;

                }

                if (
                    !Array.isArray(datos.equipo) ||
                    !Array.isArray(datos.disponibles) ||
                    !datos.csrf_token
                ) {

                    throw new Error(
                        "La respuesta de gestionar_equipo.php está incompleta."
                    );

                }

                usuarios_equipo = datos.equipo;

                usuarios_disponibles = datos.disponibles;

                csrfToken = datos.csrf_token;

                mostrarDisponibles(usuarios_disponibles);

                filtrarEquipo();

                return true;

            } catch (error) {

                if (solicitud === solicitudActual) {

                    console.error("Error al cargar equipo:", error);

                    mostrarMensaje(error.message);

                }

                return false;

            } finally {

                if (solicitud === solicitudActual) {

                    cargando = false;

                    actualizarControles();

                }

            }

        }

        function cerrarFormulario() {

            form_vincular.hidden = true;

            texto_vincular.textContent = "Vincular usuario";

            btn_vincular.setAttribute(
                "aria-expanded",
                "false"
            );

            form_vincular.reset();

            actualizarControles();

        }

        nitEmpresa.addEventListener("change", () => {

            cerrarFormulario();

            buscar_usuario.value = "";

            cargarEquipo();

        });

        btn_vincular.addEventListener("click", () => {

            if (procesando || cargando || !csrfToken) return;

            if (form_vincular.hidden) {

                form_vincular.hidden = false;

                texto_vincular.textContent =
                    "Cerrar formulario";

                btn_vincular.setAttribute(
                    "aria-expanded",
                    "true"
                );

                if (!usuario_vincular.disabled) {

                    usuario_vincular.focus();

                }

            } else {

                cerrarFormulario();

            }

        });

        usuario_vincular.addEventListener(
            "change",
            actualizarControles
        );

        function mostrarEquipo(usuarios) {

            lista_equipo.replaceChildren();

            if (!usuarios.length) {

                mostrarMensaje(

                    buscar_usuario.value.trim()
                        ? "No se encontraron usuarios."
                        : "Esta empresa no tiene usuarios vinculados."

                );

                return;

            }

            usuarios.forEach(usuario => {

                const activo = usuario.estado === "ACTIVO";

                const cuentaActiva =
                    usuario.estado_usuario === "ACTIVO";

                const tarjeta = crearElemento(
                    "article",
                    "tarjeta_usuario"
                );

                const cabecera = crearElemento(
                    "div",
                    "usuario_cabecera"
                );

                const iniciales = String(usuario.nombre ?? "")
                    .trim()
                    .split(/\s+/)
                    .slice(0, 2)
                    .map(palabra => palabra.charAt(0))
                    .join("")
                    .toUpperCase();

                const avatar = crearElemento(
                    "div",
                    "usuario_avatar",
                    iniciales
                );

                const detalles = crearElemento(
                    "div",
                    "usuario_detalles"
                );

                const nombre = crearElemento(
                    "strong",
                    "usuario_nombre",
                    usuario.nombre
                );

                const correo = crearElemento(
                    "span",
                    "usuario_correo",
                    usuario.correo_electronico
                );

                const etiquetas = crearElemento(
                    "div",
                    "usuario_etiquetas"
                );

                const rol = crearElemento(
                    "span",
                    "usuario_rol",
                    usuario.rol
                );

                const estado = crearElemento(

                    "span",

                    `usuario_estado ${
                        activo && cuentaActiva
                            ? "acceso_habilitado"
                            : "acceso_pausado"
                    }`,

                    !cuentaActiva
                        ? "Usuario inactivo"
                        : activo
                            ? "Acceso habilitado"
                            : "Acceso pausado"

                );

                etiquetas.append(rol, estado);

                detalles.append(
                    nombre,
                    correo,
                    etiquetas
                );

                cabecera.append(avatar, detalles);

                const fecha = crearElemento(
                    "p",
                    "usuario_fecha",
                    `Vinculado el ${usuario.fecha_de_asignacion ?? ""}`
                );

                const acciones = crearElemento(
                    "div",
                    "usuario_acciones"
                );

                const btn_acceso = crearElemento(

                    "button",

                    "btn_acceso",

                    activo
                        ? "Pausar acceso"
                        : "Habilitar acceso"

                );

                btn_acceso.type = "button";

                btn_acceso.dataset.noPermitido =
                    String(!activo && !cuentaActiva);

                btn_acceso.addEventListener("click", () => {

                    gestionarEquipo("cambiar_acceso", {

                        id_usuario: usuario.id_usuario,

                        estado: activo
                            ? "SUSPENDIDO"
                            : "ACTIVO"

                    });

                });

                const btn_desvincular = crearElemento(
                    "button",
                    "btn_desvincular",
                    "Desvincular"
                );

                btn_desvincular.type = "button";

                btn_desvincular.addEventListener("click", async () => {

                    if (procesando || cargando || !csrfToken) return;

                    const confirmado = await agwConfirmar(
                        `¿Deseas desvincular a ${usuario.nombre} de esta empresa?`,
                        {
                            tipo: "error",
                            titulo: "Desvincular usuario",
                            textoAceptar: "Desvincular"
                        }
                    );

                    if (!confirmado) return;

                    gestionarEquipo("desvincular", {

                        id_usuario: usuario.id_usuario

                    });

                });

                acciones.append(
                    btn_acceso,
                    btn_desvincular
                );

                tarjeta.append(
                    cabecera,
                    fecha,
                    acciones
                );

                lista_equipo.append(tarjeta);

            });

            actualizarControles();

        }

        function filtrarEquipo() {

            const busqueda = normalizar(buscar_usuario.value);

            mostrarEquipo(

                usuarios_equipo.filter(usuario =>

                    [
                        usuario.nombre,
                        usuario.correo_electronico,
                        usuario.rol,
                        usuario.id_usuario
                    ]

                    .some(valor =>
                        normalizar(valor).includes(busqueda)
                    )

                )

            );

        }

        buscar_usuario.addEventListener(
            "input",
            filtrarEquipo
        );

        async function gestionarEquipo(accion, datos) {

            if (
                procesando ||
                cargando ||
                !nitEmpresa.value ||
                !csrfToken
            ) {

                return false;

            }

            const nit = nitEmpresa.value;

            procesando = true;

            cerrarSelect();

            btnSelect.disabled = true;

            actualizarControles();

            try {

                await consultarPHP(
                    "php/gestionar_equipo.php",
                    {
                        method: "POST",

                        headers: {

                            "Content-Type": "application/json",

                            "X-CSRF-Token": csrfToken

                        },

                        body: JSON.stringify({

                            accion: accion,

                            nit: nit,

                            ...datos

                        })

                    }

                );

                await cargarEquipo();

                return true;

            } catch (error) {

                console.error("Error al gestionar equipo:", error);

                await agwAlerta(
                    error.message || "No fue posible completar la operación.",
                    "error",
                    "Error"
                );

                await cargarEquipo();

                return false;

            } finally {

                procesando = false;

                btnSelect.disabled = empresas.length === 0;

                actualizarControles();

            }

        }

        form_vincular.addEventListener("submit", async evento => {

            evento.preventDefault();

            const id_usuario = usuario_vincular.value;

            if (
                !id_usuario ||
                procesando ||
                cargando
            ) return;

            if (await gestionarEquipo("vincular", {
                id_usuario: id_usuario
            })) {

                cerrarFormulario();

            }

        });

        cerrarFormulario();

        mostrarDisponibles([]);

        mostrarMensaje(
            "Selecciona una empresa para visualizar su equipo."
        );

        if (nitEmpresa.value) {

            cargarEquipo();

        }

    }

});