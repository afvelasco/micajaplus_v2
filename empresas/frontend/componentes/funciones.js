async function resolverIdClasificacionMiPyME() {
  const resultado = document.getElementById('clasificacion_mipyme_resultado');
  const sector = document.getElementById('sector_economico_mipyme');
  const minimo = document.getElementById('clasificacion_minimo_cop');
  const maximo = document.getElementById('clasificacion_maximo_cop');
  const tamano = resultado && resultado.dataset.tamano;
  if (!tamano || !sector || !minimo || !maximo) {
    const formularioInformacion = document.getElementById('form-informacion-empresa');
    const sinValores = sector && minimo && maximo && !sector.value && !minimo.value && !maximo.value;
    if (formularioInformacion && sinValores) {
      return formularioInformacion.dataset.clasificacionCargada === 'false'
        ? (formularioInformacion.dataset.idClasificacion || null)
        : null;
    }
    if (formularioInformacion && sector && minimo && maximo && !minimo.value && !maximo.value &&
        formularioInformacion.dataset.rangoNoRegistrado === 'true' &&
        sector.value === formularioInformacion.dataset.sectorClasificacion) {
      return formularioInformacion.dataset.idClasificacion;
    }
    throw new Error('Completa y valida la clasificación MiPyME antes de guardar.');
  }

  const normalizarTamano = (value) => {
    const text = String(value).trim().toLocaleLowerCase('es')
      .normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    if (text.includes('micro')) return 'micro';
    if (text.includes('pequena')) return 'pequena';
    if (text.includes('mediana')) return 'mediana';
    if (text.includes('grande')) return 'grande';
    return text;
  };
  const tamanoNormalizado = normalizarTamano(tamano);

  const ingresoMinimo = Number(minimo.value.replace(/\./g, ''));
  const ingresoMaximo = maximo.value === '' ? ingresoMinimo : Number(maximo.value.replace(/\./g, ''));
  if (!Number.isSafeInteger(ingresoMinimo) || !Number.isSafeInteger(ingresoMaximo)) {
    throw new Error('Ingresa un rango de ingresos válido para calcular MiPyME.');
  }

  const calcular = (ingreso) => window.MiCajaApi.request(
    'a1',
    { method: 'POST', body: { actividad: sector.value, ingreso_anual: ingreso } }
  );
  const [clasificacionMinima, clasificacionMaxima] = await Promise.all([
    calcular(ingresoMinimo),
    calcular(ingresoMaximo)
  ]);
  if (clasificacionMinima.id_clasificacion !== clasificacionMaxima.id_clasificacion ||
      normalizarTamano(clasificacionMinima.tamano) !== tamanoNormalizado) {
    throw new Error('El rango de ingresos no coincide con una sola clasificación MiPyME registrada.');
  }
  return clasificacionMinima.id_clasificacion;
}

let ubicaciones = null;
let controladorCiiu = null;

function validarDatosContactoEmpresa() {
  const telefonoEmpresa = document.getElementById('telefono');
  const nombreRepresentante = document.getElementById('nombre_representante');
  const documentoRepresentante = document.getElementById('documento_representante');

  if (telefonoEmpresa) {
    telefonoEmpresa.setCustomValidity(
      /^0+$/.test(telefonoEmpresa.value.trim())
        ? 'El teléfono no puede contener solo ceros.'
        : ''
    );
  }
  if (nombreRepresentante) {
    const nombre = nombreRepresentante.value.trim();
    const nombreValido = /^[\p{L}\p{M}]+(?:[ '-][\p{L}\p{M}]+)*$/u.test(nombre);
    nombreRepresentante.setCustomValidity(
      nombre && !nombreValido
        ? 'Usa solo letras, espacios, guiones y apóstrofos.'
        : ''
    );
  }
  if (documentoRepresentante) {
    documentoRepresentante.setCustomValidity(
      /^0+$/.test(documentoRepresentante.value.trim())
        ? 'El documento no puede contener solo ceros.'
        : ''
    );
  }
}

function obtenerCodigoCIIU(input) {
  if (!input) return '';
  const valor = input.value.trim();
  const codigoSeleccionado = input.dataset.codigoCiiu;
  if (codigoSeleccionado && valor.startsWith(`${codigoSeleccionado} -`)) {
    return codigoSeleccionado;
  }
  const coincidencia = valor.match(/^([0-9]{1,10})\s*-/);
  return coincidencia ? coincidencia[1] : valor;
}

document.addEventListener("DOMContentLoaded", function () {

  const botonCrearEmpresaPanel = document.getElementById('role__boton-principal__dashboard_principal__8');
  if (botonCrearEmpresaPanel) {
    window.MiCajaApi.request('c1').then(function (permisos) {
      botonCrearEmpresaPanel.hidden = !permisos.puede_crear;
    }).catch(function (error) {
      const avisoPermisoCrearPanel = document.getElementById('aviso-permiso-crear-empresa');
      if (avisoPermisoCrearPanel) {
        avisoPermisoCrearPanel.textContent =
          error.message || 'No se pudieron verificar tus permisos para crear empresas.';
        avisoPermisoCrearPanel.hidden = false;
      }
      console.error('No se pudieron consultar los permisos para crear empresas.', error);
    });
  }

  const opcionesCrearEmpresa = document.getElementById('role__malla-seleccion-empresa__crear_empresa__11');
  if (opcionesCrearEmpresa) {
    const avisoPermisoCrear = document.getElementById('aviso-permiso-crear-empresa');
    window.MiCajaApi.request('c1').then(function (permisos) {
      if (permisos.puede_crear) {
        opcionesCrearEmpresa.hidden = false;
        return;
      }
      avisoPermisoCrear.textContent = 'Solo el rol CONTADOR puede crear empresas.';
      avisoPermisoCrear.hidden = false;
    }).catch(function (error) {
      avisoPermisoCrear.textContent = error.message || 'No se pudieron verificar tus permisos.';
      avisoPermisoCrear.hidden = false;
      console.error('No se pudieron consultar los permisos para crear empresas.', error);
    });
  }

  const avisoSeleccion = document.getElementById('aviso-seleccion-empresa');
  const urlActual = new URL(window.location.href);
  const aviso = urlActual.searchParams.get('aviso');
  const mensajesSeleccion = {
    'seleccionar-empresa': 'Selecciona una empresa antes de acceder al dashboard.',
    'empresa-no-disponible': 'Empresa no disponible o NIT inválido. Selecciona una empresa.'
  };
  if (avisoSeleccion && Object.prototype.hasOwnProperty.call(mensajesSeleccion, aviso)) {
    avisoSeleccion.textContent = mensajesSeleccion[aviso];
    avisoSeleccion.hidden = false;
    urlActual.searchParams.delete('aviso');
    window.history.replaceState(window.history.state, '', urlActual);
  }

  /* 2. VALIDAR DÍGITO DE VERIFICACIÓN DEL NIT */

  const inputNit = document.getElementById('numero_identificacion');
  const inputDv = document.getElementById('dv');
  const tipoIdentificacion = document.getElementById('tipo_identificacion');
  const mensajeErrorDv = document.getElementById('mensaje-error-dv');
  const esAltaEmpresa = Boolean(document.querySelector('#form-nueva-empresa, #form-historico-empresa'));
  const pesosNit = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71];
  const fechaInicioFiscal = document.getElementById('fecha_inicio_fiscal');
  document.querySelectorAll(
    '#form-nueva-empresa input[inputmode="numeric"], ' +
    '#form-historico-empresa input[inputmode="numeric"], ' +
    '#form-informacion-empresa input[inputmode="numeric"]'
  ).forEach(function (campo) {
    const esImporte = ['clasificacion_minimo_cop', 'clasificacion_maximo_cop', 'total_debitos', 'total_creditos']
      .includes(campo.id);
    campo.addEventListener('input', function () {
      const patronInvalido = esImporte ? /[^0-9.]/ : /[^0-9]/;
      if (!patronInvalido.test(campo.value)) {
        delete campo.dataset.entradaNoNumerica;
        return;
      }

      const posicion = campo.selectionStart === null ? campo.value.length : campo.selectionStart;
      const prefijo = campo.value.slice(0, posicion);
      const caracteresInvalidosAntes = esImporte
        ? prefijo.replace(/[0-9.]/g, '').length
        : prefijo.replace(/[0-9]/g, '').length;
      campo.value = esImporte
        ? campo.value.replace(/[^0-9.]/g, '')
        : campo.value.replace(/[^0-9]/g, '');
      const nuevaPosicion = Math.max(0, posicion - caracteresInvalidosAntes);
      campo.setSelectionRange(nuevaPosicion, nuevaPosicion);
      campo.dataset.entradaNoNumerica = 'true';
    });
  });

  if (fechaInicioFiscal) {
    fechaInicioFiscal.min = '1900-01-01';
    const hoy = new Date();
    hoy.setMinutes(hoy.getMinutes() - hoy.getTimezoneOffset());
    fechaInicioFiscal.max = hoy.toISOString().slice(0, 10);
  }

  ['telefono', 'nombre_representante', 'documento_representante'].forEach((id) => {
    const campo = document.getElementById(id);
    if (campo) campo.addEventListener('input', validarDatosContactoEmpresa);
  });

  if (inputNit && inputDv && tipoIdentificacion && mensajeErrorDv) {
    inputDv.readOnly = true;

    function mostrarErrorDv(mensaje, errorDv = true) {
      mensajeErrorDv.textContent = mensaje;
      mensajeErrorDv.hidden = !mensaje;
      inputDv.setAttribute('aria-invalid', mensaje && errorDv ? 'true' : 'false');
    }

    function calcularDigitoVerificacion(nit) {
      let suma = 0;

      for (let indice = 0; indice < nit.length; indice += 1) {
        const digito = Number(nit[nit.length - 1 - indice]);
        suma += digito * pesosNit[indice];
      }

      const residuo = suma % 11;
      return residuo <= 1 ? residuo : 11 - residuo;
    }

    function validarDigitoVerificacion() {
      inputNit.setCustomValidity('');
      inputDv.setCustomValidity('');
      inputNit.removeAttribute('aria-invalid');
      mostrarErrorDv('');

      const nit = inputNit.value.trim();
      if (esAltaEmpresa && nit && (!/^[0-9]{8,9}$/.test(nit) || /^0+$/.test(nit))) {
        inputDv.value = /^[0-9]{8,9}$/.test(nit) && !/^0+$/.test(nit)
          ? String(calcularDigitoVerificacion(nit))
          : '';
        const mensaje = 'El NIT debe tener 8 o 9 dígitos y no puede contener solo ceros; el DV se calcula automáticamente.';
        inputNit.setCustomValidity(mensaje);
        inputNit.setAttribute('aria-invalid', 'true');
        mostrarErrorDv(mensaje, false);
        return;
      }

      if (!nit) {
        inputDv.value = '';
        return;
      }

      if (tipoIdentificacion.value !== 'NIT') return;

      if (!/^\d{1,11}$/.test(nit)) {
        inputDv.value = '';
        const mensaje = 'Ingresa un NIT de 1 a 11 dígitos para validar el DV.';
        inputNit.setCustomValidity(mensaje);
        inputNit.setAttribute('aria-invalid', 'true');
        mostrarErrorDv(mensaje);
        return;
      }

      inputDv.value = String(calcularDigitoVerificacion(nit));
    }

    inputNit.addEventListener('input', validarDigitoVerificacion);
    tipoIdentificacion.addEventListener('change', validarDigitoVerificacion);
    validarDigitoVerificacion();
  }
  /* 3. CLASIFICACIÓN MIPYME EN TIEMPO REAL */
  let rangosMiPyME = null;
  let errorRangosMiPyME = '';
  let promesaCargaRangosMiPyME = null;

  const selectSectorMiPyME = document.getElementById('sector_economico_mipyme');
  const inputResultadoMiPyME = document.getElementById('clasificacion_mipyme_resultado');
  const inputRangoMinimoMiPyME = document.getElementById('clasificacion_minimo_cop');
  const inputRangoMaximoMiPyME = document.getElementById('clasificacion_maximo_cop');
  const badgeTamanoMiPyME = document.getElementById('badge-tamano-mipyme');
  const detalleRangoMiPyME = document.getElementById('detalle-rango-mipyme');
  const detalleRangoMiPyMEEsPersistente = Boolean(
    document.querySelector('#form-nueva-empresa, #form-historico-empresa')
  );

  function agregarPuntoMiles(valor) {
    const valorLimpio = valor.replace(/\D/g, '');
    return valorLimpio.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  }

  function formatearInputMiles(input, evento) {
    if (/[^0-9.]/.test(input.value)) return;
    const separadoresValidos = /^[0-9]{1,3}(?:\.[0-9]{3})+$/.test(input.value);
    if (evento && input.value.includes('.') &&
        ((evento.data && evento.data.includes('.')) || evento.inputType === 'insertFromPaste') &&
        !separadoresValidos) {
      input.dataset.formatoManualInvalido = 'true';
    }
    if (input.dataset.formatoManualInvalido === 'true') {
      if (input.value.includes('.') && !separadoresValidos) return;
      delete input.dataset.formatoManualInvalido;
    }
    const posicion = input.selectionStart === null ? input.value.length : input.selectionStart;
    const digitosAntesDelCursor = input.value.slice(0, posicion).replace(/\D/g, '').length;
    input.value = agregarPuntoMiles(input.value);

    let nuevaPosicion = 0;
    let digitosContados = 0;
    while (nuevaPosicion < input.value.length && digitosContados < digitosAntesDelCursor) {
      if (/\d/.test(input.value[nuevaPosicion])) digitosContados += 1;
      nuevaPosicion += 1;
    }
    input.setSelectionRange(nuevaPosicion, nuevaPosicion);
  }

  [inputRangoMinimoMiPyME, inputRangoMaximoMiPyME].forEach(input => {
    if (!input) return;

    input.addEventListener('input', function (evento) {
      formatearInputMiles(this, evento);
    });
  });


  (function inicializarMenu() {
    const claveEmpresaActiva = 'id_empresa_activa';
    const paginaSeleccionEmpresa = 'dashboard_principal.html';
    const paginaActual = (document.body.dataset.menu || location.pathname.split('/').pop()).toLowerCase();

    const PERMISOS_MODULOS = {
      empresas: ['CONTADOR', 'AUXILIAR', 'TESORERO', 'FACTURADOR', 'ALMACEN', 'VENDEDORES'],
      compras: ['CONTADOR', 'AUXILIAR', 'ALMACEN'],
      ventas: ['CONTADOR', 'AUXILIAR', 'FACTURADOR', 'VENDEDORES'],
      usuarios: ['CONTADOR'],
      iva: ['CONTADOR']
    };

    const opcionesMenu = [
      {
        titulo: 'Empresas',
        roles: PERMISOS_MODULOS.empresas,
        ambitoGlobal: false,
        paginas: ['dashboard_empresa.html', 'crear_empresa.html', 'formulario_nueva.html', 'formulario_historico.html'],
        enlaces: [
          { texto: 'Información de empresa', href: 'informacion_empresa.html', requiereEmpresa: true, roles: PERMISOS_MODULOS.empresas, ambitoGlobal: false },
          { texto: 'Gestión de IVA', href: 'iva.html', requiereEmpresa: false, roles: PERMISOS_MODULOS.iva, ambitoGlobal: true },
          { texto: 'Reportes', href: 'reportes.html', requiereEmpresa: true, roles: ['CONTADOR'], ambitoGlobal: false },
          { texto: 'Cambiar de empresa', href: 'dashboard_principal.html', roles: PERMISOS_MODULOS.empresas, ambitoGlobal: false }
        ]
      },
      {
        titulo: 'Compras',
        roles: PERMISOS_MODULOS.compras,
        ambitoGlobal: false,
        requiereEmpresa: true,
        enlaces: [
          { texto: 'Compras', href: '../../compras/comprasFrontend/compras.html', roles: PERMISOS_MODULOS.compras, ambitoGlobal: false },
          { texto: 'Proveedores', href: '../../compras/comprasFrontend/proveedores.html', roles: PERMISOS_MODULOS.compras, ambitoGlobal: false },
          { texto: 'Catálogo', href: '../../compras/comprasFrontend/catalogo.html', roles: PERMISOS_MODULOS.compras, ambitoGlobal: false }
        ]
      },
      {
        titulo: 'Ventas',
        roles: PERMISOS_MODULOS.ventas,
        ambitoGlobal: false,
        requiereEmpresa: true,
        enlaces: [
          { texto: 'Ventas', href: '../../ventas/Frontend/screen_ventas/ventas.html', roles: PERMISOS_MODULOS.ventas, ambitoGlobal: false },
          { texto: 'Clientes', href: '../../ventas/Frontend/screen_ventas/clientes.html', roles: PERMISOS_MODULOS.ventas, ambitoGlobal: false },
          { texto: 'Productos y servicios', href: '../../ventas/Frontend/screen_ventas/servicios_productos.html', roles: PERMISOS_MODULOS.ventas, ambitoGlobal: false }
        ]
      },
      {
        titulo: 'Usuarios',
        roles: PERMISOS_MODULOS.usuarios,
        ambitoGlobal: true,
        enlaces: [
          { texto: 'Crear usuarios', href: '/x/crea_usuarios.html', roles: PERMISOS_MODULOS.usuarios, ambitoGlobal: true },
          { texto: 'Vincular usuarios', href: '/x/vincular_usuario.html', roles: PERMISOS_MODULOS.usuarios, ambitoGlobal: true }
        ]
      }
    ];

    if (paginaActual === paginaSeleccionEmpresa) {
      sessionStorage.removeItem(claveEmpresaActiva);
    }

    function obtenerNitActivo() {
      return (sessionStorage.getItem(claveEmpresaActiva) || sessionStorage.getItem('empresa_activa_agw') || '').trim();
    }

    function obtenerRolesSesion() {
      const nit = obtenerNitActivo();
      let rolGlobal = String(sessionStorage.getItem('rol_global_agw') || '').trim().toUpperCase();
      if (!rolGlobal) {
        const clavesUsuario = ['usuario_agw', 'usuario', 'micajaplus.usuario', 'micajaplus_usuario'];
        for (let i = 0; i < clavesUsuario.length; i += 1) {
          const crudo = sessionStorage.getItem(clavesUsuario[i]) || localStorage.getItem(clavesUsuario[i]);
          if (!crudo) continue;
          try {
            const usr = JSON.parse(crudo);
            const r = String((usr && usr.rol) || '').trim().toUpperCase();
            if (r) {
              rolGlobal = r;
              break;
            }
          } catch (e) { /* noop */ }
        }
      }

      let rolEmpresa = '';
      if (/^\d{1,11}$/.test(nit)) {
        const empresasRaw = sessionStorage.getItem('empresas_agw') || localStorage.getItem('empresas_agw');
        if (empresasRaw) {
          try {
            const lista = JSON.parse(empresasRaw);
            if (Array.isArray(lista)) {
              const emp = lista.find(function (item) {
                return String((item && (item.nit || item.nit_empresa)) || '').trim() === nit;
              });
              if (emp) {
                rolEmpresa = String(emp.rol_en_empresa || emp.rol || '').trim().toUpperCase();
              }
            }
          } catch (e) { /* noop */ }
        }
      }

      const rolEfectivo = (/^\d{1,11}$/.test(nit) ? (rolEmpresa || rolGlobal) : rolGlobal) || rolEmpresa;
      return {
        rolGlobal: rolGlobal || rolEfectivo,
        rolEfectivo: rolEfectivo
      };
    }

    function tienePermisoRol(rol, permitidos) {
      if (!Array.isArray(permitidos) || permitidos.length === 0) return true;
      if (!rol) return false;
      return permitidos.indexOf(rol) !== -1;
    }

    function nombrePagina(href) {
      return new URL(href, location.href).pathname.split('/').pop().toLowerCase();
    }

    const hayEmpresaInicial = /^\d{1,11}$/.test(obtenerNitActivo());
    const rutasProtegidas = opcionesMenu.reduce(function (rutas, opcion) {
      opcion.enlaces.forEach(function (enlace) {
        if (opcion.requiereEmpresa || enlace.requiereEmpresa) rutas.push(enlace.href);
      });
      return rutas;
    }, []);

    if (!hayEmpresaInicial && rutasProtegidas.some(function (href) {
      return nombrePagina(href) === paginaActual;
    })) {
      location.replace(paginaSeleccionEmpresa);
    }

    const menuLateral = document.getElementById('menu-lateral');
    const botonMenu = document.getElementById('boton-menu');
    if (!menuLateral) return;

    function esPaginaDeOpcion(opcion) {
      return (opcion.paginas || []).indexOf(paginaActual) !== -1
        || opcion.enlaces.some(function (enlace) {
          return nombrePagina(enlace.href) === paginaActual;
        });
    }

    function renderizarMenuLateral() {
      const hayEmpresaActiva = /^\d{1,11}$/.test(obtenerNitActivo());
      const rolesSesion = obtenerRolesSesion();

      const opcionesVisibles = opcionesMenu
        .filter(function (opcion) {
          const rolEval = opcion.ambitoGlobal ? rolesSesion.rolGlobal : rolesSesion.rolEfectivo;
          return tienePermisoRol(rolEval, opcion.roles);
        })
        .map(function (opcion) {
          return Object.assign({}, opcion, {
            enlaces: opcion.enlaces.filter(function (enlace) {
              const rolEval = enlace.ambitoGlobal ? rolesSesion.rolGlobal : rolesSesion.rolEfectivo;
              return tienePermisoRol(rolEval, enlace.roles);
            })
          });
        })
        .filter(function (opcion) {
          return opcion.enlaces.length > 0;
        });

      const opcionesHtml = opcionesVisibles.map(function (opcion) {
        const bloqueada = Boolean(opcion.requiereEmpresa && !hayEmpresaActiva);
        const activa = esPaginaDeOpcion(opcion);
        const enlacesHtml = opcion.enlaces.map(function (enlace) {
          const oculto = (opcion.requiereEmpresa || enlace.requiereEmpresa) && !hayEmpresaActiva;
          const enlaceActivo = nombrePagina(enlace.href) === paginaActual;
          return '<li' + (oculto ? ' hidden' : '') + '><a href="' + enlace.href + '"' +
            (enlaceActivo ? ' class="enlace-activo"' : '') + '>' + enlace.texto + '</a></li>';
        }).join('');

        return '<div class="modulo_menu' + (activa ? ' modulo_activo abierta' : '') +
          (bloqueada ? ' bloqueada' : '') + '">' +
          '<a href="#" class="enlace_modulo" aria-expanded="' + activa + '"' +
          (bloqueada ? ' aria-disabled="true" title="Primero selecciona una empresa"' : '') + '>' +
          opcion.titulo + '</a>' +
          '<ul class="submenu">' + enlacesHtml + '</ul>' +
          (bloqueada ? '<p class="aviso-menu" hidden>Primero selecciona una empresa.</p>' : '') +
          '</div>';
      }).join('');

      menuLateral.innerHTML =
        '<div id="zona_marca">' +
        '<div id="logo"><figure><img src="componentes/simbolo_micaja+.png" alt="Logo MiCaja+"></figure></div>' +
        '<div id="texto_marca"><h2>MiCaja+</h2><p>Gestión Contable</p></div>' +
        '</div>' +
        '<nav id="role__navegacion_interfaces__dashboard_principal__1" class="navegacion-principal">' +
        '<p>MENÚ PRINCIPAL</p>' + opcionesHtml +
        '<button type="button" class="boton-cerrar-sesion" data-logout>Cerrar sesión</button>' +
        '</nav>';

      const opciones = menuLateral.querySelectorAll('.modulo_menu');
      opciones.forEach(function (opcion) {
        opcion.querySelector('.enlace_modulo').addEventListener('click', function (evento) {
          evento.preventDefault();

          if (opcion.classList.contains('bloqueada')) {
            const aviso = opcion.querySelector('.aviso-menu');
            aviso.hidden = false;
            setTimeout(function () { aviso.hidden = true; }, 3000);
            return;
          }

          const yaEstabaAbierta = opcion.classList.contains('abierta');
          opciones.forEach(function (otra) {
            otra.classList.remove('abierta');
            otra.querySelector('.enlace_modulo').setAttribute('aria-expanded', 'false');
          });

          if (!yaEstabaAbierta) {
            opcion.classList.add('abierta');
            opcion.querySelector('.enlace_modulo').setAttribute('aria-expanded', 'true');
          }
        });
      });
    }

    renderizarMenuLateral();
    window.addEventListener('empresa-activa-actualizada', renderizarMenuLateral);

    if (botonMenu) {
      botonMenu.addEventListener('click', function () {
        document.body.classList.toggle('menu-abierto');
      });

      document.addEventListener('click', function (evento) {
        if (!menuLateral.contains(evento.target) && !botonMenu.contains(evento.target)) {
          document.body.classList.remove('menu-abierto');
        }
      });
    }
  })();

  (async function inicializarDashboard() {
    const dashboard = document.getElementById('tarjeta-panel-general');
    if (!dashboard) return;

    window.addEventListener('hashchange', function () {
      if (window.location.hash) {
        window.location.replace('dashboard_principal.html?aviso=empresa-no-disponible');
      }
    });

    const url = new URL(window.location.href);
    const ids = url.searchParams.getAll('id');
    if ((ids.length > 0 && (ids.length !== 1 || !/^\d{1,11}$/.test(ids[0])))
        || Array.from(url.searchParams.keys()).some(key => key !== 'id')
        || url.hash) {
      window.location.replace('dashboard_principal.html?aviso=empresa-no-disponible');
      return;
    }

    const seleccionado = sessionStorage.getItem('id_empresa_activa') || '';
    const nit = ids.length ? ids[0] : (/^\d{1,11}$/.test(seleccionado) ? seleccionado : '');
    if (!nit) {
      window.location.replace('dashboard_principal.html?aviso=seleccionar-empresa');
      return;
    }

    if (!ids.length) {
      url.searchParams.set('id', nit);
      window.history.replaceState(window.history.state, '', url);
    }
    const movementList = document.querySelector('#tarjeta-ultimos-movimientos .lista-detalle');
    const setText = (id, value) => {
      const element = document.getElementById(id);
      if (element) element.textContent = value;
    };
    const setListMessage = (list, message) => {
      if (!list) return;
      const item = document.createElement('li');
      item.className = 'fila-detalle';
      item.textContent = message;
      list.replaceChildren(item);
    };
    const setError = (message, showCompanyLink) => {
      const error = document.getElementById('dashboard-error');
      if (!error) return;
      error.replaceChildren(document.createTextNode(message));
      if (showCompanyLink) {
        error.append(document.createTextNode(' '));
        const link = document.createElement('a');
        link.href = 'dashboard_principal.html';
        link.textContent = 'Volver al listado de empresas';
        error.appendChild(link);
      }
    };
    const money = new Intl.NumberFormat('es-CO', {
      style: 'currency',
      currency: 'COP',
      maximumFractionDigits: 2
    });

    try {
      const response = await window.MiCajaApi.request(
        'a9',
        { companyNit: nit, parameter: nit }
      );
      if (!response || !response.empresa || !response.metricas) {
        throw new Error('El backend devolvió datos incompletos para el dashboard.');
      }
      const company = response.empresa;
      const metrics = response.metricas;
      if (String(company.nit) !== nit) {
        throw new Error('El backend devolvió datos de otra empresa. No se mostrarán.');
      }
      const metricNames = [
        'ingresos_mes',
        'gastos_mes',
        'facturas_pendientes',
        'balance_general_estimado'
      ];
      metricNames.forEach((name) => {
        if (typeof metrics[name] !== 'number' || !Number.isFinite(metrics[name])) {
          throw new Error(`El backend devolvió un valor inválido para ${name}.`);
        }
      });
      const companyName = company.razon_social || company.nombre_comercial;
      if (typeof companyName !== 'string' || companyName.trim() === '') {
        throw new Error('El backend no devolvió el nombre de la empresa.');
      }
      if (!Array.isArray(metrics.ultimos_movimientos)) {
        throw new Error('El backend devolvió una lista de movimientos inválida.');
      }

      sessionStorage.setItem('id_empresa_activa', nit);
      sessionStorage.setItem('empresa_activa_agw', nit);
      window.dispatchEvent(new Event('empresa-activa-actualizada'));

      setText('dashboard-nombre-empresa', companyName);
      setText(
        'dashboard-nit-empresa',
        `NIT: ${company.nit}${company.digito_verificacion ? `-${company.digito_verificacion}` : ''}`
      );
      setText('dashboard-ingresos-mes', money.format(metrics.ingresos_mes));
      setText('dashboard-gastos-mes', money.format(metrics.gastos_mes));
      setText('dashboard-facturas-pendientes', String(metrics.facturas_pendientes));
      setText('dashboard-balance-estimado', money.format(metrics.balance_general_estimado));
      setText('dashboard-ingresos-periodo', `Datos de ${new Date().toLocaleDateString('es-CO', {
        month: 'long',
        year: 'numeric'
      })}`);
      setText('dashboard-gastos-periodo', `Datos de ${new Date().toLocaleDateString('es-CO', {
        month: 'long',
        year: 'numeric'
      })}`);

      if (movementList) {
        movementList.replaceChildren();
        const movements = metrics.ultimos_movimientos;
        if (movements.length === 0) {
          const empty = document.createElement('li');
          empty.className = 'fila-detalle';
          empty.textContent = 'No hay movimientos recientes para mostrar.';
          movementList.appendChild(empty);
        } else {
          movements.forEach((movement) => {
            const item = document.createElement('li');
            item.className = 'fila-detalle';
            const description = document.createElement('span');
            description.className = 'descripcion-fila';
            description.textContent = movement.descripcion;
            const amount = document.createElement('strong');
            amount.className = `monto-fila ${movement.tipo === 'INGRESO' ? 'monto-ingreso' : 'monto-egreso'}`;
            amount.textContent = `${movement.tipo === 'INGRESO' ? '+' : '-'}${money.format(movement.monto)}`;
            item.append(description, amount);
            movementList.appendChild(item);
          });
        }
      }
    } catch (error) {
      if (error.status === 403 || error.status === 404) {
        window.location.replace('dashboard_principal.html?aviso=empresa-no-disponible');
        return;
      }

      const message = error.message || 'No se pudo cargar el dashboard.';
      setError(message, true);
      setText('dashboard-nombre-empresa', 'No se pudo cargar la empresa');
      [
        'dashboard-ingresos-mes',
        'dashboard-gastos-mes',
        'dashboard-facturas-pendientes',
        'dashboard-balance-estimado'
      ].forEach((id) => setText(id, '—'));
      setListMessage(movementList, message);
    }
  })();
  document.querySelectorAll('input[type="email"]').forEach(input => {
    input.value = input.value.toLowerCase();
    input.addEventListener('input', function () {
      this.value = this.value.toLowerCase();
    });
  });

  function formatoCOP(valor) {
    return new Intl.NumberFormat('es-CO', {
      style: 'currency',
      currency: 'COP',
      maximumFractionDigits: 0
    }).format(valor);
  }

  function calcularClasificacionMiPyME() {
    if (!selectSectorMiPyME || !inputResultadoMiPyME || !inputRangoMinimoMiPyME || !inputRangoMaximoMiPyME) return;

    inputRangoMinimoMiPyME.setCustomValidity('');
    inputRangoMaximoMiPyME.setCustomValidity('');
    delete inputResultadoMiPyME.dataset.tamano;
    const sector = selectSectorMiPyME.value;
    const tabla = rangosMiPyME && rangosMiPyME[sector];
    if (!rangosMiPyME) {
      const mensaje = errorRangosMiPyME || 'Cargando los límites MiPyME vigentes.';
      inputResultadoMiPyME.value = mensaje;
      if (badgeTamanoMiPyME) badgeTamanoMiPyME.textContent = 'Sin calcular';
      if (detalleRangoMiPyME) detalleRangoMiPyME.textContent = mensaje;
      return;
    }
    if (!tabla) return;
    if (detalleRangoMiPyME &&
        (!detalleRangoMiPyMEEsPersistente || detalleRangoMiPyME.dataset.sectorRangoMiPyME !== sector)) {
      detalleRangoMiPyME.textContent = `Ingresos de ${sector}: Micro ${formatoCOP(0)} a ${formatoCOP(tabla.microMax)}; Pequeña ${formatoCOP(tabla.microMax + 1)} a ${formatoCOP(tabla.pequenaMax)}; Mediana ${formatoCOP(tabla.pequenaMax + 1)} a ${formatoCOP(tabla.medianaMax)}.`;
      detalleRangoMiPyME.dataset.sectorRangoMiPyME = sector;
    }

    const minimo = inputRangoMinimoMiPyME.value === '' ? null : Number(inputRangoMinimoMiPyME.value.replace(/\./g, ''));
    const maximo = inputRangoMaximoMiPyME.value === '' ? null : Number(inputRangoMaximoMiPyME.value.replace(/\./g, ''));

    if (badgeTamanoMiPyME) {
      badgeTamanoMiPyME.textContent = 'Sin calcular';
    }

    if (minimo === null) {
      const formulario = document.getElementById('form-informacion-empresa');
      if (formulario && formulario.dataset.rangoNoRegistrado === 'true' &&
          sector === formulario.dataset.sectorClasificacion && maximo === null) {
        const nombre = formulario.dataset.nombreClasificacion;
        inputResultadoMiPyME.value = `${nombre} (${sector})`;
        if (badgeTamanoMiPyME) badgeTamanoMiPyME.textContent = nombre;
        if (!detalleRangoMiPyMEEsPersistente && detalleRangoMiPyME) {
          detalleRangoMiPyME.textContent =
            'El rango de ingresos ingresado originalmente no fue registrado. Puedes ingresarlo al editar.';
        }
        return;
      }
      inputResultadoMiPyME.value = 'Ingresa los límites para calcular';
      return;
    }

    if (!Number.isSafeInteger(minimo) || minimo < 0) {
      inputRangoMinimoMiPyME.setCustomValidity('Ingresa un mínimo entero igual o mayor a cero.');
      inputResultadoMiPyME.value = 'Rango inválido';
      if (!detalleRangoMiPyMEEsPersistente && detalleRangoMiPyME) {
        detalleRangoMiPyME.textContent = 'El mínimo debe ser un valor entero igual o mayor a cero.';
      }
      return;
    }

    if (maximo !== null && (!Number.isSafeInteger(maximo) || maximo < minimo)) {
      inputRangoMaximoMiPyME.setCustomValidity('El máximo debe ser un entero igual o mayor que el mínimo.');
      inputResultadoMiPyME.value = 'Rango inválido';
      if (!detalleRangoMiPyMEEsPersistente && detalleRangoMiPyME) {
        detalleRangoMiPyME.textContent = 'El máximo debe ser un valor entero igual o mayor que el mínimo.';
      }
      return;
    }

    let tamano = '';
    let nombreTamano = '';
    if (maximo === null && minimo > tabla.medianaMax) {
      tamano = 'grande';
      nombreTamano = 'Gran empresa';
    } else if (maximo === null) {
      inputRangoMaximoMiPyME.setCustomValidity('Completa el máximo para clasificar el rango.');
      inputResultadoMiPyME.value = 'Completa el máximo del rango';
      if (!detalleRangoMiPyMEEsPersistente && detalleRangoMiPyME) {
        detalleRangoMiPyME.textContent = `Solo Gran empresa puede dejar el máximo vacío (mínimo superior a ${formatoCOP(tabla.medianaMax)}).`;
      }
      return;
    } else if (maximo <= tabla.microMax) {
      tamano = 'micro';
      nombreTamano = 'Microempresa';
    } else if (minimo >= tabla.microMax + 1 && maximo <= tabla.pequenaMax) {
      tamano = 'pequeña';
      nombreTamano = 'Pequeña empresa';
    } else if (minimo >= tabla.pequenaMax + 1 && maximo <= tabla.medianaMax) {
      tamano = 'mediana';
      nombreTamano = 'Mediana empresa';
    } else if (minimo > tabla.medianaMax) {
      tamano = 'grande';
      nombreTamano = 'Gran empresa';
    } else {
      inputRangoMaximoMiPyME.setCustomValidity('El rango debe estar dentro de una sola categoría MiPyME para el sector seleccionado.');
      inputResultadoMiPyME.value = 'Rango en más de una categoría';
      if (!detalleRangoMiPyMEEsPersistente && detalleRangoMiPyME) {
        detalleRangoMiPyME.textContent = `El rango cruza los límites de clasificación de ${sector}. Ajusta los valores para que pertenezcan a una sola categoría.`;
      }
      return;
    }

    inputResultadoMiPyME.value = `${nombreTamano} (${sector})`;
    inputResultadoMiPyME.dataset.tamano = tamano;
    if (badgeTamanoMiPyME) badgeTamanoMiPyME.textContent = nombreTamano;
    if (!detalleRangoMiPyMEEsPersistente && detalleRangoMiPyME) {
      detalleRangoMiPyME.textContent = maximo === null
        ? `Gran empresa en ${sector}: desde ${formatoCOP(minimo)}, sin límite máximo.`
        : `${nombreTamano} en ${sector}: ${formatoCOP(minimo)} a ${formatoCOP(maximo)}.`;
    }
  }

  function cargarRangosMiPyME() {
    if (rangosMiPyME) return Promise.resolve(rangosMiPyME);
    if (promesaCargaRangosMiPyME) return promesaCargaRangosMiPyME;

    promesaCargaRangosMiPyME = window.MiCajaApi.request('a0').then(catalogo => {
      const rangos = {};
      if (!Array.isArray(catalogo)) throw new Error('El catálogo MiPyME recibido no es válido.');
      catalogo.forEach(clasificacion => {
        const sector = clasificacion.actividad;
        const tamano = String(clasificacion.tamano).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
        if (tamano === 'grande') return;
        const maximo = Number(clasificacion.ingreso_max);
        const clave = { micro: 'microMax', pequena: 'pequenaMax', mediana: 'medianaMax' }[tamano];
        if (!['Manufactura', 'Servicios', 'Comercio'].includes(sector) ||
            !clave || !Number.isSafeInteger(maximo) || maximo < 0) {
          throw new Error('El catálogo MiPyME contiene límites inválidos.');
        }
        rangos[sector] = rangos[sector] || {};
        if (rangos[sector][clave] !== undefined) throw new Error('El catálogo MiPyME contiene categorías duplicadas.');
        rangos[sector][clave] = maximo;
      });
      for (const sector of ['Manufactura', 'Servicios', 'Comercio']) {
        const tabla = rangos[sector];
        if (!tabla || !(tabla.microMax < tabla.pequenaMax && tabla.pequenaMax < tabla.medianaMax)) {
          throw new Error('El catálogo MiPyME está incompleto o tiene límites inconsistentes.');
        }
      }
      rangosMiPyME = rangos;
      errorRangosMiPyME = '';
      calcularClasificacionMiPyME();
      return rangos;
    }).catch(error => {
      errorRangosMiPyME = error.message || 'No se pudieron cargar los límites MiPyME.';
      calcularClasificacionMiPyME();
      return null;
    }).finally(() => {
      promesaCargaRangosMiPyME = null;
    });

    return promesaCargaRangosMiPyME;
  }

  if (selectSectorMiPyME && inputResultadoMiPyME && inputRangoMinimoMiPyME && inputRangoMaximoMiPyME) {
    selectSectorMiPyME.addEventListener('change', calcularClasificacionMiPyME);
    inputRangoMinimoMiPyME.addEventListener('input', calcularClasificacionMiPyME);
    inputRangoMaximoMiPyME.addEventListener('input', calcularClasificacionMiPyME);
    calcularClasificacionMiPyME();
    cargarRangosMiPyME();
  }

  const mensajeErrorSaldos = document.getElementById('mensaje-error-saldos');
  const formularioHistorico = document.getElementById('form-historico-empresa');
  const inputTotalDebitos = document.getElementById('total_debitos');
  const inputTotalCreditos = document.getElementById('total_creditos');
  const inputImagenBalance = document.getElementById('imagen_balance_general');
  const nombreImagenBalance = document.getElementById('nombre-imagen-balance');
  const TAMANO_MAXIMO_IMAGEN_BALANCE = 5 * 1024 * 1024;
  const MAXIMO_TOTAL_SALDO = 9999999999;

  function validarSaldosIniciales(mostrarError) {
    if (
      !formularioHistorico || !mensajeErrorSaldos
      || !inputTotalDebitos || !inputTotalCreditos
    ) return true;

    let mensaje = '';
    const debitos = inputTotalDebitos.value === ''
      ? null
      : Number(inputTotalDebitos.value.replace(/\./g, ''));
    const creditos = inputTotalCreditos.value === ''
      ? null
      : Number(inputTotalCreditos.value.replace(/\./g, ''));
    if (debitos === null || creditos === null) {
      mensaje = 'Ingresa el total de débitos y el total de créditos.';
    } else if (
      !Number.isSafeInteger(debitos) || !Number.isSafeInteger(creditos)
      || debitos < 0 || creditos < 0
      || debitos > MAXIMO_TOTAL_SALDO || creditos > MAXIMO_TOTAL_SALDO
    ) {
      mensaje = 'Los totales deben ser enteros entre 0 y 9.999.999.999 COP.';
    } else if (debitos !== creditos) {
      mensaje = 'El balance debe cuadrar: el total de débitos debe ser igual al total de créditos.';
    }

    mensajeErrorSaldos.textContent = mensaje;
    mensajeErrorSaldos.hidden = !mensaje || (
      !mostrarError && !inputTotalDebitos.value && !inputTotalCreditos.value
    );
    return mensaje === '';
  }

  function leerImagenBalanceComoDataUrl(archivo) {
    return new Promise((resolver, rechazar) => {
      const lector = new FileReader();
      lector.addEventListener('load', () => resolver(String(lector.result)));
      lector.addEventListener('error', () => rechazar(new Error('No se pudo leer la imagen del balance.')));
      lector.readAsDataURL(archivo);
    });
  }

  if (formularioHistorico && inputTotalDebitos && inputTotalCreditos) {
    [inputTotalDebitos, inputTotalCreditos].forEach(input => {
      input.addEventListener('input', function (evento) {
        formatearInputMiles(this, evento);
        validarSaldosIniciales(false);
      });
    });
    if (inputImagenBalance) {
      inputImagenBalance.addEventListener('change', function () {
        const archivo = inputImagenBalance.files[0];
        inputImagenBalance.setCustomValidity('');
        if (archivo && !['image/png', 'image/jpeg', 'image/webp'].includes(archivo.type)) {
          inputImagenBalance.setCustomValidity('Selecciona una imagen PNG, JPG o WEBP.');
          if (nombreImagenBalance) nombreImagenBalance.textContent = 'Formato no permitido. Usa PNG, JPG o WEBP.';
        } else if (archivo && archivo.size > TAMANO_MAXIMO_IMAGEN_BALANCE) {
          inputImagenBalance.setCustomValidity('La imagen debe pesar 5 MB o menos.');
          if (nombreImagenBalance) nombreImagenBalance.textContent = 'La imagen supera el tamaño máximo de 5 MB.';
        } else if (nombreImagenBalance) {
          nombreImagenBalance.textContent = archivo
            ? archivo.name
            : 'No hay una imagen seleccionada. Tamaño máximo: 5 MB.';
        }
      });
    }
  }

  /* 4. LISTAR EMPRESAS DESDE EL BACKEND (PANEL) */
const contenedorEmpresas = document.getElementById('contenedor-empresas');
  const buscadorEmpresas = document.getElementById('buscador-empresas');
  let listaEmpresasGlobal = [];

  function renderizarTarjetas(empresas) {
    if (!contenedorEmpresas) return;
    contenedorEmpresas.innerHTML = '';

    if (empresas.length === 0) {
      contenedorEmpresas.innerHTML = `
        <div id="role__tarjetas__estado-lista-empresas" style="text-align: center; color: var(--azul-pizarra); padding: 2rem;">
          No hay empresas registradas o no coinciden con la búsqueda.
        </div>`;
      return;
    }

    const coloresAvatar = ['#011E31', '#0C4160', '#56A396'];

    empresas.forEach((emp, index) => {
      const nombre = emp.razon_social || emp.nombre_comercial || emp.nombre || 'Empresa Sin Nombre';
      const nit = emp.numero_identificacion || emp.nit || 'Sin NIT';
      const dv = (emp.dv !== undefined && emp.dv !== null && emp.dv !== '')
        ? `-${emp.dv}`
        : (emp.digito_verificacion !== undefined && emp.digito_verificacion !== null ? `-${emp.digito_verificacion}` : '');
      const ciudad = emp.ciudad || 'Colombia';
      
      const estadoDato = emp.activo !== undefined && emp.activo !== null
        ? emp.activo
        : emp.estado;
      const valorEstado = typeof estadoDato === 'string'
        ? estadoDato.trim().toLowerCase()
        : estadoDato;
      const empresaActiva = ![false, 0, 'false', '0', 'inactivo', 'inactiva', 'no'].includes(valorEstado);
      const textoEstado = empresaActiva ? 'Activo' : 'Inactivo';
      const claseEstado = empresaActiva
        ? 'estado-empresa-activa'
        : 'estado-empresa-inactiva';

      

      const iniciales = nombre.trim().substring(0, 2).toUpperCase();
      const colorFondo = coloresAvatar[index % coloresAvatar.length];

      const tarjeta = document.createElement('article');
      tarjeta.id = `role__tarjetas__tarjeta-empresa-item__${index}`;
      tarjeta.tabIndex = 0;
      tarjeta.setAttribute('role', 'link');
      tarjeta.setAttribute('aria-label', `Abrir empresa ${nombre}`);
      const info = document.createElement('div');
      info.id = `info-empresa-${index}`;
      const avatar = document.createElement('div');
      avatar.id = `avatar-empresa-${index}`;
      avatar.style.backgroundColor = colorFondo;
      avatar.textContent = iniciales;
      const companyData = document.createElement('div');
      const heading = document.createElement('h3');
      heading.id = `nombre-empresa-${index}`;
      heading.append(document.createTextNode(`${nombre} `));
      const stateBadge = document.createElement('span');
      stateBadge.className = `etiqueta-obligacion ${claseEstado}`;
      stateBadge.textContent = textoEstado;
      heading.appendChild(stateBadge);
      const details = document.createElement('p');
      details.id = `detalles-empresa-${index}`;
      details.textContent = `NIT ${nit}${dv} • ${ciudad}`;
      companyData.append(heading, details);
      info.append(avatar, companyData);
      const arrow = document.createElement('div');
      arrow.id = `icono-flecha-${index}`;
      arrow.textContent = '›';
      tarjeta.append(info, arrow);

      function abrirEmpresa() {
        const identificador = emp.nit || emp.id || emp.numero_identificacion;
        if (identificador) {
          sessionStorage.setItem('id_empresa_activa', identificador);
          window.location.href = `dashboard_empresa.html?id=${encodeURIComponent(identificador)}`;
        }
      }
      tarjeta.addEventListener('click', abrirEmpresa);
      tarjeta.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          abrirEmpresa();
        }
      });

      contenedorEmpresas.appendChild(tarjeta);
    });
  }

  async function cargarEmpresasDesdeBackend() {
    if (!contenedorEmpresas) return;

    try {
      const datos = await window.MiCajaApi.request('a3', { query: new URLSearchParams({ limit: '100' }) });
      listaEmpresasGlobal = Array.isArray(datos) ? datos : (datos.data || datos.empresas || []);
      renderizarTarjetas(listaEmpresasGlobal);
    } catch (error) {
      console.error('Error cargando empresas:', error);
      const errorMessage = document.createElement('div');
      errorMessage.id = 'role__tarjetas__error-lista-empresas';
      errorMessage.style.cssText = 'text-align:center;color:#b91c1c;padding:2rem;';
      errorMessage.textContent = error.message || 'No se pudo conectar con el servidor para cargar las empresas.';
      contenedorEmpresas.replaceChildren(errorMessage);
    }
  }

  if (contenedorEmpresas) {
    cargarEmpresasDesdeBackend();

    if (buscadorEmpresas) {
      buscadorEmpresas.addEventListener('input', function (e) {
        const texto = e.target.value.toLowerCase().trim();
        const filtradas = listaEmpresasGlobal.filter(emp => {
          const nombre = (emp.razon_social || emp.nombre_comercial || emp.nombre || '').toLowerCase();
          const nit = String(emp.numero_identificacion || emp.nit || '').toLowerCase();
          return nombre.includes(texto) || nit.includes(texto);
        });
        renderizarTarjetas(filtradas);
      });
    }
  }
  /* 5. ENVIAR NUEVA EMPRESA AL BACKEND (POST) */
const formularioEmpresa = document.querySelector('#form-nueva-empresa, #form-historico-empresa');
  if (formularioEmpresa && !document.getElementById('form-informacion-empresa')) {
    const botonGuardarEmpresa = formularioEmpresa.querySelector('button[type="submit"]');
    const avisoPermisosCrear = document.createElement('p');
    avisoPermisosCrear.setAttribute('role', 'alert');
    avisoPermisosCrear.setAttribute('aria-live', 'polite');
    avisoPermisosCrear.hidden = true;
    formularioEmpresa.before(avisoPermisosCrear);
    let puedeCrearEmpresa = false;

    if (botonGuardarEmpresa) botonGuardarEmpresa.disabled = true;
    window.MiCajaApi.request('c1').then(function (permisos) {
      if (permisos.puede_crear) {
        puedeCrearEmpresa = true;
        if (botonGuardarEmpresa) botonGuardarEmpresa.disabled = false;
        return;
      }
      avisoPermisosCrear.textContent = 'Solo el rol CONTADOR puede crear empresas.';
      avisoPermisosCrear.hidden = false;
    }).catch(function (error) {
      avisoPermisosCrear.textContent = error.message || 'No se pudieron verificar tus permisos.';
      avisoPermisosCrear.hidden = false;
      console.error('No se pudieron consultar los permisos para crear empresas.', error);
    });

    formularioEmpresa.addEventListener('submit', async function (e) {
      e.preventDefault();
      if (!puedeCrearEmpresa) {
        avisoPermisosCrear.textContent = 'Solo el rol CONTADOR puede crear empresas.';
        avisoPermisosCrear.hidden = false;
        return;
      }

      const formularioActual = e.currentTarget;
      validarDatosContactoEmpresa();
      controladorCiiu.validar();
      if (!ubicaciones || ubicaciones.estado !== 'listo') {
        document.getElementById('estado-ubicaciones').textContent =
          'No se pueden guardar los datos sin cargar los departamentos y municipios. Recarga la página.';
        return;
      }
      if (formularioActual === formularioHistorico && !validarSaldosIniciales(true)) {
        formularioActual.reportValidity();
        return;
      }

      if (rangosMiPyME) calcularClasificacionMiPyME();
      if (!formularioActual.checkValidity()) {
        formularioActual.reportValidity();
        return;
      }

      try {
        const submitButton = formularioActual.querySelector('[type="submit"]');
        if (submitButton) submitButton.disabled = true;
        const fechaApertura = document.getElementById('fecha_inicio_fiscal')?.value || null;
        const esHistorica = formularioActual === formularioHistorico;
        const nit = document.getElementById('numero_identificacion')?.value.trim() || '';
        if (!rangosMiPyME) {
          await cargarRangosMiPyME();
          calcularClasificacionMiPyME();
        }
        if (!rangosMiPyME) {
          throw new Error(errorRangosMiPyME || 'No se pudieron cargar los límites MiPyME vigentes.');
        }
        calcularClasificacionMiPyME();
        if (!formularioActual.checkValidity()) {
          formularioActual.reportValidity();
          return;
        }
        if (!inputResultadoMiPyME?.dataset.tamano) {
          throw new Error(detalleRangoMiPyME?.textContent || 'Revisa el sector y el rango de ingresos MiPyME.');
        }
        const idClasificacion = await resolverIdClasificacionMiPyME();
        const archivoImagenBalance = esHistorica ? inputImagenBalance?.files[0] : null;
        const imagenBalance = archivoImagenBalance
          ? await leerImagenBalanceComoDataUrl(archivoImagenBalance)
          : null;
        const totalesSaldo = esHistorica ? {
          total_debitos: Number(inputTotalDebitos.value.replace(/\./g, '')),
          total_creditos: Number(inputTotalCreditos.value.replace(/\./g, '')),
          imagen_balance_general: imagenBalance,
          imagen_nombre: archivoImagenBalance ? archivoImagenBalance.name : null
        } : null;
        const pendingKey = `registro_empresa_pendiente_${nit}`;
        let pending = null;
        try {
          pending = esHistorica ? JSON.parse(sessionStorage.getItem(pendingKey) || 'null') : null;
        } catch {
          pending = null;
        }
        if (pending && pending.empresaCreada && pending.nit !== nit) {
          pending = null;
        }

        const datosNuevaEmpresa = {
          razon_social: document.getElementById('razon_social')?.value || '',
          nombre_comercial: document.getElementById('nombre_comercial')?.value || '',
          tipo_identificacion: document.getElementById('tipo_identificacion')?.value || 'NIT',
          pais: document.getElementById('pais')?.value || 'Colombia',
          numero_identificacion: nit,
          dv: document.getElementById('dv')?.value || '',
          departamento: document.getElementById('departamento')?.value || '',
          ciudad: document.getElementById('ciudad')?.value || '',
          direccion: document.getElementById('direccion')?.value || '',
          telefono: document.getElementById('telefono')?.value || '',
          correo_electronico: document.getElementById('correo_electronico')?.value || '',
          fecha_inicio_fiscal: fechaApertura,
          modo_inicializacion: esHistorica ? 'CON_SALDOS' : 'EN_BLANCO',
          codigos_actividad_economica: controladorCiiu.codigos(),
          regimen_fiscal: document.getElementById('regimen_fiscal')?.value || '',
          sector_economico_mipyme: selectSectorMiPyME?.value || '',
          clasificacion_mipyme: inputResultadoMiPyME?.dataset.tamano || '',
          id_clasificacion: idClasificacion,
          ingreso_minimo_mipyme: inputRangoMinimoMiPyME.value.replace(/\./g, ''),
          ingreso_maximo_mipyme: inputRangoMaximoMiPyME.value === ''
            ? null : inputRangoMaximoMiPyME.value.replace(/\./g, ''),
          nombre_representante: document.getElementById('nombre_representante')?.value || '',
          documento_representante: document.getElementById('documento_representante')?.value || ''
        };

        if (!pending || !pending.empresaCreada) {
          await window.MiCajaApi.request('a3', {
            method: 'POST',
            body: datosNuevaEmpresa
          });
          pending = {
            empresaCreada: true,
            saldoCreado: false,
            nit,
            idSaldo: `SI${Date.now().toString(36).slice(-7).toUpperCase()}`,
            fechaApertura,
            totales: totalesSaldo && {
              total_debitos: totalesSaldo.total_debitos,
              total_creditos: totalesSaldo.total_creditos
            }
          };
          if (esHistorica) sessionStorage.setItem(pendingKey, JSON.stringify(pending));
        } else if (esHistorica && !pending.saldoCreado) {
          pending.fechaApertura = fechaApertura;
          pending.totales = {
            total_debitos: totalesSaldo.total_debitos,
            total_creditos: totalesSaldo.total_creditos
          };
          sessionStorage.setItem(pendingKey, JSON.stringify(pending));
        }

        sessionStorage.setItem('id_empresa_activa', nit);
        if (esHistorica) {
          if (!pending.saldoCreado) {
            await window.MiCajaApi.request('a4', {
              method: 'POST',
              companyNit: nit,
              body: {
                id_saldo_inicial: pending.idSaldo,
                nit,
                fecha_apertura: pending.fechaApertura,
                total_debitos: totalesSaldo.total_debitos,
                total_creditos: totalesSaldo.total_creditos,
                imagen_balance_general: totalesSaldo.imagen_balance_general,
                imagen_nombre: totalesSaldo.imagen_nombre
              }
            });
            pending.saldoCreado = true;
            sessionStorage.setItem(pendingKey, JSON.stringify(pending));
          }
          await window.MiCajaApi.request(
            'a5',
            { method: 'POST', companyNit: nit, parameter: pending.idSaldo }
          );
          sessionStorage.removeItem(pendingKey);
        }
        window.location.href = 'dashboard_principal.html';
      } catch (error) {
        console.error('Error al enviar formulario:', error);
        alert(error.message || 'No se pudo guardar la empresa.');
      } finally {
        const submitButton = formularioActual.querySelector('[type="submit"]');
        if (submitButton) submitButton.disabled = false;
      }
    });
  }
  /* 6. SELECTOR DE DEPARTAMENTOS Y CIUDADES */
  const selectDepartamento = document.getElementById('departamento');
  const selectCiudad = document.getElementById('ciudad');
  const estadoUbicaciones = document.getElementById('estado-ubicaciones');
  const formularioInformacion = document.getElementById('form-informacion-empresa');

  if (selectDepartamento && selectCiudad && estadoUbicaciones) {
    const ciudadesPorDepartamento = new Map();
    ubicaciones = { estado: 'cargando', seleccionar: seleccionarUbicacion };

    function agregarOpcion(select, valor, etiqueta) {
      const option = document.createElement('option');
      option.value = valor;
      option.textContent = etiqueta;
      select.appendChild(option);
    }

    function seleccionarUbicacion(departamento, ciudad) {
      selectDepartamento.innerHTML = '<option value="" disabled selected>Selecciona un departamento...</option>';
      for (const nombre of ciudadesPorDepartamento.keys()) {
        agregarOpcion(selectDepartamento, nombre, nombre);
      }
      if (departamento && !ciudadesPorDepartamento.has(departamento)) {
        agregarOpcion(selectDepartamento, departamento, `${departamento} (valor guardado)`);
      }
      selectDepartamento.value = departamento || '';
      actualizarCiudades(ciudad);
    }

    function actualizarCiudades(ciudad) {
      const departamento = selectDepartamento.value;
      selectCiudad.innerHTML = departamento
        ? '<option value="" disabled selected>Selecciona una ciudad...</option>'
        : '<option value="" disabled selected>Selecciona primero un departamento...</option>';
      const ciudades = ciudadesPorDepartamento.get(departamento) || [];
      ciudades.forEach(nombre => agregarOpcion(selectCiudad, nombre, nombre));
      if (ciudad && !ciudades.includes(ciudad)) {
        agregarOpcion(selectCiudad, ciudad, `${ciudad} (valor guardado)`);
      }
      selectCiudad.value = ciudad || '';
      selectCiudad.disabled = !departamento ||
        Boolean(formularioInformacion && !formularioInformacion.classList.contains('modo-edicion'));
    }

    selectDepartamento.addEventListener('change', function () {
      actualizarCiudades('');
    });

    window.MiCajaApi.request('c3').then(function (catalogo) {
      if (!Array.isArray(catalogo) || catalogo.length === 0 || catalogo.some(item =>
        !item || typeof item.departamento !== 'string' || !item.departamento.trim() ||
        typeof item.ciudad !== 'string' || !item.ciudad.trim()
      )) {
        throw new Error('El catálogo de departamentos y municipios no es válido.');
      }
      catalogo.forEach(function (item) {
        if (!ciudadesPorDepartamento.has(item.departamento)) {
          ciudadesPorDepartamento.set(item.departamento, []);
        }
        ciudadesPorDepartamento.get(item.departamento).push(item.ciudad);
      });
      ubicaciones.estado = 'listo';
      seleccionarUbicacion(selectDepartamento.value, selectCiudad.value);
      estadoUbicaciones.textContent = '';
    }).catch(function (error) {
      ubicaciones.estado = 'error';
      estadoUbicaciones.textContent =
        (error.message || 'No se pudieron cargar departamentos y municipios.') + ' Recarga la página.';
      console.error('No se pudo cargar el catálogo de departamentos y municipios.', error);
    });
  }
  /* 7. BUSCADOR AUTOCOMPLETE CÓDIGOS CIIU */
  const inputCIIU = document.getElementById('codigo_actividad_economica');
  if (inputCIIU) {
    let codigosCIIU = [];
    let estadoCatalogoCIIU = 'cargando';

    function camposCiiu() {
      return Array.from(document.querySelectorAll('.malla-ciiu input[data-ciiu]'));
    }

    function validarCamposCiiu() {
      const vistos = new Set();
      camposCiiu().forEach(input => {
        const codigo = obtenerCodigoCIIU(input);
        let mensaje = '';
        if (codigo && !/^[0-9]{1,10}$/.test(codigo)) {
          mensaje = 'Selecciona una actividad de la lista o escribe un código CIIU válido.';
        } else if (codigo && vistos.has(codigo)) {
          mensaje = 'No se pueden repetir códigos CIIU.';
        }
        if (codigo) vistos.add(codigo);
        input.setCustomValidity(mensaje);
      });
    }

    function renderizarSugerencias(input, listaSugerencias, filtro = '') {
      listaSugerencias.innerHTML = '';
      const textoBusqueda = filtro.toLowerCase().trim();

      if (estadoCatalogoCIIU !== 'listo') {
        const estado = document.createElement('div');
        estado.textContent = estadoCatalogoCIIU === 'error'
          ? 'No se pudo cargar el catálogo CIIU. Puedes escribir un código válido.'
          : 'Cargando códigos CIIU...';
        listaSugerencias.appendChild(estado);
        listaSugerencias.classList.add('activa');
        return;
      }

      const filtrados = codigosCIIU.filter(item =>
        item.codigo.includes(textoBusqueda) ||
        item.desc.toLowerCase().includes(textoBusqueda)
      );

      if (filtrados.length === 0) {
        const divVacio = document.createElement('div');
        divVacio.textContent = textoBusqueda
          ? 'No hay coincidencias. Haz clic para ver todas las actividades.'
          : 'No se encontraron códigos en el catálogo.';
        divVacio.addEventListener('mousedown', (e) => {
          e.preventDefault();
          input.value = '';
          delete input.dataset.codigoCiiu;
          validarCamposCiiu();
          renderizarSugerencias(input, listaSugerencias, '');
        });
        listaSugerencias.appendChild(divVacio);
      } else {
        filtrados.forEach(item => {
          const divItem = document.createElement('div');
          const codigo = document.createElement('span');
          codigo.textContent = item.codigo;
          divItem.append(codigo, document.createTextNode(` - ${item.desc}`));

          divItem.addEventListener('mousedown', (e) => {
            e.preventDefault();
            input.dataset.codigoCiiu = item.codigo;
            input.value = `${item.codigo} - ${item.desc}`;
            validarCamposCiiu();
            listaSugerencias.innerHTML = '';
            listaSugerencias.classList.remove('activa');
          });
          listaSugerencias.appendChild(divItem);
        });
      }
      listaSugerencias.classList.add('activa');
    }

    function iniciarAutocomplete(input) {
      const listaSugerencias = document.createElement('div');
      listaSugerencias.className = 'lista-sugerencias-ciiu';
      input.parentElement.appendChild(listaSugerencias);
      function abrirSugerencias() {
        const filtro = input.value.toLowerCase().trim();
        const coincide = codigosCIIU.some(item =>
          item.codigo.includes(filtro) || item.desc.toLowerCase().includes(filtro)
        );
        renderizarSugerencias(input, listaSugerencias, coincide ? input.value : '');
      }
      input.addEventListener('focus', abrirSugerencias);
      input.addEventListener('input', () => {
        delete input.dataset.codigoCiiu;
        validarCamposCiiu();
        renderizarSugerencias(input, listaSugerencias, input.value);
      });
      input.addEventListener('blur', () => {
        setTimeout(() => listaSugerencias.classList.remove('activa'), 200);
      });
    }

    controladorCiiu = {
      codigos: () => camposCiiu().map(obtenerCodigoCIIU).filter(Boolean),
      validar: validarCamposCiiu,
      establecer: function (codigos) {
        if (!Array.isArray(codigos) || codigos.length > 4 || codigos.some(codigo => typeof codigo !== 'string')) {
          throw new Error('Los códigos CIIU recibidos no tienen un formato válido.');
        }
        camposCiiu().forEach((input, index) => {
          input.value = codigos[index] || '';
          delete input.dataset.codigoCiiu;
        });
        validarCamposCiiu();
      }
    };
    camposCiiu().forEach(iniciarAutocomplete);

    window.MiCajaApi.request('c0').then(function (catalogo) {
      if (!Array.isArray(catalogo) || catalogo.some(item =>
        !item || typeof item.codigo !== 'string' || typeof item.desc !== 'string'
      )) {
        throw new Error('El catálogo CIIU recibido no tiene el formato esperado.');
      }
      codigosCIIU = catalogo;
      estadoCatalogoCIIU = 'listo';
      if (camposCiiu().includes(document.activeElement)) {
        document.activeElement.dispatchEvent(new Event('focus'));
      }
    }).catch(function (error) {
      estadoCatalogoCIIU = 'error';
      console.error('No se pudo cargar el catálogo CIIU.', error);
      if (camposCiiu().includes(document.activeElement)) {
        document.activeElement.dispatchEvent(new Event('focus'));
      }
    });
  }

  document.querySelectorAll(
    '#form-nueva-empresa input[inputmode="numeric"], ' +
    '#form-historico-empresa input[inputmode="numeric"], ' +
    '#form-informacion-empresa input[inputmode="numeric"]'
  ).forEach(function (campo) {
    const mensaje = document.createElement('small');
    mensaje.id = `error-numerico-${campo.id}`;
    mensaje.className = 'mensaje-campo-numerico';
    mensaje.textContent = 'Ingresa solo números.';
    mensaje.hidden = true;
    mensaje.setAttribute('aria-live', 'polite');
    const contenedorControl = campo.closest('.control-maximo-rango-mipyme');
    if (contenedorControl) {
      contenedorControl.insertAdjacentElement('afterend', mensaje);
    } else {
      campo.insertAdjacentElement('afterend', mensaje);
    }
    const descripcion = campo.getAttribute('aria-describedby');
    campo.setAttribute('aria-describedby', descripcion ? `${descripcion} ${mensaje.id}` : mensaje.id);
    const esImporte = ['clasificacion_minimo_cop', 'clasificacion_maximo_cop', 'total_debitos', 'total_creditos']
      .includes(campo.id);
    campo.addEventListener('input', function () {
      const invalido = campo.dataset.entradaNoNumerica === 'true' ||
        (esImporte ? /[^0-9.]/ : /[^0-9]/).test(campo.value) ||
        campo.dataset.formatoManualInvalido === 'true';
      campo.classList.toggle('campo-numerico-invalido', invalido);
      mensaje.textContent = esImporte && campo.dataset.formatoManualInvalido === 'true'
        ? 'Usa puntos únicamente como separadores de miles.'
        : 'Ingresa solo números.';
      mensaje.hidden = !invalido;
      if (invalido) {
        campo.setAttribute('aria-invalid', 'true');
      } else if (campo.validity.valid) {
        campo.removeAttribute('aria-invalid');
      }
      delete campo.dataset.entradaNoNumerica;
    });
  });

  ['razon_social', 'nombre_comercial', 'nombre_representante'].forEach(function (id) {
    const campo = document.getElementById(id);
    if (!campo) return;

    const mensaje = document.createElement('small');
    mensaje.id = `error-numeros-${id}`;
    mensaje.className = 'mensaje-error-nombre';
    mensaje.textContent = 'Ingresa solo letras.';
    mensaje.hidden = true;
    mensaje.setAttribute('role', 'alert');
    mensaje.setAttribute('aria-live', 'polite');
    campo.insertAdjacentElement('afterend', mensaje);

    const descripcion = campo.getAttribute('aria-describedby');
    campo.setAttribute('aria-describedby', descripcion ? `${descripcion} ${mensaje.id}` : mensaje.id);
    campo.addEventListener('input', function () {
      const posicion = campo.selectionStart === null ? campo.value.length : campo.selectionStart;
      const digitosAntesDelCursor = (campo.value.slice(0, posicion).match(/[0-9]/g) || []).length;
      const tieneNumeros = /[0-9]/.test(campo.value);
      if (tieneNumeros) {
        campo.value = campo.value.replace(/[0-9]/g, '');
        const nuevaPosicion = Math.max(0, posicion - digitosAntesDelCursor);
        campo.setSelectionRange(nuevaPosicion, nuevaPosicion);
      }

      mensaje.hidden = !tieneNumeros;
      campo.classList.toggle('campo-texto-invalido', tieneNumeros);
      if (id === 'nombre_representante') validarDatosContactoEmpresa();
    });
  });
});


/* ----------------------- EDITAR EMPRESA ----------------------- */

// Solo corre en la página de información (si no hay formulario, no hace nada)
document.addEventListener("DOMContentLoaded", function () {
    const formulario = document.getElementById("form-informacion-empresa");
    if (!formulario) return;

    const botonEditar = document.getElementById("btn-editar-empresa");
    const botonCancelar = document.getElementById("btn-cancelar-edicion");
    const botonInhabilitar = document.getElementById("btn-inhabilitar-empresa");
    const nota = document.getElementById("nota-formulario");
    const textoNota = nota.textContent;
    const obtenerCampos = () => formulario.querySelectorAll("input, select");
    let valoresOriginales = {};
    let codigosOriginales = [];
    let puedeEditarEmpresa = false;

    // Los campos deshabilitados no pueden enfocarse ni seleccionarse fuera de edición.
    function bloquearCampos(bloquear) {
        obtenerCampos().forEach(function (campo) {
            if (
                campo.dataset.soloLectura === "true"
                || campo.hasAttribute("readonly")
                || campo.dataset.calculado === "true"
            ) {
                campo.disabled = true;
            } else {
                campo.disabled = bloquear;
            }
        });
        formulario.classList.toggle("modo-edicion", !bloquear);
        const departamento = document.getElementById('departamento');
        const ciudad = document.getElementById('ciudad');
        if (ciudad) ciudad.disabled = bloquear || !departamento.value;
    }

    function iniciarEdicion() {
        if (!ubicaciones || ubicaciones.estado !== 'listo') {
            nota.textContent = 'Espera a que carguen los departamentos y municipios, o recarga la página si hubo un error.';
            return;
        }
        valoresOriginales = {};
        obtenerCampos().forEach(function (campo) {
            if (campo.type !== "file") valoresOriginales[campo.id] = campo.value;
        });
        codigosOriginales = controladorCiiu.codigos();
        bloquearCampos(false);
        botonEditar.textContent = "Guardar cambios";
        botonCancelar.hidden = false;
        nota.textContent = "Estás editando la información de la empresa.";
        document.getElementById("razon_social").focus();
    }

    function terminarEdicion() {
        bloquearCampos(true);
        botonEditar.textContent = "Editar empresa";
        botonCancelar.hidden = true;
    }

    // Al cargar, todo bloqueado y sincronizado con la empresa activa
    bloquearCampos(true);
    botonEditar.disabled = true;
    botonEditar.hidden = true;
    if (botonInhabilitar) botonInhabilitar.hidden = true;
    const nitEmpresa = window.MiCajaApi.getActiveNit();
    if (!nitEmpresa) {
        nota.textContent = 'Selecciona una empresa antes de consultar su información.';
    } else {
        window.MiCajaApi.request('a6', {
            parameter: nitEmpresa,
            companyNit: nitEmpresa
        }).then(function (empresa) {
            window.MiCajaApi.request('c1', { companyNit: nitEmpresa })
                .then(function (permisos) {
                    puedeEditarEmpresa = Boolean(permisos.puede_editar);
                    botonEditar.hidden = !permisos.puede_editar;
                    if (botonInhabilitar) botonInhabilitar.hidden = !permisos.puede_eliminar;
                    if (!permisos.puede_editar) {
                        nota.textContent = 'Vista de solo lectura. El rol AUXILIAR puede consultar, pero no modificar empresas.';
                    }
                })
                .catch(function (error) {
                    nota.textContent = error.message || 'No se pudieron verificar tus permisos para esta empresa.';
                    console.error('No se pudieron consultar los permisos de la empresa.', error);
                });

            const camposEmpresa = {
                razon_social: empresa.razon_social,
                nombre_comercial: empresa.nombre_comercial,
                numero_identificacion: empresa.nit,
                dv: empresa.digito_verificacion,
                pais: empresa.pais,
                direccion: empresa.direccion,
                telefono: empresa.telefono,
                correo_electronico: empresa.email,
                regimen_fiscal: empresa.regimen_fiscal_tributario,
                fecha_inicio_fiscal: empresa.fecha_inicio_fiscal,
                nombre_representante: empresa.representante_legal,
                documento_representante: empresa.numero_identificacion_representante
            };
            Object.entries(camposEmpresa).forEach(function ([id, value]) {
                const campo = document.getElementById(id);
                if (campo && value !== null && value !== undefined) campo.value = String(value);
            });
            validarDatosContactoEmpresa();
            controladorCiiu.establecer(
                empresa.codigos_actividad_economica || (empresa.codigo_actividad_economica ? [empresa.codigo_actividad_economica] : [])
            );
            if (ubicaciones) ubicaciones.seleccionar(empresa.departamento || '', empresa.ciudad || '');
            document.querySelector("#tarjeta-info-principal h2").textContent = empresa.razon_social;
            document.querySelector("#tarjeta-info-principal .insignia-empresa span").textContent =
                empresa.sigla || empresa.nombre_comercial.slice(0, 2).toUpperCase();
            const estado = document.getElementById('activo');
            if (estado) estado.value = empresa.estado === 'ACTIVO' ? 'true' : 'false';
            formulario.dataset.idClasificacion = empresa.id_clasificacion || '';
            formulario.dataset.clasificacionCargada = 'false';
            const sectorMiPyME = document.getElementById('sector_economico_mipyme');
            const minimoMiPyME = document.getElementById('clasificacion_minimo_cop');
            const maximoMiPyME = document.getElementById('clasificacion_maximo_cop');
            const formatoIngreso = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0 });
            minimoMiPyME.value = empresa.ingreso_minimo_mipyme == null
                ? '' : formatoIngreso.format(Number(empresa.ingreso_minimo_mipyme));
            maximoMiPyME.value = empresa.ingreso_maximo_mipyme == null
                ? '' : formatoIngreso.format(Number(empresa.ingreso_maximo_mipyme));
            if (empresa.id_clasificacion) {
                window.MiCajaApi.request(
                    'a7',
                    { parameter: empresa.id_clasificacion }
                ).then(function (clasificacion) {
                    sectorMiPyME.value = clasificacion.actividad;
                    formulario.dataset.sectorClasificacion = clasificacion.actividad;
                    formulario.dataset.nombreClasificacion = {
                        micro: 'Microempresa', pequeña: 'Pequeña empresa',
                        mediana: 'Mediana empresa', grande: 'Gran empresa'
                    }[String(clasificacion.tamano).toLowerCase()] || clasificacion.tipo_mipyme;
                    formulario.dataset.rangoNoRegistrado = String(empresa.ingreso_minimo_mipyme == null);
                    sectorMiPyME.dispatchEvent(new Event('change', { bubbles: true }));
                    minimoMiPyME.dispatchEvent(new Event('input', { bubbles: true }));
                    maximoMiPyME.dispatchEvent(new Event('input', { bubbles: true }));
                    formulario.dataset.clasificacionCargada = 'true';
                }).catch(function (error) {
                    nota.textContent = error.message || 'No se pudo cargar la clasificación MiPyME.';
                }).finally(function () {
                    botonEditar.disabled = false;
                });
            } else {
                sectorMiPyME.value = '';
                minimoMiPyME.value = '';
                maximoMiPyME.value = '';
                document.getElementById('clasificacion_mipyme_resultado').value = 'Sin clasificación asociada';
                document.getElementById('badge-tamano-mipyme').textContent = 'Sin clasificación';
                formulario.dataset.clasificacionCargada = 'true';
                botonEditar.disabled = false;
            }
            if (empresa.modo_inicializacion === 'CON_SALDOS') {
                document.getElementById('tarjeta-saldos-iniciales').hidden = false;
                window.MiCajaApi.request(
                    'a8',
                    { companyNit: nitEmpresa, parameter: nitEmpresa }
                ).then(function (saldo) {
                    document.getElementById('total_debitos').value = saldo.total_debitos;
                    document.getElementById('total_creditos').value = saldo.total_creditos;
                    document.getElementById('estado-saldo-inicial').textContent =
                        `Saldo ${saldo.estado.toLowerCase()} con ${saldo.detalles.length} líneas contables.`;
                }).catch(function (error) {
                    document.getElementById('estado-saldo-inicial').textContent =
                        error.status === 404 ? 'La empresa no tiene un saldo inicial registrado.' :
                            (error.message || 'No se pudo consultar el saldo inicial.');
                });
            }
        }).catch(function (error) {
            nota.textContent = error.message || 'No se pudo cargar la información de la empresa.';
        });
    }

    // El botón es type="submit": se intercepta para que no recargue ni cambie de página
    formulario.addEventListener("submit", async function (evento) {
        evento.preventDefault();
        if (!puedeEditarEmpresa) {
            nota.textContent = 'Solo el rol CONTADOR puede modificar esta empresa.';
            return;
        }

        // Primer clic: pasa a modo edición
        if (!formulario.classList.contains("modo-edicion")) {
            iniciarEdicion();
            return;
        }

        // Segundo clic: valida y guarda
        validarDatosContactoEmpresa();
        if (!formulario.reportValidity()) return;

        botonEditar.disabled = true;
        const datos = {
            razon_social: document.getElementById('razon_social').value,
            nombre_comercial: document.getElementById('nombre_comercial').value,
            pais: document.getElementById('pais').value,
            departamento: document.getElementById('departamento').value,
            ciudad: document.getElementById('ciudad').value,
            direccion: document.getElementById('direccion').value,
            telefono: document.getElementById('telefono').value,
            email: document.getElementById('correo_electronico').value,
            regimen_fiscal_tributario: document.getElementById('regimen_fiscal').value,
            fecha_inicio_fiscal: document.getElementById('fecha_inicio_fiscal').value || null,
            representante_legal: document.getElementById('nombre_representante').value,
            numero_identificacion_representante: document.getElementById('documento_representante').value
        };
        const minimoIngresos = document.getElementById('clasificacion_minimo_cop').value;
        const maximoIngresos = document.getElementById('clasificacion_maximo_cop').value;
        if (minimoIngresos !== '') {
            datos.ingreso_minimo_mipyme = minimoIngresos.replace(/\./g, '');
            datos.ingreso_maximo_mipyme = maximoIngresos === '' ? null : maximoIngresos.replace(/\./g, '');
        } else if (!document.getElementById('sector_economico_mipyme').value) {
            datos.ingreso_minimo_mipyme = null;
            datos.ingreso_maximo_mipyme = null;
        }
        try {
            const empresa = await window.MiCajaApi.request(
                'a6',
                { method: 'PUT', companyNit: nitEmpresa, parameter: nitEmpresa, body: datos }
            );
            formulario.dataset.idClasificacion = empresa.id_clasificacion || '';
            formulario.dataset.clasificacionCargada = 'true';
            formulario.dataset.rangoNoRegistrado = String(empresa.id_clasificacion != null && empresa.ingreso_minimo_mipyme == null);
            formulario.dataset.sectorClasificacion = document.getElementById('sector_economico_mipyme').value;
            document.querySelector("#tarjeta-info-principal h2").textContent = empresa.razon_social;
            terminarEdicion();
            nota.textContent = "Cambios guardados.";
            setTimeout(function () { nota.textContent = textoNota; }, 3000);
        } catch (error) {
            nota.textContent = error.message || "No se pudieron guardar los cambios.";
        } finally {
            botonEditar.disabled = false;
        }
    });

    if (botonInhabilitar) {
        botonInhabilitar.addEventListener("click", async function () {
            const nombreEmpresa = document.querySelector("#tarjeta-info-principal h2").textContent.trim();
            const confirmado = await window.confirmarAccionEmpresa({
                titulo: '¿Inhabilitar esta empresa?',
                mensaje: `${nombreEmpresa} dejará de estar activa, pero sus datos e historial contable se conservarán.`,
                textoConfirmar: 'Inhabilitar'
            });
            if (!confirmado) return;

            botonInhabilitar.disabled = true;
            try {
                await window.MiCajaApi.request('c2', {
                    method: 'DELETE',
                    parameter: nitEmpresa,
                    companyNit: nitEmpresa
                });
                window.location.href = 'dashboard_principal.html';
            } catch (error) {
                nota.textContent = error.message || 'No se pudo inactivar la empresa.';
                botonInhabilitar.disabled = false;
            }
        });
    }

    // Cancelar: restaura lo que había antes de editar
    botonCancelar.addEventListener("click", function () {
        obtenerCampos().forEach(function (campo) {
            if (campo.type === "file") {
                campo.value = "";
            } else if (campo.id !== "departamento" && campo.id !== "ciudad" && campo.id in valoresOriginales) {
                campo.value = valoresOriginales[campo.id];
            }
        });
        controladorCiiu.establecer(codigosOriginales);
        const inputCIIU = document.getElementById("codigo_actividad_economica");
        if (inputCIIU) {
            delete inputCIIU.dataset.codigoCiiu;
            inputCIIU.setCustomValidity("");
        }

        const selectDepartamento = document.getElementById("departamento");
        const selectCiudad = document.getElementById("ciudad");
        if (selectDepartamento && selectCiudad) {
            ubicaciones.seleccionar(valoresOriginales.departamento || "", valoresOriginales.ciudad || "");
        }

        ["numero_identificacion", "dv", "telefono", "documento_representante",
            "clasificacion_minimo_cop", "clasificacion_maximo_cop"].forEach(function (id) {
            const campo = document.getElementById(id);
            if (campo) campo.dispatchEvent(new Event("input", { bubbles: true }));
        });
        ["razon_social", "nombre_comercial", "nombre_representante"].forEach(function (id) {
            const campo = document.getElementById(id);
            const mensaje = document.getElementById(`error-numeros-${id}`);
            if (campo) campo.classList.remove("campo-texto-invalido");
            if (mensaje) mensaje.hidden = true;
        });
        validarDatosContactoEmpresa();
        const tipoIdentificacion = document.getElementById("tipo_identificacion");
        if (tipoIdentificacion) tipoIdentificacion.dispatchEvent(new Event("change", { bubbles: true }));

        terminarEdicion();
        nota.textContent = textoNota;
    });


});
