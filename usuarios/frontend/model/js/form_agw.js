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

    const postJson = async (ruta, cuerpo) => {
        const respuesta = await fetch(`${API}${ruta}`, {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/json", ...cabecerasAuth() },
            body: JSON.stringify(cuerpo)
        });
        const datos = await respuesta.json();
        return { respuesta, datos };
    };

    document.addEventListener("DOMContentLoaded", () => {
        iniciarToggleContrasena();
        iniciarLogin();
        iniciarRecuperar();
        iniciarCodigo();
        iniciarNuevaClave();
        iniciarListaUsuarios();
        iniciarSelectorEmpresas();
    });

    function iniciarToggleContrasena() {
        document.querySelectorAll(".toggle-contrasena").forEach((boton) => {
            const contenedor = boton.closest(".input-icono");
            const campo = contenedor?.querySelector('input[type="password"], input[type="text"]');
            const svgs = boton.querySelectorAll("svg");
            const ojoAbierto = svgs[0];
            const ojoCerrado = svgs[1];
            if (!campo || !ojoAbierto || !ojoCerrado) return;

            ojoAbierto.style.display = "block";
            ojoCerrado.style.display = "none";
            ojoCerrado.hidden = false;

            boton.addEventListener("click", () => {
                const visible = campo.type === "password";
                campo.type = visible ? "text" : "password";
                ojoAbierto.style.display = visible ? "none" : "block";
                ojoCerrado.style.display = visible ? "block" : "none";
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

            const identificacion = (form.querySelector("#identificacion")?.value || "").trim();
            const contrasena = (form.querySelector("#contrasena") || form.querySelector("#contraseña"))?.value || "";
            if (!identificacion || !contrasena) return;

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
                    alert(datos.error || "Documento o contraseña incorrectos.");
                    return;
                }

                sessionStorage.setItem("token", datos.token);
                sessionStorage.setItem("token_agw", datos.token);
                sessionStorage.setItem("usuario", JSON.stringify(datos.usuario));
                sessionStorage.setItem("usuario_agw", JSON.stringify(datos.usuario));
                sessionStorage.setItem("empresas_agw", JSON.stringify(datos.empresas || []));
                notificarSesion("NUEVA_SESION");
                window.location.href = datos.redirigir_a || "empresas.html";
            } catch (error) {
                console.error("Error de conexión:", error);
                alert("Error de conexión con el servidor.");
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
                    alert(datos.error || "No fue posible enviar el código.");
                    return;
                }

                sessionStorage.setItem("correo_recuperacion", correo);
                window.location.href = "codigo.html";
            } catch (error) {
                console.error("Error al solicitar recuperación:", error);
                alert("Error de conexión con el servidor.");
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
        const boton = form.querySelector('button[type="submit"]');
        let enviando = false;

        inputs.forEach((input, idx) => {
            input.addEventListener("input", () => {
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
            if (enviando) return;

            const codigo = inputs.map((i) => i.value.trim()).join("");
            if (codigo.length !== 4) {
                if (mensaje) mensaje.textContent = "Ingresa los 4 dígitos del código.";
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
                    if (mensaje) mensaje.textContent = datos.error || "Código incorrecto o expirado.";
                    if (respuesta.status === 429) inputs.forEach((i) => { i.disabled = true; });
                    return;
                }

                sessionStorage.removeItem("correo_recuperacion");
                sessionStorage.setItem("token_recuperacion", datos.token_recuperacion);
                window.location.href = "nuevacontra.html";
            } catch (error) {
                console.error("Error al verificar código:", error);
                if (mensaje) mensaje.textContent = "Error de conexión con el servidor.";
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

            if (nuevaContrasena.length < 8) {
                alert("La contraseña debe tener al menos 8 caracteres.");
                return;
            }
            if (nuevaContrasena !== confirmarContrasena) {
                alert("Las contraseñas no coinciden.");
                return;
            }
            if (!token) {
                alert("El código de recuperación es inválido o expiró. Solicítalo nuevamente.");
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
                    alert(datos.error || "No fue posible cambiar la contraseña.");
                    if (datos.redirigir_a) window.location.href = datos.redirigir_a;
                    return;
                }

                sessionStorage.removeItem("token_recuperacion");
                sessionStorage.removeItem("token_recuperacion_agw");
                notificarSesion("CERRAR_TODAS");
                alert(datos.mensaje || "Contraseña actualizada exitosamente.");
                window.location.href = "index.html";
            } catch (error) {
                console.error("Error al cambiar la contraseña:", error);
                alert("Error de conexión con el servidor.");
            } finally {
                enviando = false;
                if (boton) boton.disabled = false;
            }
        });
    }

    function iniciarListaUsuarios() {
        const listaUsuarios = document.getElementById("lista-usuarios");
        if (!listaUsuarios) return;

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

                for (const usuario of datos) {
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
                    listaUsuarios.append(tarjeta);
                }
            } catch (error) {
                console.error("Error al cargar usuarios:", error);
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
                    throw new Error(resultado.error || `Error HTTP ${respuesta.status}`);
                }
                await cargarUsuarios();
            } catch (error) {
                console.error("Error al cambiar estado:", error);
                alert(error.message || "No fue posible cambiar el estado del usuario.");
                interruptor.disabled = false;
            }
        }

        cargarUsuarios();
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
            } catch (error) {
                console.error(error);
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
                throw new Error(`PHP no devolvió JSON válido (HTTP ${respuesta.status}).`);
            }
            if (!respuesta.ok || !datos.success) {
                throw new Error(datos.mensaje || datos.error || `Error HTTP ${respuesta.status}`);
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
                new Option(usuarios.length ? "Selecciona un usuario" : "No hay usuarios disponibles", "")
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
                btnDesvincular.addEventListener("click", () => {
                    if (procesando || cargando || !csrfToken) return;
                    if (!confirm(`¿Deseas desvincular a ${usuario.nombre} de esta empresa?`)) return;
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
                console.error("Error al gestionar equipo:", error);
                alert(error.message);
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
        mostrarMensaje("Selecciona una empresa para visualizar su equipo.");
        if (nitEmpresa.value) cargarEquipo();
    }
})();