(function () {
    "use strict";

    const EXTERNAL_BASES = window.MI_CAJA_API_BASES || {};
    const PREVIEW_MODE = window.MI_CAJA_API_PREVIEW === true;

    const HOSTS = {
        agw: EXTERNAL_BASES.agw || "",
        ventas: EXTERNAL_BASES.ventas || ""
    };
    document.documentElement.style.visibility = "hidden";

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
        empresasLista: ["empresas_agw"]
    };
    let accessVerification = null;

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
        if (PREVIEW_MODE) return true;
        if (!getToken()) {
            const retorno = encodeURIComponent(window.location.href);
            location.href = `${ROUTES.loginUrl}?return_to=${retorno}`;
            return false;
        }
        if (!tieneEmpresaSeleccionada()) {
            location.href = ROUTES.selectorEmpresaUrl;
            return false;
        }
        return true;
    }

    function setSession(data) {
        if (!data) return;
        if (data.token) {
            const tok = String(data.token).trim();
            ["token", "token_agw", "micajaplus.token", "micajaplus_token"].forEach(function (k) {
                sessionStorage.setItem(k, tok);
                localStorage.setItem(k, tok);
            });
        }
        if (data.usuario) {
            const uJson = typeof data.usuario === "string" ? data.usuario : JSON.stringify(data.usuario);
            ["usuario", "usuario_agw", "micajaplus.usuario", "micajaplus_usuario"].forEach(function (k) {
                sessionStorage.setItem(k, uJson);
                localStorage.setItem(k, uJson);
            });
        }
        if (data.empresa) {
            const eJson = typeof data.empresa === "string" ? data.empresa : JSON.stringify(data.empresa);
            ["micajaplus_empresa", "micajaplus.empresa"].forEach(function (k) {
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
            ["id_empresa_activa", "empresa_activa_agw", "micajaplus.nit", "micajaplus_nit_empresa"].forEach(function (k) {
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
    }

    function logout() {
        clearSession();
        location.href = ROUTES.loginUrl;
    }

    async function verificarAccesoAGW() {
        if (PREVIEW_MODE) return true;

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
                body: JSON.stringify({ token: token, modulo: "ventas", nit: nit })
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
            if (data.nombre) {
                const u = getUsuario() || {};
                u.nombre = data.nombre;
                setSession({ usuario: u });
            }
            return true;
        } catch (err) {
            console.warn("No se pudo contactar /agw/verificar-acceso:", err.message);
            window.alert("No se pudo validar tu sesión. Inicia sesión nuevamente.");
            location.href = ROUTES.loginUrl;
            return false;
        }
    }

    function protegerAccesoVentas() {
        if (PREVIEW_MODE) return Promise.resolve(true);
        if (!exigirEmpresaSeleccionada()) return Promise.resolve(false);
        if (!accessVerification) {
            accessVerification = verificarAccesoAGW();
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
        const price = Number(
            raw.precio_venta != null
                ? raw.precio_venta
                : (raw.precio != null ? raw.precio : raw.price || 0)
        );
        const discount = Number(raw.descuento != null ? raw.descuento : raw.discount || 0);
        const discountPct = discount > 0 && discount < 1 ? discount * 100 : discount;
        return {
            id: code,
            code: code,
            name: raw.nombre_pro_ser || raw.nombre || raw.name || "",
            type: String(raw.tipo || raw.type || "PRODUCTO").toUpperCase(),
            subaccount: String(raw.subcuenta || raw.subcuenta_item || raw.subaccount || "").trim(),
            accountName: String(raw.nombre_subcuenta || raw.descrip_subc || raw.item_nombre_puc || raw.accountName || "").trim(),
            price: price,
            discount: discountPct,
            status: mapEstadoToFront(raw.estado || raw.status)
        };
    }

    function normalizeSaleSummary(raw) {
        return {
            id: raw.id_venta || raw.id,
            nitEmpresa: raw.nit_empresa || getNit(),
            customerId: raw.id_cliente || raw.customerId || "",
            customerName: raw.nombre_cliente || raw.customerName || "",
            date: raw.fecha || raw.date || "",
            payment: raw.forma_pago || raw.payment || "",
            paymentMethod: raw.medio_pago || raw.paymentMethod || "",
            dueDate: raw.fecha_vencimiento || raw.dueDate || null,
            total: Number(raw.total_venta != null ? raw.total_venta : raw.total || 0)
        };
    }

    function normalizeInvoice(rawPayload) {
        const venta = rawPayload.venta || rawPayload;
        const elementos = Array.isArray(rawPayload.elementos_vendidos)
            ? rawPayload.elementos_vendidos
            : (Array.isArray(venta.elementos) ? venta.elementos : (venta.lines || []));

        const subtotal = elementos.reduce(function (acc, item) {
            return acc + Number(
                item.monto_subtotal != null
                    ? item.monto_subtotal
                    : (Number(item.cantidad_items || item.quantity || 0) * Number(item.precio_unitario || item.unitPrice || 0))
            );
        }, 0);
        const total = Number(venta.total_venta != null ? venta.total_venta : venta.total || subtotal);
        const tax = elementos.reduce(function (acc, item) {
            const rate = Number(item.porcentaje_iva_aplicado || 0);
            const lineSubtotal = Number(item.monto_subtotal != null
                ? item.monto_subtotal
                : Number(item.cantidad_items || item.quantity || 0) * Number(item.precio_unitario || item.unitPrice || 0));
            return acc + Number(item.valor_iva != null ? item.valor_iva : lineSubtotal * rate);
        }, 0);

        return {
            id: venta.id_venta || venta.id,
            nitEmpresa: venta.nit_empresa || getNit(),
            date: venta.fecha || venta.date || "",
            payment: venta.forma_pago || venta.payment || "",
            paymentMethod: venta.medio_pago || venta.paymentMethod || "",
            dueDate: venta.fecha_vencimiento || venta.dueDate || null,
            subtotal: subtotal,
            tax: tax,
            total: total,
            client: {
                type: venta.tipo_identificacion || "",
                identification: venta.numero_identificacion || venta.id_cliente || "",
                name: venta.nombre_cliente || "",
                email: venta.email_cliente || venta.email || "",
                address: venta.direccion_cliente || venta.address || ""
            },
            lines: elementos.map(function (item) {
                const qty = Number(item.cantidad_items != null ? item.cantidad_items : item.quantity || 1);
                const grossUnitPrice = Number(item.precio_unitario != null ? item.precio_unitario : item.unitPrice || 0);
                const discountRate = Number(item.descuento || 0);
                const ivaRate = Number(item.porcentaje_iva_aplicado || 0);
                const lineSubtotal = Number(item.monto_subtotal != null ? item.monto_subtotal : qty * grossUnitPrice);
                return {
                    code: item.codigo_item || item.code || "",
                    name: item.nombre_pro_ser || item.name || "",
                    quantity: qty,
                    unitPrice: grossUnitPrice * (1 - discountRate),
                    ivaId: item.id_iva || "",
                    ivaName: item.nombre_iva || "",
                    ivaRate: ivaRate,
                    taxAmount: Number(item.valor_iva != null ? item.valor_iva : lineSubtotal * ivaRate),
                    subtotal: lineSubtotal
                };
            })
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
                return await requestJson(`${HOSTS.ventas}/ventas/clientes${qs}`, {
                    method: "POST",
                    body: body
                });
            },
            update: async function (client) {
                const doc = encodeURIComponent(String(client.identification || client.id).trim());
                const body = serializeClient(client);
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                return await requestJson(`${HOSTS.ventas}/ventas/clientes/${doc}${qs}`, {
                    method: "PATCH",
                    body: body
                });
            },
            setStatus: async function (id, status) {
                const doc = encodeURIComponent(String(id).trim());
                const nit = encodeURIComponent(getNit());
                const qs = nit ? `?nit_empresa=${nit}` : "";
                return await requestJson(`${HOSTS.ventas}/ventas/clientes/${doc}/estado${qs}`, {
                    method: "PATCH",
                    body: { estado: mapEstadoToBackend(status) }
                });
            }
        },
        locations: {
            listDepartments: async function () {
                const base = HOSTS.ventas || "/api/v1/ventas";
                const data = await requestJson(`${base}/departamentos-ciudades`, { requireCompany: false });
                if (!Array.isArray(data.departamentos)) {
                    throw new Error("La respuesta de departamentos tiene un formato inválido.");
                }
                return data.departamentos;
            },
            listCities: async function (department) {
                const base = HOSTS.ventas || "/api/v1/ventas";
                const params = new URLSearchParams({ departamento: department });
                const data = await requestJson(`${base}/departamentos-ciudades?${params.toString()}`, { requireCompany: false });
                if (!Array.isArray(data.ciudades)) {
                    throw new Error("La respuesta de ciudades tiene un formato inválido.");
                }
                return data.ciudades;
            }
        },
        items: {
            create: async function (item) {
                return await requestJson(`${HOSTS.ventas}/articulos`, {
                    method: "POST",
                    body: item
                });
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
                const qs = params.toString();
                const url = `${HOSTS.ventas}${qs ? "?" + qs : ""}`;
                const data = await requestJson(url);
                const rows = Array.isArray(data.ventas)
                    ? data.ventas
                    : (Array.isArray(data.datos) ? data.datos : (Array.isArray(data) ? data : []));
                return rows.map(normalizeSaleSummary);
            },
            register: async function (payload) {
                const nit = getNit();
                const body = {
                    nit_empresa: nit,
                    id_cliente: String(payload.customerId || "").trim(),
                    subcuenta: payload.subaccount || null,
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
            }
        }
    };
}());