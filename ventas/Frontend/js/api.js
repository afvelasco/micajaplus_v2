(function () {
    "use strict";

    const EXTERNAL_BASES = window.MI_CAJA_API_BASES || {
        agw: "/agw",
        clientes: "/api/v1/clientes",
        catalogo: "/api/v1/catalogo",
        ventas: "/api/v1/ventas",
        reportes: "/api/v1/reportes"
    };
    const PREVIEW_MODE = window.MI_CAJA_API_PREVIEW === true;

    const HOSTS = {
        agw: EXTERNAL_BASES.agw || "/agw",
        clientes: EXTERNAL_BASES.clientes || "/api/v1/clientes",
        catalogo: EXTERNAL_BASES.catalogo || "/api/v1/catalogo",
        ventas: EXTERNAL_BASES.ventas || "/api/v1/ventas",
        reportes: EXTERNAL_BASES.reportes || "/api/v1/reportes"
    };

    document.documentElement.style.visibility = "hidden";

    function revealDocument() {
        document.documentElement.style.visibility = "visible";
    }

    const ROUTES = {
        loginUrl: "/x/l",
        selectorEmpresaUrl: "/dashboard_principal.html",
        dashboardEmpresaUrl: "/dashboard_empresa.html",
        comprasUrl: "../../../compras/comprasFrontend/compras.html"
    };

    const STORAGE_KEYS = {
        token: ["token", "token_agw", "micajaplus.token", "micajaplus_token"],
        usuario: ["usuario", "usuario_agw", "micajaplus.usuario", "micajaplus_usuario"],
        nit: ["id_empresa_activa", "empresa_activa_agw", "micajaplus.nit", "micajaplus_nit_empresa"],
        empresa: ["micajaplus_empresa", "micajaplus.empresa"],
        empresasLista: ["empresas_agw"],
        rol: ["rol_agw", "micajaplus.rol", "micajaplus_rol"]
    };

    const WRITE_ROLES = ["FACTURADOR", "VENDEDORES", "CONTADOR", "AUXILIAR", "ADMINISTRADOR", "ADMIN"];
    const ACCESS_VERIFICATION_TTL_MS = 60 * 1000;
    let accessVerification = null;
    let accessVerificationAt = 0;
    let accessVerificationToken = "";
    let accessVerificationNit = "";

    function readFirstStorage(keys) {
        for (let i = 0; i < keys.length; i += 1) {
            const val = sessionStorage.getItem(keys[i]) || localStorage.getItem(keys[i]);
            if (val != null && String(val).trim() !== "") {
                return String(val).trim();
            }
        }
        return "";
    }

    function syncUrlParams() {
        try {
            const params = new URLSearchParams(window.location.search);
            const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ""));
            const tokenParam = params.get("token") || hashParams.get("token");
            const nitParam = params.get("nit") || params.get("id");
            const usuarioParam = params.get("usuario");

            if (tokenParam) {
                setSession({ token: tokenParam });
            }
            if (nitParam && /^\d{1,11}$/.test(nitParam.trim())) {
                setSession({ nit: nitParam.trim() });
            }
            if (usuarioParam) {
                const currentUser = getUsuario();
                if (!currentUser) {
                    setSession({ usuario: { nombre: usuarioParam.trim(), correo: usuarioParam.trim() } });
                }
            }
        } catch (e) {
            console.warn("No se pudieron leer parámetros de contexto en URL:", e);
        }
    }

    function getToken() {
        return readFirstStorage(STORAGE_KEYS.token);
    }

    function getUsuario() {
        const raw = readFirstStorage(STORAGE_KEYS.usuario);
        if (!raw) return null;
        try {
            return JSON.parse(raw);
        } catch (e) {
            return { nombre: raw };
        }
    }

    function getRol() {
        const directRol = readFirstStorage(STORAGE_KEYS.rol);
        if (directRol) return directRol.toUpperCase();
        const usuario = getUsuario();
        if (usuario && usuario.rol) return String(usuario.rol).trim().toUpperCase();
        const emp = getEmpresa();
        if (emp && emp.rol) return String(emp.rol).trim().toUpperCase();
        return "";
    }

    function canWrite() {
        if (PREVIEW_MODE) return true;
        const rol = getRol();
        if (!rol) return true;
        return WRITE_ROLES.includes(rol);
    }

    function getEmpresa() {
        const raw = readFirstStorage(STORAGE_KEYS.empresa);
        if (raw) {
            try {
                return JSON.parse(raw);
            } catch (e) {
                // Continuar buscando en empresas_agw
            }
        }
        const nitActivo = readFirstStorage(STORAGE_KEYS.nit);
        const listaRaw = readFirstStorage(STORAGE_KEYS.empresasLista);
        if (nitActivo && listaRaw) {
            try {
                const lista = JSON.parse(listaRaw);
                if (Array.isArray(lista)) {
                    const encontrada = lista.find(function (item) {
                        return String(item.nit || item.nit_empresa || "").trim() === nitActivo;
                    });
                    if (encontrada) return encontrada;
                }
            } catch (e) {
                // Ignorar error de parseo
            }
        }
        return nitActivo ? { nit: nitActivo } : null;
    }

    function getNit() {
        const directNit = readFirstStorage(STORAGE_KEYS.nit);
        if (directNit) return directNit;
        const emp = getEmpresa();
        if (emp && (emp.nit || emp.nit_empresa)) {
            return String(emp.nit || emp.nit_empresa).trim();
        }
        return "";
    }

    function tieneEmpresaSeleccionada() {
        return Boolean(getNit());
    }

    function exigirEmpresaSeleccionada() {
        syncUrlParams();
        if (PREVIEW_MODE) {
            revealDocument();
            return true;
        }
        if (!getToken()) {
            const retorno = encodeURIComponent(window.location.href);
            location.href = `${ROUTES.loginUrl}?return_to=${retorno}`;
            return false;
        }
        if (!tieneEmpresaSeleccionada()) {
            location.href = ROUTES.selectorEmpresaUrl;
            return false;
        }
        revealDocument();
        return true;
    }

    function setSession(data) {
        if (!data) return;
        if (data.token) {
            const tok = String(data.token).trim();
            STORAGE_KEYS.token.forEach(function (k) {
                sessionStorage.setItem(k, tok);
                localStorage.setItem(k, tok);
            });
        }
        if (data.usuario) {
            const uJson = typeof data.usuario === "string" ? data.usuario : JSON.stringify(data.usuario);
            STORAGE_KEYS.usuario.forEach(function (k) {
                sessionStorage.setItem(k, uJson);
                localStorage.setItem(k, uJson);
            });
        }
        if (data.rol) {
            const rolStr = String(data.rol).trim().toUpperCase();
            STORAGE_KEYS.rol.forEach(function (k) {
                sessionStorage.setItem(k, rolStr);
                localStorage.setItem(k, rolStr);
            });
        }
        if (data.empresa) {
            const eJson = typeof data.empresa === "string" ? data.empresa : JSON.stringify(data.empresa);
            STORAGE_KEYS.empresa.forEach(function (k) {
                sessionStorage.setItem(k, eJson);
                localStorage.setItem(k, eJson);
            });
            const empNit = String(data.empresa.nit || data.empresa.nit_empresa || "").trim();
            if (empNit) {
                setSession({ nit: empNit });
            }
        }
        if (data.nit) {
            const nitStr = String(data.nit).trim();
            STORAGE_KEYS.nit.forEach(function (k) {
                sessionStorage.setItem(k, nitStr);
                localStorage.setItem(k, nitStr);
            });
        }
    }

    function clearSession() {
        Object.values(STORAGE_KEYS).forEach(function (group) {
            group.forEach(function (k) {
                localStorage.removeItem(k);
                sessionStorage.removeItem(k);
            });
        });
        accessVerification = null;
        accessVerificationAt = 0;
        accessVerificationToken = "";
        accessVerificationNit = "";
    }

    let dialogoLogoutAbierto = false;

    function confirmarCerrarSesion() {
        if (dialogoLogoutAbierto) return Promise.resolve(false);
        dialogoLogoutAbierto = true;
        return new Promise(resolve => {
            const dialog = document.createElement("dialog");
            dialog.className = "alerta-empresa";
            const content = document.createElement("div");
            content.className = "alerta-empresa__contenido";
            const title = document.createElement("h2");
            title.textContent = "¿Deseas cerrar sesión?";
            const message = document.createElement("p");
            message.id = "alerta-empresa-mensaje";
            message.textContent = "Se cerrará la sesión en este dispositivo.";
            const actions = document.createElement("div");
            actions.className = "alerta-empresa__acciones";

            const cancel = document.createElement("button");
            cancel.type = "button";
            cancel.className = "alerta-empresa__boton alerta-empresa__boton--secundario";
            cancel.textContent = "Cancelar";
            const confirm = document.createElement("button");
            confirm.type = "button";
            confirm.className = "alerta-empresa__boton alerta-empresa__boton--peligro";
            confirm.textContent = "Cerrar sesión";

            const close = value => {
                dialogoLogoutAbierto = false;
                if (dialog.open) dialog.close();
                dialog.remove();
                resolve(value);
            };
            cancel.addEventListener("click", () => close(false));
            confirm.addEventListener("click", () => close(true));
            dialog.addEventListener("cancel", event => {
                event.preventDefault();
                close(false);
            });
            actions.append(cancel, confirm);
            content.append(title, message, actions);
            dialog.append(content);
            document.body.append(dialog);
            dialog.showModal();
            confirm.focus();
        });
    }

    function notificarCierreEnOtrasPestanas() {
        const evento = { tipo: "CERRAR_TODAS", id: `ventas-${Date.now()}`, ts: Date.now() };
        try {
            localStorage.setItem("agw_sesion_unica_evento", JSON.stringify(evento));
        } catch (error) {
            console.warn("No se pudo notificar el cierre en otras pestañas:", error);
        }
    }

    async function logout() {
        if (!await confirmarCerrarSesion()) return;
        const token = getToken();
        const agwBase = HOSTS.agw.replace(/\/+$/, "");
        const logoutUrl = agwBase.endsWith("/agw/verificar-acceso")
            ? agwBase.replace(/\/verificar-acceso$/, "/logout")
            : agwBase.endsWith("/agw")
                ? `${agwBase}/logout`
                : `${agwBase}/agw/logout`;

        try {
            await fetch(logoutUrl, {
                method: "POST",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json",
                    ...(token ? { "Authorization": `Bearer ${encodeURIComponent(token)}` } : {})
                },
                body: JSON.stringify(token ? { token } : {})
            });
        } catch (error) {
            console.warn("No se pudo notificar el cierre de sesión al servidor:", error);
        } finally {
            notificarCierreEnOtrasPestanas();
            clearSession();
            location.href = ROUTES.loginUrl;
        }
    }

    async function verificarAccesoAGW() {
        if (PREVIEW_MODE) {
            revealDocument();
            return true;
        }

        const token = getToken();
        const nit = getNit();
        if (!token) {
            const retorno = encodeURIComponent(window.location.href);
            location.href = `${ROUTES.loginUrl}?return_to=${retorno}`;
            return false;
        }
        if (!nit) {
            location.href = ROUTES.selectorEmpresaUrl;
            return false;
        }

        try {
            const agwBase = HOSTS.agw.replace(/\/+$/, "");
            const verificarUrl = agwBase.endsWith("/agw")
                ? `${agwBase}/verificar-acceso`
                : `${agwBase}/agw/verificar-acceso`;
            const resp = await fetch(verificarUrl, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${encodeURIComponent(token)}`
                },
                body: JSON.stringify({ token: token, modulo: "ventas", nit: nit, nit_empresa: nit })
            });

            if (resp.status === 401) {
                clearSession();
                location.href = ROUTES.loginUrl;
                return false;
            }

            const data = await resp.json();
            const status = resp.status || Number(data.codigo);
            if (!resp.ok || data.ok !== true) {
                if (status === 401 || Number(data.codigo) === 401) {
                    clearSession();
                    location.href = ROUTES.loginUrl;
                    return false;
                }
                if (status === 403 || Number(data.codigo) === 403) {
                    window.alert(data.error || "No tienes permisos para operar en el módulo de Ventas de esta empresa.");
                    location.href = ROUTES.selectorEmpresaUrl;
                    return false;
                }
                throw new Error(data.error || "No se pudo validar el acceso a Ventas.");
            }

            if (data.token) {
                setSession({ token: data.token });
            }
            if (data.rol) {
                setSession({ rol: data.rol });
            }
            if (data.nombre) {
                const u = getUsuario() || {};
                u.nombre = data.nombre;
                if (data.rol) u.rol = data.rol;
                setSession({ usuario: u });
            }
            revealDocument();
            return true;
        } catch (err) {
            console.warn("No se pudo contactar /agw/verificar-acceso:", err.message);
            window.alert("No se pudo validar tu sesión. Inicia sesión nuevamente.");
            location.href = ROUTES.loginUrl;
            return false;
        }
    }

    function protegerAccesoVentas() {
        if (PREVIEW_MODE) {
            revealDocument();
            return Promise.resolve(true);
        }
        if (!exigirEmpresaSeleccionada()) return Promise.resolve(false);
        const token = getToken();
        const nit = getNit();
        const verificationExpired = Date.now() - accessVerificationAt >= ACCESS_VERIFICATION_TTL_MS;
        if (!accessVerification || verificationExpired
            || token !== accessVerificationToken || nit !== accessVerificationNit) {
            accessVerificationToken = token;
            accessVerificationNit = nit;
            accessVerification = verificarAccesoAGW().then(function (authorized) {
                if (!authorized) {
                    accessVerification = null;
                    accessVerificationAt = 0;
                    accessVerificationToken = "";
                    accessVerificationNit = "";
                    return false;
                }
                accessVerificationAt = Date.now();
                accessVerificationToken = getToken();
                accessVerificationNit = getNit();
                return true;
            }, function (error) {
                accessVerification = null;
                accessVerificationAt = 0;
                accessVerificationToken = "";
                accessVerificationNit = "";
                throw error;
            });
        }
        return accessVerification;
    }

    async function requestJson(url, options) {
        const opts = options || {};
        const requireCompany = opts.requireCompany !== false;

        if (requireCompany && !(await protegerAccesoVentas())) {
            throw new Error("Debe iniciar sesión y seleccionar una empresa activa para continuar.");
        }

        const headers = Object.assign(
            { "Content-Type": "application/json; charset=utf-8" },
            opts.headers || {}
        );

        const token = getToken();
        if (token && !headers.Authorization) {
            headers.Authorization = "Bearer " + encodeURIComponent(token);
        }

        const nit = getNit();
        if (nit) {
            if (!headers["X-Nit-Empresa"]) headers["X-Nit-Empresa"] = nit;
            if (!headers["X-Empresa-Nit"]) headers["X-Empresa-Nit"] = nit;
            if (!headers["X-Company-NIT"]) headers["X-Company-NIT"] = nit;
        }

        const rol = getRol();
        if (rol && !headers["X-Usuario-Rol"]) {
            headers["X-Usuario-Rol"] = rol;
        }

        const response = await fetch(url, {
            method: opts.method || "GET",
            headers: headers,
            body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined
        });

        let payload = {};
        try {
            payload = await response.json();
        } catch (e) {
            payload = {};
        }

        if (response.status === 401) {
            if (!PREVIEW_MODE) {
                clearSession();
                location.href = ROUTES.loginUrl;
            }
            throw new Error(payload.error || "Sesión no autorizada o expirada.");
        }

        if (response.status === 403 && !nit && !PREVIEW_MODE) {
            location.href = ROUTES.selectorEmpresaUrl;
            throw new Error(payload.error || "Debe seleccionar una empresa activa.");
        }

        if (!response.ok || payload.ok === false) {
            const msg = payload.error || payload.mensaje || ("Error HTTP " + response.status);
            const err = new Error(msg);
            err.status = response.status;
            err.payload = payload;
            throw err;
        }

        return payload;
    }

    function mapEstadoToBackend(status) {
        const s = String(status || "").trim().toUpperCase();
        if (s === "TODOS" || s === "ALL") return "";
        return s === "INACTIVO" || s === "INACTIVOS" ? "INACTIVO" : "ACTIVO";
    }

    function mapEstadoToFront(estado) {
        return String(estado || "").toUpperCase() === "INACTIVO" ? "Inactivo" : "Activo";
    }

    function normalizeClient(raw) {
        if (!raw) return null;
        const doc = String(raw.numero_identificacion || raw.identification || raw.id || "").trim();
        return {
            id: doc,
            identification: doc,
            type: String(raw.tipo_identificacion || raw.type || "CC").toUpperCase(),
            name: raw.nombre_cliente || raw.name || "",
            legalName: raw.razon_social_sociedades || raw.legalName || "",
            taxRegime: raw.regimen_fiscal_tributario || raw.taxRegime || "",
            country: raw.pais || raw.country || "Colombia",
            department: raw.departamento || raw.department || "",
            city: raw.ciudad || raw.city || "",
            address: raw.direccion || raw.address || "",
            phone: raw.telefono_cliente || raw.phone || "",
            email: raw.email || "",
            legalRepresentative: raw.representante_legal || raw.legalRepresentative || "",
            representativePhone: raw.telefono_representante_legal || raw.representativePhone || "",
            status: mapEstadoToFront(raw.estado || raw.status)
        };
    }

    function serializeClient(client) {
        const doc = String(client.identification || client.id || "").trim();
        return {
            tipo_identificacion: String(client.type || "CC").toUpperCase(),
            numero_identificacion: doc,
            nombre_cliente: client.name,
            razon_social_sociedades: client.legalName || client.name,
            regimen_fiscal_tributario: client.taxRegime,
            pais: client.country || "Colombia",
            departamento: client.department,
            ciudad: client.city,
            direccion: client.address,
            telefono_cliente: client.phone,
            email: client.email,
            representante_legal: client.legalRepresentative || client.name,
            telefono_representante_legal: client.representativePhone || client.phone
        };
    }

    function normalizeItem(raw) {
        if (!raw) return null;
        const code = String(raw.codigo_item || raw.codigo || raw.code || raw.id || "").trim();
        const cost = Number(
            raw.precio_cuanto_costo != null
                ? raw.precio_cuanto_costo
                : (raw.costo != null ? raw.costo : raw.cost || 0)
        );
        const price = Number(
            raw.precio_venta != null
                ? raw.precio_venta
                : (raw.precio != null ? raw.precio : raw.price || 0)
        );
        const rawDiscount = Number(
            raw.porcentaje_descuento != null
                ? raw.porcentaje_descuento
                : (raw.descuento != null ? raw.descuento : raw.discount || 0)
        );
        const discountPct = rawDiscount > 0 && rawDiscount <= 1 && raw.porcentaje_descuento == null
            ? rawDiscount * 100
            : rawDiscount;
        const appliesDiscount = raw.aplica_descuento != null
            ? Boolean(Number(raw.aplica_descuento) || raw.aplica_descuento === true)
            : discountPct > 0;
        const total = raw.total != null
            ? Number(raw.total)
            : Math.round((price * (1 - (appliesDiscount ? discountPct : 0) / 100) + Number.EPSILON) * 100) / 100;

        return {
            id: code,
            code: code,
            name: raw.nombre_pro_ser || raw.nombre || raw.name || "",
            description: raw.descripcion_pro_ser || raw.descripcion || raw.description || "",
            type: String(raw.tipo || raw.type || "PRODUCTO").toUpperCase(),
            subaccount: String(raw.subcuenta || raw.subcuenta_item || raw.subaccount || "").trim(),
            accountName: String(raw.nombre_subcuenta || raw.descrip_subc || raw.item_nombre_puc || raw.accountName || "").trim(),
            cost: cost,
            price: price,
            appliesDiscount: appliesDiscount,
            discount: appliesDiscount ? discountPct : 0,
            ivaId: String(raw.id_iva || "").trim().toUpperCase(),
            total: total,
            status: mapEstadoToFront(raw.estado || raw.status)
        };
    }

    function normalizeSaleSummary(raw) {
        return {
            id: raw.id_venta || raw.id,
            nitEmpresa: raw.nit_empresa || getNit(),
            customerId: raw.id_cliente || raw.numero_identificacion || raw.customerId || "",
            customerName: raw.nombre_cliente || raw.customerName || "",
            date: raw.fecha || raw.date || "",
            payment: raw.forma_pago || raw.payment || "",
            paymentMethod: raw.medio_pago || raw.paymentMethod || "",
            dueDate: raw.fecha_vencimiento || raw.dueDate || null,
            daysToDue: raw.dias_para_vencer != null ? Number(raw.dias_para_vencer) : null,
            customerPhone: raw.telefono_cliente || "",
            customerEmail: raw.email || "",
            total: Number(raw.total_venta != null ? raw.total_venta : raw.total || 0)
        };
    }

    function normalizeInvoice(rawPayload) {
        const venta = rawPayload.venta || rawPayload;
        const elementos = Array.isArray(rawPayload.elementos_vendidos)
            ? rawPayload.elementos_vendidos
            : (Array.isArray(venta.elementos) ? venta.elementos : (venta.lines || []));

        const roundMoney = function (amount) {
            return Math.round((Number(amount) + Number.EPSILON) * 100) / 100;
        };
        const lines = elementos.map(function (item) {
            const qty = Number(item.cantidad_items != null ? item.cantidad_items : item.quantity || 1);
            const grossUnitPrice = Number(item.precio_unitario != null ? item.precio_unitario : item.unitPrice || 0);
            const discountRate = Number(item.descuento || 0);
            const ivaRate = Number(item.porcentaje_iva_aplicado || 0);
            const grossSubtotal = roundMoney(qty * grossUnitPrice);
            const lineSubtotal = Number(item.monto_subtotal != null ? item.monto_subtotal : grossSubtotal);
            const taxAmount = Number(item.valor_iva != null ? item.valor_iva : lineSubtotal * ivaRate);
            const discountAfterTax = discountRate > 0 &&
                Math.abs(lineSubtotal - grossSubtotal) < 0.01;
            const discountAmount = discountAfterTax
                ? roundMoney((lineSubtotal + taxAmount) * discountRate)
                : 0;

            return {
                code: item.codigo_item || item.code || "",
                name: item.nombre_pro_ser || item.name || "",
                quantity: qty,
                unitPrice: discountAfterTax || discountRate === 0
                    ? grossUnitPrice
                    : grossUnitPrice * (1 - discountRate),
                discountRate: discountRate,
                discountAmount: discountAmount,
                taxOnGross: discountAfterTax || discountRate === 0,
                ivaId: item.id_iva || "",
                ivaName: item.nombre_iva || "",
                ivaRate: ivaRate,
                taxAmount: taxAmount,
                subtotal: lineSubtotal,
                total: roundMoney(lineSubtotal + taxAmount - discountAmount)
            };
        });
        const subtotal = lines.reduce(function (sum, line) { return sum + line.subtotal; }, 0);
        const tax = lines.reduce(function (sum, line) { return sum + line.taxAmount; }, 0);
        const discount = lines.reduce(function (sum, line) { return sum + line.discountAmount; }, 0);
        const total = Number(venta.total_venta != null ? venta.total_venta : venta.total || subtotal + tax - discount);

        return {
            id: venta.id_venta || venta.id,
            nitEmpresa: venta.nit_empresa || getNit(),
            date: venta.fecha || venta.date || "",
            payment: venta.forma_pago || venta.payment || "",
            paymentMethod: venta.medio_pago || venta.paymentMethod || "",
            dueDate: venta.fecha_vencimiento || venta.dueDate || null,
            subtotal: subtotal,
            tax: tax,
            discount: discount,
            total: total,
            client: {
                type: venta.tipo_identificacion || "",
                identification: venta.numero_identificacion || venta.id_cliente || "",
                name: venta.nombre_cliente || "",
                email: venta.email_cliente || venta.email || "",
                address: venta.direccion_cliente || venta.address || ""
            },
            lines: lines
        };
    }

    syncUrlParams();

    window.AppAPI = {
        HOSTS: HOSTS,
        ROUTES: ROUTES,
        setSession: setSession,
        logout: logout,
        session: {
            previewMode: PREVIEW_MODE,
            getToken: getToken,
            getUsuario: getUsuario,
            getRol: getRol,
            canWrite: canWrite,
            getEmpresa: getEmpresa,
            getNit: getNit,
            tieneEmpresaSeleccionada: tieneEmpresaSeleccionada,
            exigirEmpresaSeleccionada: exigirEmpresaSeleccionada,
            verificarAccesoAGW: verificarAccesoAGW,
            protegerAccesoVentas: protegerAccesoVentas
        },
        clients: {
            list: async function (opts) {
                const params = new URLSearchParams();
                const nit = getNit();
                if (nit) params.set("nit_empresa", nit);
                if (opts && opts.status) {
                    const est = mapEstadoToBackend(opts.status);
                    params.set("estado", est || "TODOS");
                }
                if (opts && opts.term) {
                    params.set("termino", opts.term);
                }
                const qs = params.toString();
                const url = `${HOSTS.ventas}/clientes${qs ? "?" + qs : ""}`;
                const data = await requestJson(url);
                const rows = Array.isArray(data.clientes)
                    ? data.clientes
                    : (Array.isArray(data.datos) ? data.datos : (Array.isArray(data) ? data : []));
                return rows.map(normalizeClient);
            },
            get: async function (id) {
                const encodedId = encodeURIComponent(String(id).trim());
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                const data = await requestJson(`${HOSTS.ventas}/clientes/${encodedId}${qs}`);
                return normalizeClient(data.cliente || data);
            },
            create: async function (client) {
                const body = serializeClient(client);
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                return await requestJson(`${HOSTS.clientes}${qs}`, {
                    method: "POST",
                    body: body
                });
            },
            update: async function (client) {
                const doc = encodeURIComponent(String(client.identification || client.id).trim());
                const body = serializeClient(client);
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                return await requestJson(`${HOSTS.clientes}/${doc}${qs}`, {
                    method: "PUT",
                    body: body
                });
            },
            setStatus: async function (id, status) {
                const doc = encodeURIComponent(String(id).trim());
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                return await requestJson(`${HOSTS.clientes}/${doc}/estado${qs}`, {
                    method: "PATCH",
                    body: { estado: mapEstadoToBackend(status) }
                });
            }
        },
        locations: {
            listDepartments: async function () {
                const data = await requestJson(`${HOSTS.ventas}/departamentos-ciudades`, { requireCompany: false });
                if (!Array.isArray(data.departamentos)) {
                    throw new Error("La respuesta de departamentos tiene un formato inválido.");
                }
                return data.departamentos;
            },
            listCities: async function (department) {
                const params = new URLSearchParams({ departamento: department });
                const data = await requestJson(`${HOSTS.ventas}/departamentos-ciudades?${params.toString()}`, { requireCompany: false });
                if (!Array.isArray(data.ciudades)) {
                    throw new Error("La respuesta de ciudades tiene un formato inválido.");
                }
                return data.ciudades;
            }
        },
        puc: {
            listSubaccounts: async function (query, clase) {
                const params = new URLSearchParams();
                if (query && String(query).trim()) {
                    params.set("busqueda", String(query).trim());
                }
                if (clase) params.set("clase", String(clase).trim());
                const qs = params.toString();
                const data = await requestJson(`${HOSTS.ventas}/subcuentas-puc${qs ? "?" + qs : ""}`, { requireCompany: false });
                return Array.isArray(data.subcuentas) ? data.subcuentas : [];
            }
        },
        items: {
            list: async function (opts) {
                const params = new URLSearchParams();
                const nit = getNit();
                if (nit) params.set("nit_empresa", nit);
                if (opts && opts.busqueda) params.set("busqueda", String(opts.busqueda).trim());
                if (opts && opts.tipo && opts.tipo !== "Todos") params.set("tipo", opts.tipo);
                if (opts && opts.estado && opts.estado !== "Todos") params.set("estado", opts.estado);
                const qs = params.toString();
                const data = await requestJson(`${HOSTS.ventas}/articulos${qs ? "?" + qs : ""}`);
                const rows = Array.isArray(data.articulos) ? data.articulos : [];
                return rows.map(normalizeItem);
            },
            get: async function (codigo) {
                const encoded = encodeURIComponent(String(codigo).trim());
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                const data = await requestJson(`${HOSTS.ventas}/articulos/${encoded}${qs}`);
                return normalizeItem(data.articulo || data);
            },
            create: async function (item) {
                return await requestJson(`${HOSTS.ventas}/articulos`, {
                    method: "POST",
                    body: item
                });
            },
            update: async function (codigo, item) {
                const encoded = encodeURIComponent(String(codigo).trim());
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                const data = await requestJson(`${HOSTS.ventas}/articulos/${encoded}${qs}`, {
                    method: "PUT",
                    body: item
                });
                return normalizeItem(data.articulo || data);
            },
            search: async function (query) {
                const params = new URLSearchParams();
                const nit = getNit();
                if (nit) params.set("nit_empresa", nit);
                params.set("estado", "ACTIVO");
                if (query && String(query).trim()) {
                    params.set("busqueda", String(query).trim());
                }
                const url = `${HOSTS.ventas}/articulos?${params.toString()}`;
                const data = await requestJson(url);
                const rows = Array.isArray(data.articulos) ? data.articulos : [];
                const normalized = String(query || "").trim().toLocaleLowerCase();
                return rows.map(normalizeItem).filter(function (item) {
                    if (item.status !== "Activo") return false;
                    if (!normalized) return true;
                    return [item.code, item.name, item.type].join(" ").toLocaleLowerCase().includes(normalized);
                });
            }
        },
        sales: {
            getActiveIvas: async function () {
                const data = await requestJson(`${HOSTS.ventas}/ivas/activos`);
                return (Array.isArray(data.ivas) ? data.ivas : []).map(function (iva) {
                    return {
                        id: String(iva.id_iva || "").trim(),
                        name: String(iva.nombre || "").trim(),
                        percentage: Number(iva.porcentaje_numerico != null ? iva.porcentaje_numerico : iva.porcentaje),
                        rate: Number(iva.factor_decimal),
                        active: iva.estado === "ACTIVO" && iva.vigente_hoy === true
                    };
                }).filter(function (iva) {
                    return iva.id && iva.active && Number.isFinite(iva.rate) &&
                        iva.rate >= 0 && iva.rate <= 1;
                });
            },
            list: async function (opts) {
                const params = new URLSearchParams();
                const nit = getNit();
                if (nit) params.set("nit_empresa", nit);
                if (opts && opts.from) params.set("fecha_inicio", opts.from);
                if (opts && opts.through) params.set("fecha_fin", opts.through);
                if (opts && opts.payment && opts.payment !== "Todas") {
                    params.set("forma_pago", opts.payment.toUpperCase().replace("É", "E"));
                }
                const qs = params.toString();
                const url = `${HOSTS.ventas}${qs ? "?" + qs : ""}`;
                const data = await requestJson(url);
                const rows = Array.isArray(data.ventas)
                    ? data.ventas
                    : (Array.isArray(data.datos) ? data.datos : (Array.isArray(data) ? data : []));
                return rows.map(normalizeSaleSummary);
            },
            listReceivables: async function () {
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                const data = await requestJson(`${HOSTS.ventas}/cartera-vencimientos${qs}`);
                const rows = Array.isArray(data.cartera) ? data.cartera : [];
                return rows.map(function (row) {
                    return normalizeSaleSummary(Object.assign({}, row, { forma_pago: "CREDITO" }));
                });
            },
            register: async function (payload) {
                const nit = getNit();
                const firstSubaccount = (payload.lines || []).find(function (l) { return l.subaccount; });
                const body = {
                    nit_empresa: nit,
                    id_cliente: String(payload.customerId || "").trim(),
                    subcuenta: payload.subaccount || (firstSubaccount ? firstSubaccount.subaccount : "") || "",
                    forma_pago: String(payload.payment || "CONTADO").toUpperCase(),
                    medio_pago: String(payload.paymentMethod || "EFECTIVO").toUpperCase(),
                    fecha_vencimiento: payload.dueDate,
                    items: (payload.lines || []).map(function (line) {
                        return {
                            codigo_item: line.code,
                            cantidad_items: Number(line.quantity || 1),
                            id_iva: String(line.ivaId || "").trim(),
                            descuento: Number(line.discountRate || 0).toFixed(4)
                        };
                    })
                };
                const qs = nit ? `?nit_empresa=${encodeURIComponent(nit)}` : "";
                const res = await requestJson(`${HOSTS.ventas}/registrar${qs}`, {
                    method: "POST",
                    body: body
                });
                return { id: res.id_venta || res.id };
            },
            get: async function (invoiceId) {
                const encodedId = encodeURIComponent(String(invoiceId).trim());
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                const data = await requestJson(
                    `${HOSTS.ventas}/facturas/${encodedId}${qs}`
                );
                return normalizeInvoice(data);
            },
            listNotes: async function (invoiceId) {
                const encodedId = encodeURIComponent(String(invoiceId).trim());
                const data = await requestJson(`${HOSTS.ventas}/${encodedId}/notas-contables`, { requireCompany: false });
                return Array.isArray(data.notas) ? data.notas : [];
            },
            createNote: async function (invoiceId, notePayload) {
                const encodedId = encodeURIComponent(String(invoiceId).trim());
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                return await requestJson(`${HOSTS.ventas}/${encodedId}/notas-contables${qs}`, {
                    method: "POST",
                    body: {
                        tipo_nota: String(notePayload.tipo_nota || "CREDITO").toUpperCase(),
                        valor_modificacion: Number(notePayload.valor_modificacion || 0)
                    }
                });
            }
        }
    };
}());
