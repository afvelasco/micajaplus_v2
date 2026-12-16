(() => {
    "use strict";

    const API = "";

    const notificarSesion = (tipo) => {
        if (typeof window.notificarEventoSesionAGW === "function") {
            window.notificarEventoSesionAGW(tipo);
            return;
        }
        const evento = { tipo, id: `form-${Date.now()}`, ts: Date.now() };
        try {
            if (typeof BroadcastChannel !== "undefined") {
                const canal = new BroadcastChannel("micajaplus_sesion_unica");
                canal.postMessage(evento);
                canal.close();
            }
        } catch { /* noop */ }
        try {
            localStorage.setItem("agw_sesion_unica_evento", JSON.stringify(evento));
        } catch { /* noop */ }
    };

    const obtenerToken = () =>
        sessionStorage.getItem("token_agw") || sessionStorage.getItem("token") || "";

    const cabecerasAuth = () => {
        const token = obtenerToken();
        return token ? { Authorization: `Bearer ${encodeURIComponent(token)}` } : {};
    };

    const crearElemento = (etiqueta, clase, texto = "") => {
        const el = document.createElement(etiqueta);
        if (clase) el.className = clase;
        el.textContent = texto ?? "";
        return el;
    };

    const ICONOS_ALERTA = {
        error: '<svg viewBox="0 0 640 640" xmlns="http://www.w3.org/2000/svg"><path d="M320 32C160.9 32 32 160.9 32 320C32 479.1 160.9 608 320 608C479.1 608 608 479.1 608 320C608 160.9 479.1 32 320 32zM320 480C302.3 480 288 465.7 288 448C288 430.3 302.3 416 320 416C337.7 416 352 430.3 352 448C352 465.7 337.7 480 320 480zM320 160C337.7 160 352 174.3 352 192L352 352C352 369.7 337.7 384 320 384C302.3 384 288 369.7 288 352L288 192C288 174.3 302.3 160 320 160z"/></svg>',
        exito: '<svg viewBox="0 0 640 640" xmlns="http://www.w3.org/2000/svg"><path d="M320 32C160.9 32 32 160.9 32 320C32 479.1 160.9 608 320 608C479.1 608 608 479.1 608 320C608 160.9 479.1 32 320 32zM464.9 206L296.9 398C293 402.6 287.3 405.3 281.4 405.3C276.5 405.3 271.6 403.6 267.6 400.2L179.6 325.6C171.8 319 170.9 307.2 177.5 299.4C184.1 291.6 195.9 290.7 203.7 297.3L279.6 361.6L439.5 176.5C446.8 168.4 459.2 167.8 467.3 175.2C475.4 182.6 476 195 468.6 203.1L464.9 206z"/></svg>',
        info: '<svg viewBox="0 0 640 640" xmlns="http://www.w3.org/2000/svg"><path d="M320 32C160.9 32 32 160.9 32 320C32 479.1 160.9 608 320 608C479.1 608 608 479.1 608 320C608 160.9 479.1 32 320 32zM320 176C337.7 176 352 190.3 352 208C352 225.7 337.7 240 320 240C302.3 240 288 225.7 288 208C288 190.3 302.3 176 320 176zM320 464C302.3 464 288 449.7 288 432L288 304C288 286.3 302.3 272 320 272C337.7 272 352 286.3 352 304L352 432C352 449.7 337.7 464 320 464z"/></svg>'
    };

    const mostrarAlertaAGW = ({ tipo = "info", titulo = "", mensaje = "", textoAceptar = "Aceptar", textoCancelar = "" } = {}) =>
        new Promise((resolver) => {
            const dialogo = document.createElement("dialog");
            dialogo.className = "agw-dialogo";
            dialogo.dataset.tipo = tipo;

            const caja = crearElemento("div", "agw-dialogo__caja");
            const icono = crearElemento("span", "agw-dialogo__icono");
            icono.innerHTML = ICONOS_ALERTA[tipo] || ICONOS_ALERTA.info;

            const encabezado = crearElemento("h2", "agw-dialogo__titulo", titulo);
            if (!titulo) encabezado.hidden = true;

            const cuerpo = crearElemento("p", "agw-dialogo__mensaje", mensaje);
            const acciones = crearElemento("div", "agw-dialogo__acciones");

            const cerrar = (resultado) => {
                if (dialogo.open) dialogo.close();
                dialogo.remove();
                resolver(resultado);
            };

            if (textoCancelar) {
                const btnCancelar = crearElemento("button", "agw-dialogo__btn agw-dialogo__btn--cancelar", textoCancelar);
                btnCancelar.type = "button";
                btnCancelar.addEventListener("click", () => cerrar(false));
                acciones.append(btnCancelar);
            }

            const btnAceptar = crearElemento("button", "agw-dialogo__btn agw-dialogo__btn--aceptar", textoAceptar);
            btnAceptar.type = "button";
            btnAceptar.addEventListener("click", () => cerrar(true));
            acciones.append(btnAceptar);

            caja.append(icono, encabezado, cuerpo, acciones);
            dialogo.append(caja);
            dialogo.addEventListener("cancel", (evento) => {
                evento.preventDefault();
                cerrar(false);
            });
            document.body.append(dialogo);
            dialogo.showModal();
            btnAceptar.focus();
        });

    const alertaError = (respuesta, datos, mensajeRespaldo) => {
        const estado = respuesta?.status || 0;
        let titulo = "No se pudo completar";
        if (estado === 429) titulo = "Demasiados intentos";
        else if (estado === 401 || estado === 403) titulo = "Acceso denegado";
        else if (estado >= 500) titulo = "Error del servidor";
        const mensaje = (datos && (datos.error || datos.mensaje)) || mensajeRespaldo;
        return mostrarAlertaAGW({ tipo: "error", titulo, mensaje });
    };

    const alertaConexion = () => mostrarAlertaAGW({
        tipo: "error",
        titulo: "Sin conexión",
        mensaje: "No fue posible comunicarse con el servidor. Verifique su conexión e inténtelo de nuevo."
    });

    const postJson = async (ruta, cuerpo) => {
        const respuesta = await fetch(`${API}${ruta}`, {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json", ...cabecerasAuth() },
            body: JSON.stringify(cuerpo)
        });
        let datos = {};
        try {
            datos = await respuesta.json();
        } catch {
            datos = {};
        }
        return { respuesta, datos };
    };

    document.addEventListener("DOMContentLoaded", () => {
        iniciarMenuUsuarios();
        iniciarToggleContrasena();
        iniciarLogin();
        iniciarRecuperar();
        iniciarCodigo();
        iniciarNuevaClave();
        iniciarListaUsuarios();
        iniciarCrearUsuario();
        iniciarSelectorEmpresas();
    });

    const PERMISOS_MODULOS_MENU = {
        empresas: ["CONTADOR", "AUXILIAR", "TESORERO", "FACTURADOR", "ALMACEN", "VENDEDORES"],
        compras: ["CONTADOR", "AUXILIAR", "ALMACEN"],
        ventas: ["CONTADOR", "AUXILIAR", "FACTURADOR", "VENDEDORES"],
        usuarios: ["CONTADOR"],
        iva: ["CONTADOR"]
    };

    const MODULOS_MENU = [
        {
            titulo: "Empresas",
            roles: PERMISOS_MODULOS_MENU.empresas,
            ambitoGlobal: false,
            enlaces: [
                { texto: "Información de empresa", href: "/informacion_empresa.html", requiereEmpresa: true, roles: PERMISOS_MODULOS_MENU.empresas, ambitoGlobal: false },
                { texto: "Gestión de IVA", href: "/iva.html", requiereEmpresa: false, roles: PERMISOS_MODULOS_MENU.iva, ambitoGlobal: true },
                { texto: "Reportes", href: "/reportes.html", requiereEmpresa: true, roles: ["CONTADOR"], ambitoGlobal: false },
                { texto: "Cambiar de empresa", href: "/dashboard_principal.html", requiereEmpresa: false, roles: PERMISOS_MODULOS_MENU.empresas, ambitoGlobal: false }
            ]
        },
        {
            titulo: "Compras",
            roles: PERMISOS_MODULOS_MENU.compras,
            ambitoGlobal: false,
            requiereEmpresa: true,
            enlaces: [
                { texto: "Compras", href: "/compras/comprasFrontend/compras.html", requiereEmpresa: true, roles: PERMISOS_MODULOS_MENU.compras, ambitoGlobal: false },
                { texto: "Proveedores", href: "/compras/comprasFrontend/proveedores.html", requiereEmpresa: true, roles: PERMISOS_MODULOS_MENU.compras, ambitoGlobal: false },
                { texto: "Catálogo", href: "/compras/comprasFrontend/catalogo.html", requiereEmpresa: true, roles: PERMISOS_MODULOS_MENU.compras, ambitoGlobal: false }
            ]
        },
        {
            titulo: "Ventas",
            roles: PERMISOS_MODULOS_MENU.ventas,
            ambitoGlobal: false,
            requiereEmpresa: true,
            enlaces: [
                { texto: "Ventas", href: "/ventas/Frontend/screen_ventas/ventas.html", requiereEmpresa: true, roles: PERMISOS_MODULOS_MENU.ventas, ambitoGlobal: false },
                { texto: "Clientes", href: "/ventas/Frontend/screen_ventas/clientes.html", requiereEmpresa: true, roles: PERMISOS_MODULOS_MENU.ventas, ambitoGlobal: false },
                { texto: "Productos y servicios", href: "/ventas/Frontend/screen_ventas/servicios_productos.html", requiereEmpresa: true, roles: PERMISOS_MODULOS_MENU.ventas, ambitoGlobal: false }
            ]
        },
        {
            titulo: "Usuarios",
            roles: PERMISOS_MODULOS_MENU.usuarios,
            ambitoGlobal: true,
            enlaces: [
                { texto: "Crear usuarios", href: "/x/crea_usuarios.html", requiereEmpresa: false, roles: PERMISOS_MODULOS_MENU.usuarios, ambitoGlobal: true },
                { texto: "Vincular usuarios", href: "/x/vincular_usuario.html", requiereEmpresa: false, roles: PERMISOS_MODULOS_MENU.usuarios, ambitoGlobal: true }
            ]
        }
    ];

    function obtenerRolesMenuUsuarios() {
        const nit = (
            sessionStorage.getItem("id_empresa_activa")
            || sessionStorage.getItem("empresa_activa_agw")
            || ""
        ).trim();
        const hayEmpresa = /^\d{1,11}$/.test(nit);

        let rolGlobal = String(sessionStorage.getItem("rol_global_agw") || "").trim().toUpperCase();
        if (!rolGlobal) {
            for (const clave of ["usuario_agw", "usuario"]) {
                const crudo = sessionStorage.getItem(clave) || localStorage.getItem(clave);
                if (!crudo) continue;
                try {
                    const usr = JSON.parse(crudo);
                    const r = String(usr?.rol || "").trim().toUpperCase();
                    if (r) {
                        rolGlobal = r;
                        break;
                    }
                } catch { /* noop */ }
            }
        }

        let rolEmpresa = "";
        if (hayEmpresa) {
            const empresasRaw = sessionStorage.getItem("empresas_agw") || localStorage.getItem("empresas_agw");
            if (empresasRaw) {
                try {
                    const lista = JSON.parse(empresasRaw);
                    if (Array.isArray(lista)) {
                        const emp = lista.find((item) => String(item?.nit || item?.nit_empresa || "").trim() === nit);
                        rolEmpresa = String(emp?.rol_en_empresa || emp?.rol || "").trim().toUpperCase();
                    }
                } catch { /* noop */ }
            }
        }

        const rolEfectivo = (hayEmpresa ? (rolEmpresa || rolGlobal) : rolGlobal) || rolEmpresa;
        return { hayEmpresa, rolGlobal: rolGlobal || rolEfectivo, rolEfectivo };
    }

    function tienePermisoMenuUsuarios(rol, permitidos) {
        if (!Array.isArray(permitidos) || permitidos.length === 0) return true;
        if (!rol) return false;
        return permitidos.includes(rol);
    }

    function iniciarMenuUsuarios() {
        const menuLateral = document.getElementById("menu-lateral");
        const paginaActual = (document.body.dataset.menu || "").toLowerCase();
        if (!menuLateral || !paginaActual) return;

        const nombreArchivo = (href) => {
            try {
                return new URL(href, window.location.origin).pathname.split("/").pop().toLowerCase();
            } catch {
                return "";
            }
        };

        const { hayEmpresa, rolGlobal, rolEfectivo } = obtenerRolesMenuUsuarios();
        const modulosVisibles = MODULOS_MENU
            .filter((modulo) => tienePermisoMenuUsuarios(modulo.ambitoGlobal ? rolGlobal : rolEfectivo, modulo.roles))
            .map((modulo) => ({
                ...modulo,
                enlaces: modulo.enlaces.filter((enlace) => tienePermisoMenuUsuarios(enlace.ambitoGlobal ? rolGlobal : rolEfectivo, enlace.roles))
            }))
            .filter((modulo) => modulo.enlaces.length > 0);

        const opcionesHtml = modulosVisibles.map((modulo) => {
            const activo = modulo.enlaces.some((enlace) => nombreArchivo(enlace.href) === paginaActual);
            const bloqueado = Boolean(modulo.requiereEmpresa && !hayEmpresa);
            const enlacesHtml = modulo.enlaces.map((enlace) => {
                const enlaceActivo = nombreArchivo(enlace.href) === paginaActual;
                const oculto = Boolean((modulo.requiereEmpresa || enlace.requiereEmpresa) && !hayEmpresa);
                return `<li${oculto ? " hidden" : ""}><a href="${enlace.href}"${enlaceActivo ? ' class="enlace-activo"' : ""}>${enlace.texto}</a></li>`;
            }).join("");
            return `<div class="modulo_menu${activo ? " modulo_activo abierta" : ""}${bloqueado ? " bloqueada" : ""}">`
                + `<a href="#" class="enlace_modulo" aria-expanded="${activo}"${bloqueado ? ' aria-disabled="true" title="Primero selecciona una empresa"' : ""}>${modulo.titulo}</a>`
                + `<ul class="submenu">${enlacesHtml}</ul></div>`;
        }).join("");

        menuLateral.innerHTML =
            '<div id="zona_marca">'
            + '<div id="logo"><figure><img src="insumos/simbolo_micajaplus.png" alt="Logo MiCaja+"></figure></div>'
            + '<div id="texto_marca"><h2>MiCaja+</h2><p>Gestión Contable</p></div>'
            + '</div>'
            + '<nav class="navegacion-principal"><p>MENÚ PRINCIPAL</p>' + opcionesHtml
            + '<button type="button" class="boton-cerrar-sesion" data-logout>Cerrar sesión</button>'
            + '</nav>';

        const opciones = menuLateral.querySelectorAll(".modulo_menu");
        opciones.forEach((opcion) => {
            opcion.querySelector(".enlace_modulo").addEventListener("click", (evento) => {
                evento.preventDefault();
                const yaEstabaAbierta = opcion.classList.contains("abierta");
                opciones.forEach((otra) => {
                    otra.classList.remove("abierta");
                    otra.querySelector(".enlace_modulo").setAttribute("aria-expanded", "false");
                });
                if (!yaEstabaAbierta) {
                    opcion.classList.add("abierta");
                    opcion.querySelector(".enlace_modulo").setAttribute("aria-expanded", "true");
                }
            });
        });

        const botonMenu = document.getElementById("boton-menu");
        if (botonMenu) {
            botonMenu.addEventListener("click", () => {
                document.body.classList.toggle("menu-abierto");
            });
            document.addEventListener("click", (evento) => {
                if (!menuLateral.contains(evento.target) && !botonMenu.contains(evento.target)) {
                    document.body.classList.remove("menu-abierto");
                }
            });
        }
    }

    function iniciarToggleContrasena() {
        document.querySelectorAll(".toggle-contrasena").forEach((boton) => {
            const contenedor = boton.closest(".input-icono");
            const campo = contenedor?.querySelector('input[type="password"], input[type="text"]');
            const svgs = boton.querySelectorAll("svg");
            const ojoAbierto = svgs[0];
            const ojoCerrado = svgs[1];
            if (!campo || !ojoAbierto || !ojoCerrado) return;

            ojoAbierto.hidden = false;
            ojoCerrado.hidden = false;
            ojoAbierto.style.display = "none";
            ojoCerrado.style.display = "block";

            boton.addEventListener("click", () => {
                const visible = campo.type === "password";
                campo.type = visible ? "text" : "password";
                ojoAbierto.style.display = visible ? "block" : "none";
                ojoCerrado.style.display = visible ? "none" : "block";
                ojoAbierto.hidden = !visible;
                ojoCerrado.hidden = visible;
                boton.setAttribute("aria-label", visible ? "Ocultar contraseña" : "Mostrar contraseña");
                boton.setAttribute("aria-pressed", String(visible));
            });
        });
    }

    function iniciarLogin() {
        const form = document.querySelector("#form-login");
        if (!form) return;

        let enviando = false;
        form.addEventListener("submit", async (evento) => {
            evento.preventDefault();
            if (enviando) return;

            const campoIdentificacion = form.querySelector("#identificacion");
            const campoContrasena = form.querySelector("#contrasena") || form.querySelector("#contraseña");
            const identificacion = (campoIdentificacion?.value || "").trim();
            const contrasena = campoContrasena?.value || "";

            const boton = form.querySelector('button[type="submit"]');
            enviando = true;
            if (boton) boton.disabled = true;

            try {
                const { respuesta, datos } = await postJson("/agw/login", {
                    identificacion,
                    contrasena,
                    plataforma: "WEB"
                });

                if (!respuesta.ok || !datos.ok) {
                    await alertaError(respuesta, datos, "Documento o contraseña incorrectos.");
                    return;
                }

                sessionStorage.setItem("token", datos.token);
                sessionStorage.setItem("token_agw", datos.token);
                sessionStorage.setItem("usuario", JSON.stringify(datos.usuario));
                sessionStorage.setItem("usuario_agw", JSON.stringify(datos.usuario));
                sessionStorage.setItem("empresas_agw", JSON.stringify(datos.empresas || []));
                notificarSesion("NUEVA_SESION");
                window.location.href = datos.redirigir_a || "index.html";
            } catch {
                await alertaConexion();
            } finally {
                enviando = false;
                if (boton) boton.disabled = false;
            }
        });
    }

    function iniciarRecuperar() {
        const form = document.querySelector("#form-recuperar")
            || document.querySelector("#formulario_recu form");
        if (!form) return;

        let enviando = false;
        form.addEventListener("submit", async (evento) => {
            evento.preventDefault();
            if (enviando) return;

            const campoCorreo = form.querySelector('input[type="email"], input[name="gmail"], #correo_electronico, #correo');
            const correo = (campoCorreo?.value || "").trim().toLowerCase();
            if (!correo) return;

            const boton = form.querySelector('button[type="submit"]');
            enviando = true;
            if (boton) boton.disabled = true;

            try {
                const { respuesta, datos } = await postJson("/agw/enviar-codigo", {
                    correo_electronico: correo
                });

                if (!respuesta.ok || !datos.ok) {
                    await alertaError(respuesta, datos, "No fue posible enviar el enlace de recuperación.");
                    return;
                }

                sessionStorage.setItem("correo_recuperacion", correo);
                const cooldown = Number(datos.cooldown_segundos);
                if (Number.isFinite(cooldown) && cooldown > 0) {
                    sessionStorage.setItem(
                        "codigo_reenvio_hasta",
                        String(Date.now() + cooldown * 1000)
                    );
                }
                window.location.href = "codigo.html";
            } catch {
                await alertaConexion();
            } finally {
                enviando = false;
                if (boton) boton.disabled = false;
            }
        });
    }

    function iniciarCodigo() {
        const form = document.querySelector("#form-codigo")
            || document.querySelector("#formulario_codigo form");
        if (!form) return;

        const correo = sessionStorage.getItem("correo_recuperacion") || "";
        if (!correo) {
            window.location.replace("recuperar.html");
            return;
        }

        const inputs = Array.from(form.querySelectorAll(".codigo"));
        const mensaje = document.getElementById("mensaje");
        const mensajeReenvio = document.getElementById("mensaje-reenvio");
        const boton = form.querySelector('button[type="submit"]');
        const botonReenvio = document.getElementById("reenviar-codigo");
        let enviando = false;
        let reenviando = false;
        let temporizadorReenvio = null;
        let temporizadorMensaje = null;
        let temporizadorMensajeReenvio = null;

        const mostrarMensajeTemporal = (texto) => {
            if (!mensaje) return;
            clearTimeout(temporizadorMensaje);
            mensaje.textContent = texto;
            temporizadorMensaje = setTimeout(() => {
                mensaje.textContent = "";
                temporizadorMensaje = null;
            }, 5000);
        };

        const limpiarMensaje = () => {
            clearTimeout(temporizadorMensaje);
            temporizadorMensaje = null;
            if (mensaje) mensaje.textContent = "";
        };

        const mostrarMensajeReenvio = (texto) => {
            if (!mensajeReenvio) return;
            clearTimeout(temporizadorMensajeReenvio);
            mensajeReenvio.textContent = texto;
            temporizadorMensajeReenvio = setTimeout(() => {
                mensajeReenvio.textContent = "";
                temporizadorMensajeReenvio = null;
            }, 5000);
        };

        const limpiarMensajeReenvio = () => {
            clearTimeout(temporizadorMensajeReenvio);
            temporizadorMensajeReenvio = null;
            if (mensajeReenvio) mensajeReenvio.textContent = "";
        };

        const formatearTiempo = (segundos) => {
            const horas = Math.floor(segundos / 3600);
            const minutos = Math.floor((segundos % 3600) / 60);
            const restantes = segundos % 60;
            const formato = (valor) => String(valor).padStart(2, "0");
            return horas > 0
                ? `${formato(horas)}:${formato(minutos)}:${formato(restantes)}`
                : `${formato(minutos)}:${formato(restantes)}`;
        };

        const actualizarTemporizadorReenvio = () => {
            if (!botonReenvio) return 0;
            const vence = Number(sessionStorage.getItem("codigo_reenvio_hasta") || 0);
            const segundos = Number.isFinite(vence)
                ? Math.max(0, Math.ceil((vence - Date.now()) / 1000))
                : 0;

            if (segundos === 0) sessionStorage.removeItem("codigo_reenvio_hasta");
            botonReenvio.disabled = reenviando || segundos > 0;
            botonReenvio.textContent = segundos > 0
                ? `Reenviar código en ${formatearTiempo(segundos)}`
                : "Reenviar código";
            return segundos;
        };

        const iniciarTemporizadorReenvio = (duracion) => {
            const segundos = Math.max(0, Math.ceil(Number(duracion) || 0));
            if (segundos === 0) {
                actualizarTemporizadorReenvio();
                return;
            }

            sessionStorage.setItem(
                "codigo_reenvio_hasta",
                String(Date.now() + segundos * 1000)
            );
            if (temporizadorReenvio) clearInterval(temporizadorReenvio);
            actualizarTemporizadorReenvio();
            temporizadorReenvio = setInterval(() => {
                if (actualizarTemporizadorReenvio() === 0) {
                    clearInterval(temporizadorReenvio);
                    temporizadorReenvio = null;
                }
            }, 1000);
        };

        if (botonReenvio) {
            if (actualizarTemporizadorReenvio() > 0) {
                temporizadorReenvio = setInterval(() => {
                    if (actualizarTemporizadorReenvio() === 0) {
                        clearInterval(temporizadorReenvio);
                        temporizadorReenvio = null;
                    }
                }, 1000);
            }

            botonReenvio.addEventListener("click", async () => {
                if (reenviando || enviando || actualizarTemporizadorReenvio() > 0) return;
                limpiarMensajeReenvio();
                reenviando = true;
                actualizarTemporizadorReenvio();

                try {
                    const { respuesta, datos } = await postJson("/agw/enviar-codigo", {
                        correo_electronico: correo
                    });

                    if (!respuesta.ok || !datos.ok) {
                        const cooldown = Number(datos.cooldown_segundos);
                        if (respuesta.status === 429 && cooldown > 0) {
                            iniciarTemporizadorReenvio(cooldown);
                        }
                        mostrarMensajeReenvio(respuesta.status === 429
                            ? "Se alcanzó el límite de solicitudes. Espere a que finalice el contador."
                            : datos.error || "No fue posible reenviar el código.");
                        return;
                    }

                    inputs.forEach((input) => { input.value = ""; });
                    if (inputs[0]) inputs[0].focus();
                    mostrarMensajeReenvio("Revise su correo para ingresar el nuevo código.");
                    iniciarTemporizadorReenvio(datos.cooldown_segundos || 60);
                } catch {
                    mostrarMensajeReenvio("No fue posible reenviar el código. Verifique su conexión e inténtelo de nuevo.");
                } finally {
                    reenviando = false;
                    actualizarTemporizadorReenvio();
                }
            });
        }

        inputs.forEach((input, idx) => {
            input.addEventListener("input", () => {
                limpiarMensaje();
                input.value = input.value.replace(/\D/g, "").slice(0, 1);
                if (input.value && idx < inputs.length - 1) inputs[idx + 1].focus();
            });
            input.addEventListener("keydown", (e) => {
                if (e.key === "Backspace" && !input.value && idx > 0) inputs[idx - 1].focus();
            });
            input.addEventListener("paste", (e) => {
                e.preventDefault();
                const digitos = (e.clipboardData.getData("text") || "").replace(/\D/g, "").slice(0, 4);
                digitos.split("").forEach((d, i) => {
                    if (inputs[i]) inputs[i].value = d;
                });
                inputs[Math.min(digitos.length, inputs.length - 1)].focus();
            });
        });

        form.addEventListener("submit", async (evento) => {
            evento.preventDefault();
            if (enviando || reenviando) return;

            const codigo = inputs.map((i) => i.value.trim()).join("");
            if (codigo.length !== 4) {
                mostrarMensajeTemporal("Ingrese los 4 dígitos del código.");
                return;
            }

            enviando = true;
            if (boton) boton.disabled = true;

            try {
                const { respuesta, datos } = await postJson("/agw/verificar-codigo", {
                    correo_electronico: correo,
                    codigo
                });

                if (!respuesta.ok || !datos.ok) {
                    if (respuesta.status === 429) {
                        await alertaError(
                            respuesta,
                            datos,
                            "Espere antes de solicitar o verificar otro código."
                        );
                        sessionStorage.removeItem("correo_recuperacion");
                        window.location.replace("recuperar.html");
                        return;
                    }
                    mostrarMensajeTemporal(datos.error || "Código incorrecto o expirado.");
                    return;
                }

                sessionStorage.removeItem("correo_recuperacion");
                sessionStorage.removeItem("codigo_reenvio_hasta");
                sessionStorage.setItem("token_recuperacion", datos.token_recuperacion);
                window.location.href = "nuevacontra.html";
            } catch {
                mostrarMensajeTemporal("No fue posible verificar el código. Inténtelo de nuevo.");
            } finally {
                enviando = false;
                if (boton && !inputs.some((i) => i.disabled)) boton.disabled = false;
            }
        });
    }

    function iniciarNuevaClave() {
        const form = document.querySelector("#form-nueva-clave")
            || document.querySelector("#form-nuevacontra")
            || document.querySelector("#formulario_crear form");
        if (!form) return;

        let enviando = false;
        form.addEventListener("submit", async (evento) => {
            evento.preventDefault();
            if (enviando) return;

            const nuevaContrasena = (form.querySelector("#contrasena, #nueva_contrasena")?.value) || "";
            const confirmarContrasena = (form.querySelector("#confirmar, #confirmar_contrasena")?.value) || "";
            const token = new URLSearchParams(window.location.search).get("token")
                || sessionStorage.getItem("token_recuperacion")
                || sessionStorage.getItem("token_recuperacion_agw")
                || "";

            if (nuevaContrasena.length < 8 || nuevaContrasena.length > 15) {
                await mostrarAlertaAGW({
                    tipo: "info",
                    titulo: "Longitud inválida",
                    mensaje: "La contraseña debe tener entre 8 y 15 caracteres."
                });
                return;
            }
            if (nuevaContrasena !== confirmarContrasena) {
                await mostrarAlertaAGW({ tipo: "info", titulo: "No coinciden", mensaje: "Las contraseñas escritas no coinciden." });
                return;
            }
            if (!token) {
                await mostrarAlertaAGW({ tipo: "error", titulo: "Enlace inválido", mensaje: "El código de recuperación es inválido o expiró. Solicítelo nuevamente." });
                window.location.href = "recuperar.html";
                return;
            }

            const boton = form.querySelector('button[type="submit"]');
            enviando = true;
            if (boton) boton.disabled = true;

            try {
                const { respuesta, datos } = await postJson("/agw/nueva-clave", {
                    token_recuperacion: token,
                    nueva_contrasena: nuevaContrasena
                });

                if (!respuesta.ok || !datos.ok) {
                    await alertaError(respuesta, datos, "No fue posible cambiar la contraseña.");
                    if (datos.redirigir_a) window.location.href = datos.redirigir_a;
                    return;
                }

                sessionStorage.removeItem("token_recuperacion");
                sessionStorage.removeItem("token_recuperacion_agw");
                notificarSesion("CERRAR_TODAS");
                await mostrarAlertaAGW({
                    tipo: "exito",
                    titulo: "Contraseña actualizada",
                    mensaje: datos.mensaje || "Su contraseña se actualizó correctamente. Inicie sesión de nuevo."
                });
                window.location.href = "index.html";
            } catch {
                await alertaConexion();
            } finally {
                enviando = false;
                if (boton) boton.disabled = false;
            }
        });
    }

    function iniciarListaUsuarios() {
        const listaUsuarios = document.getElementById("lista-usuarios");
        if (!listaUsuarios) return;

        function crearTarjetaUsuario(usuario) {
            const activo = usuario.estado === "ACTIVO";
            const tarjeta = crearElemento("article", "tarjeta-usuario");
            const datosUsuario = crearElemento("div", "datos-usuario");
            const info = crearElemento("div", "informacion-usuario");

            info.append(
                crearElemento("h3", "", usuario.nombre),
                crearElemento("p", "correo-usuario", usuario.correo_electronico),
                crearElemento("p", "identificacion-usuario", `Identificación: ${usuario.identificacion ?? ""}`)
            );

            const estado = crearElemento(
                "span",
                `estado-usuario ${activo ? "activo" : "inactivo"}`,
                activo ? "ACTIVO" : "INACTIVO"
            );
            datosUsuario.append(info, estado);

            const acciones = crearElemento("div", "acciones-usuario");
            const interruptor = crearElemento("button", `interruptor ${activo ? "activo" : "inactivo"}`);
            interruptor.type = "button";
            interruptor.setAttribute("role", "switch");
            interruptor.setAttribute("aria-checked", String(activo));
            interruptor.setAttribute("aria-label", `Cambiar acceso de ${usuario.nombre ?? ""}`);
            interruptor.append(crearElemento("span", "circulo-interruptor"));
            interruptor.addEventListener("click", () => cambiarEstado(usuario.id_usuario, interruptor));

            acciones.append(crearElemento("span", "", "Acceso al sistema"), interruptor);
            tarjeta.append(datosUsuario, acciones);
            return tarjeta;
        }

        async function cargarUsuarios() {
            try {
                const respuesta = await fetch("php/consultar_usuarios.php", {
                    cache: "no-store",
                    credentials: "same-origin",
                    headers: cabecerasAuth()
                });
                const datos = await respuesta.json();
                if (!respuesta.ok) throw new Error(datos.error || `Error HTTP ${respuesta.status}`);
                if (!Array.isArray(datos)) throw new Error("La respuesta de usuarios no es una lista válida.");

                listaUsuarios.replaceChildren();
                if (datos.length === 0) {
                    listaUsuarios.textContent = "No hay usuarios registrados.";
                    return;
                }

                const marcaTiempo = (usuario) => Date.parse(String(usuario.marca_tiempo ?? "").replace(" ", "T")) || 0;
                const recientesPrimero = (a, b) => marcaTiempo(b) - marcaTiempo(a);
                const grupos = [
                    { titulo: "Usuarios activos", vacio: "No hay usuarios activos.", clase: "activos",
                      usuarios: datos.filter((u) => u.estado === "ACTIVO").sort(recientesPrimero) },
                    { titulo: "Usuarios inactivos", vacio: "No hay usuarios inactivos.", clase: "inactivos",
                      usuarios: datos.filter((u) => u.estado !== "ACTIVO").sort(recientesPrimero) }
                ];

                for (const grupo of grupos) {
                    const seccion = crearElemento("section", `grupo-usuarios ${grupo.clase}`);
                    const encabezado = crearElemento("h3", "titulo-grupo", grupo.titulo);
                    encabezado.append(crearElemento("span", "contador-grupo", String(grupo.usuarios.length)));
                    seccion.append(encabezado);

                    if (grupo.usuarios.length === 0) {
                        seccion.append(crearElemento("p", "sin-usuarios", grupo.vacio));
                    } else {
                        const cuadricula = crearElemento("div", "cuadricula-usuarios");
                        for (const usuario of grupo.usuarios) cuadricula.append(crearTarjetaUsuario(usuario));
                        seccion.append(cuadricula);
                    }
                    listaUsuarios.append(seccion);
                }
            } catch {
                listaUsuarios.textContent = "No se pudieron cargar los usuarios.";
            }
        }

        async function cambiarEstado(idUsuario, interruptor) {
            if (!idUsuario || interruptor.disabled) return;
            interruptor.disabled = true;

            try {
                const respuesta = await fetch("php/cambiar_estado.php", {
                    method: "POST",
                    credentials: "same-origin",
                    headers: { "Content-Type": "application/json", ...cabecerasAuth() },
                    body: JSON.stringify({ id_usuario: String(idUsuario) })
                });
                const resultado = await respuesta.json();
                if (!respuesta.ok || !resultado.correcto) {
                    await alertaError(respuesta, resultado, "No fue posible cambiar el estado del usuario.");
                    interruptor.disabled = false;
                    return;
                }
                await cargarUsuarios();
            } catch {
                await alertaConexion();
                interruptor.disabled = false;
            }
        }

        document.addEventListener("usuarios:recargar", cargarUsuarios);
        cargarUsuarios();
    }

    function iniciarCrearUsuario() {
        const form = document.getElementById("ventana-crear");
        if (!form) return;

        const boton = form.querySelector('button[type="submit"]');
        let enviando = false;

        form.addEventListener("submit", async (evento) => {
            evento.preventDefault();
            if (enviando) return;
            if (!form.reportValidity()) return;

            const nombre = (form.querySelector("#nombre")?.value || "").trim();
            const identificacion = (form.querySelector("#identificacion")?.value || "").trim();
            const correo = (form.querySelector("#correo")?.value || "").trim().toLowerCase();
            const contrasena = form.querySelector("#contrasena")?.value || "";
            const rol = (form.querySelector("#cargo")?.value || "").trim().toUpperCase();

            enviando = true;
            if (boton) boton.disabled = true;

            try {
                const { respuesta, datos } = await postJson("php/crear_usuario.php", {
                    nombre,
                    identificacion,
                    correo_electronico: correo,
                    contrasena,
                    rol
                });

                if (datos && datos.token) {
                    sessionStorage.setItem("token", datos.token);
                    sessionStorage.setItem("token_agw", datos.token);
                }

                if (!respuesta.ok || !datos.ok) {
                    await alertaError(respuesta, datos, "No fue posible crear el usuario.");
                    return;
                }

                form.reset();
                if (typeof form.hidePopover === "function" && form.matches(":popover-open")) {
                    form.hidePopover();
                }
                await mostrarAlertaAGW({
                    tipo: "exito",
                    titulo: "Usuario creado",
                    mensaje: datos.mensaje || "El usuario se creó correctamente."
                });
                document.dispatchEvent(new CustomEvent("usuarios:recargar"));
            } catch {
                await alertaConexion();
            } finally {
                enviando = false;
                if (boton) boton.disabled = false;
            }
        });
    }

    function iniciarSelectorEmpresas() {
        const selectEmpresa = document.getElementById("selectEmpresa");
        if (!selectEmpresa) return;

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

        const formatearNit = (nit) => String(nit).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
        const normalizar = (texto) =>
            String(texto ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

        const abrirSelect = () => {
            menuEmpresas.hidden = false;
            btnSelect.classList.add("activo");
            btnSelect.setAttribute("aria-expanded", "true");
            buscarEmpresa.value = "";
            renderizarEmpresas(empresas);
            buscarEmpresa.focus();
        };

        const cerrarSelect = () => {
            menuEmpresas.hidden = true;
            btnSelect.classList.remove("activo");
            btnSelect.setAttribute("aria-expanded", "false");
        };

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

        function renderizarEmpresas(lista) {
            listaEmpresas.replaceChildren();
            if (lista.length === 0) {
                listaEmpresas.appendChild(crearElemento("div", "sin-resultados", "No se encontraron empresas"));
                return;
            }
            for (const empresa of lista) {
                const opcion = crearElemento("button", "opcion-empresa");
                opcion.type = "button";
                if (empresaSeleccionada?.nit === empresa.nit) opcion.classList.add("seleccionada");
                const detalle = `NIT ${formatearNit(empresa.nit)}`
                    + (empresa.digito_verificacion ? `-${empresa.digito_verificacion}` : "");
                opcion.append(
                    crearElemento("strong", "", empresa.nombre_comercial),
                    crearElemento("small", "", detalle)
                );
                opcion.addEventListener("click", () => seleccionarEmpresa(empresa));
                listaEmpresas.appendChild(opcion);
            }
        }

        async function cargarEmpresas() {
            btnSelect.disabled = true;
            textoSeleccionado.textContent = "Cargando empresas...";
            try {
                const respuesta = await fetch("php/obtener_empresas.php", {
                    cache: "no-store",
                    headers: cabecerasAuth()
                });
                if (!respuesta.ok) throw new Error("Error en la solicitud");
                const datos = await respuesta.json();
                if (!datos.success) throw new Error(datos.mensaje);

                empresas = datos.empresas;
                renderizarEmpresas(empresas);
                textoSeleccionado.textContent = empresas.length
                    ? "Seleccionar empresa"
                    : "No hay empresas registradas";
            } catch {
                textoSeleccionado.textContent = "Error al cargar empresas";
            } finally {
                btnSelect.disabled = false;
            }
        }

        buscarEmpresa.addEventListener("input", () => {
            const busqueda = normalizar(buscarEmpresa.value);
            const busquedaNit = busqueda.replace(/\./g, "");
            renderizarEmpresas(empresas.filter((e) => {
                const nit = `${e.nit}`;
                const nitCompleto = `${nit}-${e.digito_verificacion}`;
                return normalizar(e.nombre_comercial).includes(busqueda)
                    || normalizar(e.razon_social).includes(busqueda)
                    || nit.includes(busquedaNit)
                    || nitCompleto.includes(busquedaNit);
            }));
        });

        btnSelect.addEventListener("click", () => (menuEmpresas.hidden ? abrirSelect() : cerrarSelect()));
        document.addEventListener("click", (e) => { if (!selectEmpresa.contains(e.target)) cerrarSelect(); });
        selectEmpresa.addEventListener("keydown", (e) => {
            if (e.key === "Escape") {
                cerrarSelect();
                btnSelect.focus();
            }
        });

        iniciarEquipoEmpresa({
            nitEmpresa,
            btnSelect,
            cerrarSelect,
            normalizar,
            hayEmpresas: () => empresas.length > 0
        });
        cargarEmpresas();
    }

    function iniciarEquipoEmpresa({ nitEmpresa, btnSelect, cerrarSelect, normalizar, hayEmpresas }) {
        if (!document.getElementById("equipo_empresa")) return;

        const btnVincular = document.getElementById("btn_vincular");
        const textoVincular = document.getElementById("texto_vincular");
        const formVincular = document.getElementById("form_vincular");
        const usuarioVincular = document.getElementById("usuario_vincular");
        const btnConfirmar = document.getElementById("btn_confirmar");
        const buscarUsuario = document.getElementById("buscar_usuario");
        const listaEquipo = document.getElementById("lista_equipo");

        let usuariosEquipo = [];
        let usuariosDisponibles = [];
        let csrfToken = "";
        let procesando = false;
        let cargando = false;
        let solicitudActual = 0;

        async function consultarPHP(url, opciones = {}) {
            const respuesta = await fetch(url, {
                cache: "no-store",
                credentials: "same-origin",
                ...opciones,
                headers: { ...opciones.headers, ...cabecerasAuth() }
            });
            let datos;
            try {
                datos = await respuesta.json();
            } catch {
                throw new Error("El servidor devolvió una respuesta no válida.");
            }
            if (!respuesta.ok || !datos.success) {
                throw new Error(datos.mensaje || datos.error || "No fue posible completar la solicitud.");
            }
            return datos;
        }

        const mostrarMensaje = (texto) => {
            listaEquipo.replaceChildren(crearElemento("p", "mensaje_equipo", texto));
        };

        const actualizarControles = () => {
            const bloqueado = procesando || cargando || !csrfToken;
            btnVincular.disabled = bloqueado;
            buscarUsuario.disabled = bloqueado;
            usuarioVincular.disabled = bloqueado || usuariosDisponibles.length === 0;
            btnConfirmar.disabled = bloqueado || !usuarioVincular.value;
            listaEquipo.querySelectorAll("button").forEach((boton) => {
                boton.disabled = bloqueado || boton.dataset.noPermitido === "true";
            });
        };

        const mostrarDisponibles = (usuarios) => {
            usuarioVincular.replaceChildren(
                new Option(usuarios.length ? "Seleccione un usuario" : "No hay usuarios disponibles", "")
            );
            usuarios.forEach((u) => usuarioVincular.add(new Option(`${u.nombre} - ${u.rol}`, u.id_usuario)));
            actualizarControles();
        };

        const cerrarFormulario = () => {
            formVincular.hidden = true;
            textoVincular.textContent = "Vincular usuario";
            btnVincular.setAttribute("aria-expanded", "false");
            formVincular.reset();
            actualizarControles();
        };

        function mostrarEquipo(usuarios) {
            listaEquipo.replaceChildren();
            if (!usuarios.length) {
                mostrarMensaje(
                    buscarUsuario.value.trim()
                        ? "No se encontraron usuarios."
                        : "Esta empresa no tiene usuarios vinculados."
                );
                return;
            }

            for (const usuario of usuarios) {
                const activo = usuario.estado === "ACTIVO";
                const cuentaActiva = usuario.estado_usuario === "ACTIVO";
                const iniciales = String(usuario.nombre ?? "")
                    .trim()
                    .split(/\s+/)
                    .slice(0, 2)
                    .map((p) => p.charAt(0))
                    .join("")
                    .toUpperCase();

                const tarjeta = crearElemento("article", "tarjeta_usuario");
                const cabecera = crearElemento("div", "usuario_cabecera");
                const detalles = crearElemento("div", "usuario_detalles");
                const etiquetas = crearElemento("div", "usuario_etiquetas");

                etiquetas.append(
                    crearElemento("span", "usuario_rol", usuario.rol),
                    crearElemento(
                        "span",
                        `usuario_estado ${activo && cuentaActiva ? "acceso_habilitado" : "acceso_pausado"}`,
                        !cuentaActiva ? "Usuario inactivo" : activo ? "Acceso habilitado" : "Acceso pausado"
                    )
                );

                detalles.append(
                    crearElemento("strong", "usuario_nombre", usuario.nombre),
                    crearElemento("span", "usuario_correo", usuario.correo_electronico),
                    etiquetas
                );
                cabecera.append(crearElemento("div", "usuario_avatar", iniciales), detalles);

                const btnAcceso = crearElemento("button", "btn_acceso", activo ? "Pausar acceso" : "Habilitar acceso");
                btnAcceso.type = "button";
                btnAcceso.dataset.noPermitido = String(!activo && !cuentaActiva);
                btnAcceso.addEventListener("click", () => {
                    gestionarEquipo("cambiar_acceso", {
                        id_usuario: usuario.id_usuario,
                        estado: activo ? "SUSPENDIDO" : "ACTIVO"
                    });
                });

                const btnDesvincular = crearElemento("button", "btn_desvincular", "Desvincular");
                btnDesvincular.type = "button";
                btnDesvincular.addEventListener("click", async () => {
                    if (procesando || cargando || !csrfToken) return;
                    const confirmado = await mostrarAlertaAGW({
                        tipo: "info",
                        titulo: "Desvincular usuario",
                        mensaje: `¿Deseas desvincular a ${usuario.nombre} de esta empresa?`,
                        textoAceptar: "Desvincular",
                        textoCancelar: "Cancelar"
                    });
                    if (!confirmado) return;
                    gestionarEquipo("desvincular", { id_usuario: usuario.id_usuario });
                });

                const acciones = crearElemento("div", "usuario_acciones");
                acciones.append(btnAcceso, btnDesvincular);

                tarjeta.append(
                    cabecera,
                    crearElemento("p", "usuario_fecha", `Vinculado el ${usuario.fecha_de_asignacion ?? ""}`),
                    acciones
                );
                listaEquipo.append(tarjeta);
            }
            actualizarControles();
        }

        const filtrarEquipo = () => {
            const busqueda = normalizar(buscarUsuario.value);
            mostrarEquipo(
                usuariosEquipo.filter((u) =>
                    [u.nombre, u.correo_electronico, u.rol, u.id_usuario].some((v) =>
                        normalizar(v).includes(busqueda)
                    )
                )
            );
        };

        async function cargarEquipo() {
            const nit = nitEmpresa.value;
            if (!nit) return false;

            const solicitud = ++solicitudActual;
            cargando = true;
            csrfToken = "";
            usuariosEquipo = [];
            usuariosDisponibles = [];
            mostrarDisponibles([]);
            mostrarMensaje("Cargando usuarios...");

            try {
                const parametros = new URLSearchParams({ accion: "listar", nit });
                const datos = await consultarPHP(`php/gestionar_equipo.php?${parametros}`);
                if (solicitud !== solicitudActual || nit !== nitEmpresa.value) return false;
                if (!Array.isArray(datos.equipo) || !Array.isArray(datos.disponibles) || !datos.csrf_token) {
                    throw new Error("La respuesta de gestionar_equipo.php está incompleta.");
                }
                usuariosEquipo = datos.equipo;
                usuariosDisponibles = datos.disponibles;
                csrfToken = datos.csrf_token;
                mostrarDisponibles(usuariosDisponibles);
                filtrarEquipo();
                return true;
            } catch (error) {
                if (solicitud === solicitudActual) {
                    mostrarMensaje(error.message || "No se pudo cargar el equipo de la empresa.");
                }
                return false;
            } finally {
                if (solicitud === solicitudActual) {
                    cargando = false;
                    actualizarControles();
                }
            }
        }

        async function gestionarEquipo(accion, datos) {
            if (procesando || cargando || !nitEmpresa.value || !csrfToken) return false;

            const nit = nitEmpresa.value;
            procesando = true;
            cerrarSelect();
            btnSelect.disabled = true;
            actualizarControles();

            try {
                await consultarPHP("php/gestionar_equipo.php", {
                    method: "POST",
                    headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
                    body: JSON.stringify({ accion, nit, ...datos })
                });
                await cargarEquipo();
                return true;
            } catch (error) {
                await mostrarAlertaAGW({
                    tipo: "error",
                    titulo: "No se pudo completar",
                    mensaje: error.message || "No fue posible gestionar el equipo de la empresa."
                });
                await cargarEquipo();
                return false;
            } finally {
                procesando = false;
                btnSelect.disabled = !hayEmpresas();
                actualizarControles();
            }
        }

        nitEmpresa.addEventListener("change", () => {
            cerrarFormulario();
            buscarUsuario.value = "";
            cargarEquipo();
        });

        btnVincular.addEventListener("click", () => {
            if (procesando || cargando || !csrfToken) return;
            if (formVincular.hidden) {
                formVincular.hidden = false;
                textoVincular.textContent = "Cerrar formulario";
                btnVincular.setAttribute("aria-expanded", "true");
                if (!usuarioVincular.disabled) usuarioVincular.focus();
            } else {
                cerrarFormulario();
            }
        });

        usuarioVincular.addEventListener("change", actualizarControles);
        buscarUsuario.addEventListener("input", filtrarEquipo);

        formVincular.addEventListener("submit", async (evento) => {
            evento.preventDefault();
            const id_usuario = usuarioVincular.value;
            if (!id_usuario || procesando || cargando) return;
            if (await gestionarEquipo("vincular", { id_usuario })) cerrarFormulario();
        });

        cerrarFormulario();
        mostrarDisponibles([]);
        mostrarMensaje("Seleccione una empresa para visualizar su equipo.");
        if (nitEmpresa.value) cargarEquipo();
    }
})();
