(function () {
    "use strict";

    const api = window.ComprasDatosAPI;
    if (!api) return;

    const LIMITE_PAGINA = 200;
    const RUTA_PRODUCTOS = "/productos-servicios";
    const normalizarTexto = valor => String(valor ?? "")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .trim();

    const formatearCOP = valor => {
        const numero = Number(valor ?? 0);
        if (!Number.isFinite(numero)) return "$ 0,00";
        return new Intl.NumberFormat("es-CO", {
            style: "currency",
            currency: "COP",
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }).format(numero);
    };

    const porcentajeLegible = valor => {
        if (valor === null || valor === undefined || valor === "") return "Sin asignar";
        const numero = Number(valor);
        if (!Number.isFinite(numero)) return "Sin asignar";
        const porcentaje = Math.abs(numero) <= 1 ? numero * 100 : numero;
        return `${new Intl.NumberFormat("es-CO", { maximumFractionDigits: 2 }).format(porcentaje)} %`;
    };

    const formatearFecha = valor => {
        if (!valor) return "Sin fecha";
        const fecha = String(valor).slice(0, 10);
        const partes = fecha.split("-");
        if (partes.length !== 3) return fecha;
        return `${partes[2]}/${partes[1]}/${partes[0]}`;
    };

    async function solicitarTodasLasPaginas(ruta, parametros = {}, claveColeccion) {
        const elementos = [];
        let desplazamiento = 0;

        while (true) {
            const respuesta = await api.peticion(ruta, {
                parametros: {
                    ...parametros,
                    limite: LIMITE_PAGINA,
                    desplazamiento
                }
            });
            const paginaActual = respuesta[claveColeccion];
            if (!Array.isArray(paginaActual)) {
                throw new Error(`La respuesta de ${ruta} no contiene una lista válida.`);
            }
            elementos.push(...paginaActual);
            if (paginaActual.length < LIMITE_PAGINA) break;
            desplazamiento += paginaActual.length;
        }

        return elementos;
    }

    function mostrarEstado(contenedor, mensaje, tipo = "info", mostrarIndicador = true) {
        if (!contenedor) return;
        contenedor.className = `catalogo_estado catalogo_estado--${tipo}`;
        contenedor.replaceChildren();

        if (mostrarIndicador) {
            const indicador = document.createElement("span");
            indicador.className = "catalogo_estado__indicador";
            indicador.setAttribute("aria-hidden", "true");
            contenedor.append(indicador);
        }

        const texto = document.createElement("p");
        texto.textContent = mensaje;
        contenedor.append(texto);
        contenedor.hidden = false;
    }

    function crearIconoArticulo() {
        const icono = document.createElement("span");
        icono.className = "tarjeta_articulo__icono";
        icono.setAttribute("aria-hidden", "true");
        icono.innerHTML = "<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.6\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"m3.75 7.5 8.25-4.5 8.25 4.5v9L12 21l-8.25-4.5z\"></path><path d=\"m3.75 7.5 8.25 4.5 8.25-4.5M12 12v9\"></path></svg>";
        return icono;
    }

    function crearIconoFlecha() {
        const flecha = document.createElement("span");
        flecha.className = "tarjeta_articulo__flecha";
        flecha.setAttribute("aria-hidden", "true");
        flecha.innerHTML = "<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"m9 18 6-6-6-6\"></path></svg>";
        return flecha;
    }

    const parametrosVista = new URLSearchParams(window.location.search);
    const codigoEdicion = parametrosVista.get("codigo")?.trim() || "";
    const esFormulario = Boolean(codigoEdicion) || parametrosVista.get("nuevo") === "1";

    async function iniciarPagina() {
        if (esFormulario) {
            const plantilla = document.getElementById("plantilla_formulario_articulo");
            const contenedor = document.getElementById("contenedor_catalogo");
            contenedor.classList.add("contenedor_formulario_articulo");
            contenedor.replaceChildren(plantilla.content.cloneNode(true));
            document.body.dataset.paginaCatalogo = "formulario";
            document.title = (codigoEdicion ? "Editar" : "Agregar") + " producto o servicio - Compras | MiCaja+";
        }
        try {
            const sesionValida = await api.verificarSesion();
            if (!sesionValida) return;
            if (!api.obtenerNitEmpresaActiva()) {
                throw new Error("Selecciona una empresa antes de administrar sus productos y servicios.");
            }

            if (esFormulario) {
                await iniciarFormulario();
            } else {
                await iniciarListado();
            }
        } catch (error) {
            console.error("No fue posible inicializar Productos y servicios:", error);
            const estado = document.getElementById("estado_catalogo") || document.getElementById("mensaje_formulario_articulo");
            mostrarEstado(estado, error.message || "Ocurrió un error al cargar el módulo.", "error", false);
            const guardar = document.getElementById("guardar_articulo");
            if (guardar) guardar.disabled = true;
        }
    }

    async function iniciarListado() {
        const busqueda = document.getElementById("busqueda_catalogo");
        const filtrosTipo = Array.from(document.querySelectorAll(".filtro_catalogo"));
        const filtroProveedor = document.getElementById("filtro_proveedor_catalogo");
        const lista = document.getElementById("lista_catalogo");
        const estado = document.getElementById("estado_catalogo");
        const contador = document.getElementById("contador_catalogo");
        const dialogo = document.getElementById("dialogo_detalle_articulo");
        const contenidoDialogo = document.getElementById("contenido_detalle_articulo");
        const botonEditar = document.getElementById("editar_articulo_catalogo");

        let articulos = [];
        let articuloDetalleActual = null;
        let tipoSeleccionado = "todos";
        let proveedorSeleccionado = "";

        const activarFiltros = activar => {
            if (busqueda) busqueda.disabled = !activar;
            filtrosTipo.forEach(boton => { boton.disabled = !activar; });
            if (filtroProveedor) filtroProveedor.disabled = !activar;
        };

        function llenarFiltroProveedores() {
            if (!filtroProveedor) return;
            const proveedores = new Map();
            articulos.forEach(item => {
                const documento = String(item.proveedor_documento || "").trim();
                if (!documento) return;
                proveedores.set(documento, item.nombre_empresa_proveedor || documento);
            });

            const opciones = Array.from(proveedores.entries()).sort((a, b) =>
                String(a[1]).localeCompare(String(b[1]), "es", { sensitivity: "base" })
            );
            filtroProveedor.replaceChildren(new Option("Todos los proveedores", ""));
            opciones.forEach(([documento, nombre]) => {
                filtroProveedor.add(new Option(`${nombre} · ${documento}`, documento));
            });
        }

        function mostrarDetalle(item) {
            if (!dialogo || !contenidoDialogo) return;
            articuloDetalleActual = item;

            const campos = [
                ["Código", item.id_codigo_item],
                ["Tipo", item.tipo],
                ["Proveedor", item.nombre_empresa_proveedor || "Sin información"],
                ["Documento del proveedor", item.proveedor_documento],
                ["Precio de compra", formatearCOP(item.precio_compra)],
                ["IVA", porcentajeLegible(item.monto_iva)],
                ["Subcuenta PUC", item.subcuenta || "Sin subcuenta"],
                ["Cuenta PUC", item.codigo_cuenta || "Sin cuenta"],
                ["Descripción de subcuenta", item.descripcion_subcuenta || "Sin descripción"],
                ["Retención de IVA", porcentajeLegible(item.monto_rete_iva)],
                ["ICA", porcentajeLegible(item.monto_ica)],
                ["Retención de ICA", porcentajeLegible(item.monto_rete_ica)],
                ["Retención", porcentajeLegible(item.monto_retencion)],
                ["Retención en la fuente", porcentajeLegible(item.monto_rete_fte)],
                ["Descuento", porcentajeLegible(item.descuento)],
                ["Estado del proveedor", item.estado_proveedor || "Sin información"],
                ["Fecha de registro", formatearFecha(item.fecha_registro)]
            ];

            contenidoDialogo.replaceChildren();

            const cabecera = document.createElement("header");
            cabecera.className = "detalle_articulo__encabezado";
            const etiqueta = document.createElement("span");
            etiqueta.className = "catalogo_etiqueta";
            etiqueta.textContent = item.tipo === "SERVICIO" ? "SERVICIO" : "PRODUCTO";

            const titulo = document.createElement("h2");
            titulo.id = "dialogo_titulo_articulo";
            titulo.textContent = item.nombre_pro_ser || "Producto o servicio";

            const codigo = document.createElement("p");
            codigo.textContent = `Código ${item.id_codigo_item || "—"}`;
            cabecera.append(etiqueta, titulo, codigo);

            const descripcion = document.createElement("p");
            descripcion.className = "detalle_articulo__descripcion";
            descripcion.textContent = item.descripcion_pro_ser || "Este artículo no tiene una descripción registrada.";

            const datos = document.createElement("dl");
            datos.className = "detalle_articulo__datos";
            campos.forEach(([nombre, valor]) => {
                const bloque = document.createElement("div");
                const termino = document.createElement("dt");
                termino.textContent = nombre;
                const definicion = document.createElement("dd");
                definicion.textContent = String(valor ?? "—");
                bloque.append(termino, definicion);
                datos.append(bloque);
            });

            contenidoDialogo.append(cabecera, descripcion, datos);
            if (botonEditar) botonEditar.hidden = false;
            if (typeof dialogo.showModal === "function") dialogo.showModal();
        }

        function crearTarjeta(item) {
            const tarjeta = document.createElement("button");
            tarjeta.type = "button";
            tarjeta.className = "tarjeta_articulo";
            tarjeta.setAttribute("aria-label", `Ver detalle de ${item.nombre_pro_ser || "producto o servicio"}, código ${item.id_codigo_item || "sin código"}`);

            const icono = crearIconoArticulo();
            const contenido = document.createElement("span");
            contenido.className = "tarjeta_articulo__contenido";

            const encabezado = document.createElement("span");
            encabezado.className = "tarjeta_articulo__encabezado";
            const tipo = document.createElement("span");
            const esServicio = String(item.tipo || "").toUpperCase() === "SERVICIO";
            tipo.className = `etiqueta_tipo_articulo${esServicio ? " etiqueta_tipo_articulo--servicio" : ""}`;
            tipo.textContent = esServicio ? "Servicio" : "Producto";

            const codigo = document.createElement("span");
            codigo.className = "tarjeta_articulo__codigo";
            codigo.textContent = `Código ${item.id_codigo_item || "—"}`;
            encabezado.append(tipo, codigo);

            const titulo = document.createElement("strong");
            titulo.className = "tarjeta_articulo__nombre";
            titulo.textContent = item.nombre_pro_ser || "Artículo sin nombre";

            const proveedor = document.createElement("span");
            proveedor.className = "tarjeta_articulo__proveedor";
            proveedor.textContent = `Proveedor: ${item.nombre_empresa_proveedor || item.proveedor_documento || "No disponible"}`;

            contenido.append(encabezado, titulo, proveedor);

            const precio = document.createElement("span");
            precio.className = "tarjeta_articulo__precio";
            const etiquetaPrecio = document.createElement("span");
            etiquetaPrecio.textContent = "Precio de compra";
            const valorPrecio = document.createElement("strong");
            valorPrecio.textContent = formatearCOP(item.precio_compra);
            precio.append(etiquetaPrecio, valorPrecio);

            tarjeta.append(icono, contenido, precio, crearIconoFlecha());
            tarjeta.addEventListener("click", () => mostrarDetalle(item));
            return tarjeta;
        }

        function aplicarFiltros() {
            const termino = normalizarTexto(busqueda?.value || "");
            const filtrados = articulos.filter(item => {
                const tipoItem = String(item.tipo || "").toLowerCase();
                const coincideTipo = tipoSeleccionado === "todos" || tipoItem === tipoSeleccionado;
                const coincideProveedor = !proveedorSeleccionado || String(item.proveedor_documento || "") === proveedorSeleccionado;
                const texto = normalizarTexto([
                    item.id_codigo_item,
                    item.nombre_pro_ser,
                    item.descripcion_pro_ser,
                    item.nombre_empresa_proveedor,
                    item.proveedor_documento
                ].join(" "));
                return coincideTipo && coincideProveedor && (!termino || texto.includes(termino));
            });

            lista.replaceChildren();
            contador.textContent = String(filtrados.length);
            if (!filtrados.length) {
                mostrarEstado(estado, articulos.length
                    ? "No hay productos o servicios que coincidan con los filtros seleccionados."
                    : "Todavía no hay productos o servicios registrados para esta empresa.", "vacio", false);
                return;
            }

            estado.hidden = true;
            const fragmento = document.createDocumentFragment();
            filtrados.forEach(item => fragmento.append(crearTarjeta(item)));
            lista.append(fragmento);
        }

        function prepararFiltros() {
            busqueda?.addEventListener("input", aplicarFiltros);
            filtroProveedor?.addEventListener("change", () => {
                proveedorSeleccionado = filtroProveedor.value;
                aplicarFiltros();
            });
            filtrosTipo.forEach(boton => {
                boton.addEventListener("click", () => {
                    filtrosTipo.forEach(filtro => {
                        filtro.classList.toggle("activo", filtro === boton);
                        filtro.setAttribute("aria-pressed", String(filtro === boton));
                    });
                    tipoSeleccionado = boton.dataset.tipo || "todos";
                    aplicarFiltros();
                });
            });
        }

        botonEditar?.addEventListener("click", () => {
            if (!articuloDetalleActual?.id_codigo_item) return;
            const codigo = encodeURIComponent(articuloDetalleActual.id_codigo_item);
            window.location.href = `catalogo.html?codigo=${codigo}`;
        });

        activarFiltros(false);
        mostrarEstado(estado, "Cargando productos y servicios...");
        try {
            articulos = await solicitarTodasLasPaginas(RUTA_PRODUCTOS, {}, "items");
            articulos.sort((a, b) => String(a.nombre_pro_ser || "").localeCompare(String(b.nombre_pro_ser || ""), "es", { sensitivity: "base" }));
            llenarFiltroProveedores();
            prepararFiltros();
            activarFiltros(true);
            aplicarFiltros();
        } catch (error) {
            console.error("Error al consultar productos y servicios:", error);
            lista.replaceChildren();
            contador.textContent = "0";
            mostrarEstado(estado, error.message || "No fue posible cargar los productos y servicios.", "error", false);
        }
    }

    async function iniciarFormulario() {
        const formulario = document.getElementById("formulario_producto_servicio");
        const mensaje = document.getElementById("mensaje_formulario_articulo");
        const guardar = document.getElementById("guardar_articulo");
        const proveedorSelect = document.getElementById("proveedor_articulo");
        const ivaSelect = document.getElementById("iva_articulo");
        const subcuentaSelect = document.getElementById("subcuenta_articulo");
        const buscarSubcuenta = document.getElementById("buscar_subcuenta_articulo");
        const codigoInput = document.getElementById("codigo_articulo");
        const modoEdicion = Boolean(codigoEdicion);
        let articuloOriginal = null;
        let temporizadorSubcuentas = null;
        let consecutivoConsultaSubcuentas = 0;

        const marco = window.frameElement?.id === "registro_compra" ? window.frameElement : null;
        const cargarProveedores = async () => {
            if (marco) {
                proveedorSelect.replaceChildren(new Option(marco.dataset.nombre, marco.dataset.documento));
                proveedorSelect.disabled = true;
                return;
            }
            const proveedores = await solicitarTodasLasPaginas("/proveedores", { estado: "ACTIVO" }, "proveedores");
            proveedorSelect.replaceChildren(new Option("Selecciona un proveedor", ""));
            proveedores.forEach(proveedor => {
                const nombre = proveedor.nombre_empresa_proveedor || proveedor.razon_social_socidades || "Proveedor";
                const documento = proveedor.numero_documento || "";
                proveedorSelect.add(new Option(`${nombre} · ${documento}`, documento));
            });

            if (modoEdicion && articuloOriginal?.proveedor_documento) {
                const documentoActual = String(articuloOriginal.proveedor_documento);
                const existeOpcion = Array.from(proveedorSelect.options).some(opcion => opcion.value === documentoActual);
                if (!existeOpcion) {
                    const nombre = articuloOriginal.nombre_empresa_proveedor || "Proveedor actualmente asociado";
                    proveedorSelect.add(new Option(`${nombre} · ${documentoActual} (asociado actualmente)`, documentoActual));
                }
                proveedorSelect.value = documentoActual;
            }

            proveedorSelect.disabled = false;
            if (!proveedores.length && !modoEdicion) {
                proveedorSelect.replaceChildren(new Option("No hay proveedores activos registrados", ""));
                mostrarEstado(mensaje, "Primero debes registrar al menos un proveedor activo para asociarlo al artículo.", "advertencia", false);
            }
        };

        const cargarIvas = async () => {
            const respuesta = await api.peticion(`${RUTA_PRODUCTOS}/ivas`);
            const ivas = Array.isArray(respuesta.ivas) ? respuesta.ivas : [];
            ivaSelect.replaceChildren(new Option("Sin IVA asignado", ""));
            ivas.forEach(iva => {
                const tasa = Number(iva.porcentaje);
                const proporcion = Number.isFinite(tasa) ? tasa / 100 : 0;
                ivaSelect.add(new Option(`${iva.nombre || "IVA"} · ${porcentajeLegible(tasa)}`, proporcion.toFixed(4)));
            });

            // Conserva el valor histórico al editar aunque la tarifa ya no esté activa.
            if (modoEdicion && articuloOriginal?.monto_iva !== null && articuloOriginal?.monto_iva !== undefined && articuloOriginal?.monto_iva !== "") {
                const ivaActual = Number(articuloOriginal.monto_iva);
                if (Number.isFinite(ivaActual)) {
                    const proporcionActual = Math.abs(ivaActual) <= 1 ? ivaActual : ivaActual / 100;
                    const valorActual = proporcionActual.toFixed(4);
                    const existe = Array.from(ivaSelect.options).some(opcion => opcion.value === valorActual);
                    if (!existe) {
                        ivaSelect.add(new Option(`IVA registrado actualmente · ${porcentajeLegible(proporcionActual)}`, valorActual));
                    }
                }
            }

            ivaSelect.disabled = false;
        };

        const cargarSubcuentas = async (busqueda = "") => {
            const idConsulta = ++consecutivoConsultaSubcuentas;
            const seleccionActual = subcuentaSelect.value;
            const respuesta = await api.peticion(`${RUTA_PRODUCTOS}/puc`, {
                parametros: {
                    limite: LIMITE_PAGINA,
                    busqueda: busqueda.trim()
                }
            });

            if (idConsulta !== consecutivoConsultaSubcuentas) return;
            const subcuentas = Array.isArray(respuesta.subcuentas) ? respuesta.subcuentas : [];
            const opcionSeleccionadaAnterior = seleccionActual
                ? Array.from(subcuentaSelect.options).find(opcion => opcion.value === seleccionActual)?.cloneNode(true)
                : null;
            subcuentaSelect.replaceChildren(new Option("Sin subcuenta", ""));
            subcuentas.forEach(subcuenta => {
                const codigo = String(subcuenta.cod_subcuenta || "");
                const cuenta = String(subcuenta.cod_cuenta || "");
                const descripcion = String(subcuenta.descripcion_subcuenta || "");
                const opcion = new Option(`${codigo} · ${descripcion}`, codigo);
                opcion.dataset.codigoCuenta = cuenta;
                subcuentaSelect.add(opcion);
            });

            if (seleccionActual && opcionSeleccionadaAnterior && !Array.from(subcuentaSelect.options).some(opcion => opcion.value === seleccionActual)) {
                subcuentaSelect.add(opcionSeleccionadaAnterior);
            }

            if (modoEdicion && articuloOriginal?.subcuenta) {
                const codigoActual = String(articuloOriginal.subcuenta);
                const existe = Array.from(subcuentaSelect.options).some(opcion => opcion.value === codigoActual);
                if (!existe) {
                    const opcionActual = new Option(
                        `${codigoActual} · ${articuloOriginal.descripcion_subcuenta || "Subcuenta asociada actualmente"}`,
                        codigoActual
                    );
                    opcionActual.dataset.codigoCuenta = String(articuloOriginal.codigo_cuenta || "");
                    subcuentaSelect.add(opcionActual);
                }
            }

            if (seleccionActual && Array.from(subcuentaSelect.options).some(opcion => opcion.value === seleccionActual)) {
                subcuentaSelect.value = seleccionActual;
            }
            subcuentaSelect.disabled = false;
        };

        const cargarArticuloExistente = () => {
            if (!articuloOriginal) throw new Error("No se encontró el producto o servicio solicitado.");

            document.getElementById("etiqueta_formulario_articulo").textContent = "EDICIÓN DE REGISTRO";
            document.getElementById("titulo_formulario_articulo").textContent = "Editar producto o servicio";
            document.getElementById("descripcion_formulario_articulo").textContent = "Actualiza la información de compra del artículo seleccionado.";
            document.querySelector(".catalogo_paso_actual").innerHTML = "EDICIÓN <small>/ 03</small>";
            codigoInput.value = articuloOriginal.id_codigo_item || codigoEdicion;
            codigoInput.disabled = true;
            guardar.textContent = "Guardar cambios";
            document.getElementById("nombre_articulo").value = articuloOriginal.nombre_pro_ser || "";
            document.getElementById("tipo_articulo").value = String(articuloOriginal.tipo || "").toUpperCase();
            document.getElementById("descripcion_articulo").value = articuloOriginal.descripcion_pro_ser || "";
            document.getElementById("precio_compra_articulo").value = Number(articuloOriginal.precio_compra || 0).toFixed(2);
            if (articuloOriginal.subcuenta) {
                subcuentaSelect.value = String(articuloOriginal.subcuenta);
            }

            const ivaActual = articuloOriginal.monto_iva === null || articuloOriginal.monto_iva === undefined || articuloOriginal.monto_iva === ""
                ? null
                : Number(articuloOriginal.monto_iva);
            if (ivaActual !== null && Number.isFinite(ivaActual)) {
                const ivaNormalizado = Math.abs(ivaActual) <= 1 ? ivaActual : ivaActual / 100;
                const opcionIva = Array.from(ivaSelect.options).find(opcion =>
                    opcion.value !== "" && Math.abs(Number(opcion.value) - ivaNormalizado) < 0.00005
                );
                if (opcionIva) ivaSelect.value = opcionIva.value;
            }

            document.querySelectorAll("[data-tasa]").forEach(campo => {
                const valor = Number(articuloOriginal[campo.dataset.tasa] ?? 0);
                campo.value = (Math.abs(valor) <= 1 ? valor * 100 : valor).toFixed(2);
            });
        };

        codigoInput.addEventListener("input", () => {
            if (!codigoInput.disabled) codigoInput.value = codigoInput.value.toUpperCase();
        });

        buscarSubcuenta?.addEventListener("input", () => {
            window.clearTimeout(temporizadorSubcuentas);
            temporizadorSubcuentas = window.setTimeout(() => {
                cargarSubcuentas(buscarSubcuenta.value).catch(error => {
                    console.error("No fue posible buscar subcuentas PUC:", error);
                    mostrarEstado(mensaje, error.message || "No fue posible consultar las subcuentas PUC.", "error", false);
                });
            }, 300);
        });

        mostrarEstado(mensaje, modoEdicion ? "Cargando el artículo y sus referencias..." : "Cargando proveedores, IVA y subcuentas PUC...");
        guardar.disabled = true;

        try {
            if (modoEdicion) {
                const respuesta = await api.peticion(`${RUTA_PRODUCTOS}/${encodeURIComponent(codigoEdicion)}`);
                articuloOriginal = respuesta.item;
                if (!articuloOriginal) throw new Error("No se encontró el producto o servicio solicitado.");
            }

            await Promise.all([cargarProveedores(), cargarIvas(), cargarSubcuentas()]);
            if (modoEdicion) cargarArticuloExistente();

            if (marco || proveedorSelect.options.length > 1) {
                guardar.disabled = false;
                mensaje.hidden = true;
            } else {
                guardar.disabled = true;
            }
        } catch (error) {
            console.error("Error al cargar referencias del formulario:", error);
            mostrarEstado(mensaje, error.message || "No fue posible cargar los datos necesarios para el registro.", "error", false);
            guardar.disabled = true;
            return;
        }

        formulario.addEventListener("submit", async evento => {
            evento.preventDefault();
            mensaje.hidden = true;

            const codigo = codigoInput.value.trim().toUpperCase();
            const nombre = document.getElementById("nombre_articulo").value.trim();
            const tipo = document.getElementById("tipo_articulo").value;
            const proveedor = proveedorSelect.value;
            const precioCampo = document.getElementById("precio_compra_articulo");
            const precio = Number(precioCampo.value);
            const subcuenta = subcuentaSelect.value || null;
            const codigoCuenta = subcuentaSelect.selectedOptions[0]?.dataset.codigoCuenta || "";

            if (!modoEdicion && !/^[A-Z0-9]{1,9}$/.test(codigo)) {
                mostrarEstado(mensaje, "El código debe contener entre 1 y 9 caracteres alfanuméricos.", "error", false);
                codigoInput.focus();
                return;
            }

            if (!nombre || !tipo || !proveedor || precioCampo.value === "" || !Number.isFinite(precio) || precio < 0 || precio > 99999999.99) {
                mostrarEstado(mensaje, "Revisa los campos obligatorios y el precio de compra.", "error", false);
                formulario.reportValidity();
                return;
            }

            const payload = {
                nombre_pro_ser: nombre,
                tipo,
                descripcion_pro_ser: document.getElementById("descripcion_articulo").value.trim() || null,
                precio_compra: precio.toFixed(2),
                monto_iva: ivaSelect.value || null
            };

            if (!modoEdicion) {
                payload.id_codigo_item = codigo;
                payload.proveedor_documento = proveedor;
                payload.subcuenta = subcuenta;
                if (subcuenta && codigoCuenta) payload.codigo_cuenta = codigoCuenta;
            } else {
                if (proveedor !== String(articuloOriginal.proveedor_documento || "")) {
                    payload.proveedor_documento = proveedor;
                }
                if (subcuenta !== (articuloOriginal.subcuenta || null)) {
                    payload.subcuenta = subcuenta;
                    if (subcuenta && codigoCuenta) payload.codigo_cuenta = codigoCuenta;
                }
            }

            let tasasValidas = true;
            document.querySelectorAll("[data-tasa]").forEach(campo => {
                const texto = campo.value.trim();
                const porcentaje = texto === "" ? 0 : Number(texto);
                if (!Number.isFinite(porcentaje) || porcentaje < 0 || porcentaje > 99.99) {
                    campo.setCustomValidity("El porcentaje debe estar entre 0 y 99,99 para respetar el formato de la base de datos.");
                    tasasValidas = false;
                } else {
                    campo.setCustomValidity("");
                    payload[campo.dataset.tasa] = (porcentaje / 100).toFixed(4);
                }
            });

            if (!tasasValidas || !formulario.reportValidity()) return;
            guardar.disabled = true;
            guardar.classList.add("boton_cargando");
            guardar.textContent = modoEdicion ? "Guardando cambios..." : "Guardando...";

            try {
                if (modoEdicion) {
                    await api.peticion(`${RUTA_PRODUCTOS}/${encodeURIComponent(codigoEdicion)}`, {
                        metodo: "PATCH",
                        datos: payload
                    });
                } else {
                    const alta = await api.peticion(RUTA_PRODUCTOS, {
                        metodo: "POST",
                        datos: payload
                    });
                    if (marco) {
                        marco.dispatchEvent(new CustomEvent("registrado", {
                            detail: { ...payload, id_codigo_item: alta.id_codigo_item }
                        }));
                        return;
                    }
                }

                mostrarEstado(mensaje, modoEdicion
                    ? "Los cambios del producto o servicio se guardaron correctamente."
                    : "Producto o servicio registrado correctamente.", "exito", false);
                window.setTimeout(() => {
                    window.location.href = "catalogo.html";
                }, 700);
            } catch (error) {
                console.error("Error al guardar producto o servicio:", error);
                mostrarEstado(mensaje, error.message || "No fue posible guardar el artículo.", "error", false);
                guardar.disabled = false;
                guardar.classList.remove("boton_cargando");
                guardar.innerHTML = modoEdicion
                    ? "Guardar cambios"
                    : "<span aria-hidden=\"true\">＋</span> Guardar producto o servicio";
            }
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", iniciarPagina, { once: true });
    } else {
        iniciarPagina();
    }
})();
