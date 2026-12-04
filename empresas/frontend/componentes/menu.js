// =====================================================================
// MENÚ LATERAL (se escribe una sola vez aquí y se usa en todas las páginas)
// - Dibuja el menú dentro de <aside id="menu-lateral"></aside>
// - Abre/cierra con la hamburguesa (celular y tablet)
// - Abre y cierra los submenús (Empresas, Compras, Ventas)
// - Marca la página actual
// - Bloquea Compras y Ventas hasta que se seleccione una empresa
// =====================================================================

// Clave donde dashboard_principal guarda la empresa elegida (sessionStorage)
const CLAVE_EMPRESA_ACTIVA = "id_empresa_activa";
const PAGINA_SELECCION_EMPRESA = "dashboard_principal.html";

// requiereEmpresa: true -> la opción queda bloqueada hasta elegir una empresa
const OPCIONES_MENU = [
    {
        titulo: "Empresas",
        enlaces: [
            { texto: "Información de empresa", href: "informacion_empresa.html" },
            { texto: "Cambiar de empresa", href: "dashboard_principal.html" }
        ]
    },
    {
        titulo: "Compras",
        requiereEmpresa: true,
        enlaces: [
            { texto: "Compras", href: "../../compras/compras/compras.html" },
            { texto: "Proveedores", href: "../../compras/compras/proveedores.html" }
        ]
    },
    {
        titulo: "Ventas",
        requiereEmpresa: true,
        enlaces: [
            { texto: "Clientes", href: "clientes.html" },
            { texto: "Productos y servicios", href: "servicios_productos.html" }
        ]
    }, 
    {
        titulo: "Usuarios",
        enlaces: [
            {
                texto: "Crear usuarios",
                href: "../../usuarios/model/crear_usuarios.html"
            },
            {
                texto: "Vincular usuarios",
                href: "../../usuarios/model/vincular_usuarios.html"
            }
        ]
    }
];

// ---------- Página actual ----------
// Si una página no está en el menú (ej. los formularios de crear empresa),
// se indica en el <body data-menu="crear_empresa.html">
const paginaActual = (document.body.dataset.menu || location.pathname.split("/").pop()).toLowerCase();

// ---------- Empresa seleccionada ----------
// Al volver al listado de empresas ("Cambiar de empresa") se borra la selección,
// así hay que elegir una empresa de nuevo para entrar a Compras y Ventas
if (paginaActual === PAGINA_SELECCION_EMPRESA) {
    sessionStorage.removeItem(CLAVE_EMPRESA_ACTIVA);
}

const hayEmpresaActiva = Boolean(sessionStorage.getItem(CLAVE_EMPRESA_ACTIVA));

// ---------- Protección de páginas ----------
// Si se abre directo una página de Compras o Ventas sin empresa, se devuelve al listado
OPCIONES_MENU.forEach(function (opcion) {
    const esPaginaDeEstaOpcion = opcion.enlaces.some(function (enlace) {
        return enlace.href.toLowerCase() === paginaActual;
    });

    if (opcion.requiereEmpresa && esPaginaDeEstaOpcion && !hayEmpresaActiva) {
        location.replace(PAGINA_SELECCION_EMPRESA);
    }
});

document.addEventListener("DOMContentLoaded", function () {
    const menuLateral = document.getElementById("menu-lateral");
    const botonMenu = document.getElementById("boton-menu");
    if (!menuLateral) return;

    // ---------- 1. Dibujar el menú ----------
    const opcionesHTML = OPCIONES_MENU.map(function (opcion) {
        const bloqueada = opcion.requiereEmpresa && !hayEmpresaActiva;

        const enlacesHTML = opcion.enlaces.map(function (enlace) {
            return '<li><a href="' + enlace.href + '"><span>' + enlace.texto + '</span></a></li>';
        }).join("");

        return '<li class="opcion-menu' + (bloqueada ? ' bloqueada' : '') + '">' +
                   '<a href="#" class="enlace-principal"' +
                       (bloqueada ? ' aria-disabled="true" title="Primero selecciona una empresa"' : '') + '>' +
                       '<span>' + opcion.titulo + '</span>' +
                   '</a>' +
                   '<ul class="submenu">' + enlacesHTML + '</ul>' +
                   (bloqueada ? '<p class="aviso-menu" hidden>Primero selecciona una empresa.</p>' : '') +
               '</li>';
    }).join("");

    menuLateral.innerHTML =
        '<div id="zona-marca">' +
            '<div id="logo"><figure><img src="componentes/simbolo_micaja+.png" alt="Logo MiCaja+"></figure></div>' +
            '<div id="texto-marca"><h2>MiCaja+</h2><p>Gestión Contable</p></div>' +
        '</div>' +
        '<nav class="navegacion-principal">' +
            '<p>MENÚ PRINCIPAL</p>' +
            '<ul>' + opcionesHTML + '</ul>' +
        '</nav>';

    // ---------- 2. Submenús: abrir uno y cerrar los demás ----------
    const opciones = menuLateral.querySelectorAll("li.opcion-menu");

    window.addEventListener("empresa-activa-actualizada", function () {
        menuLateral.querySelectorAll("li.opcion-menu.bloqueada").forEach(function (opcion) {
            opcion.classList.remove("bloqueada");
            const enlace = opcion.querySelector(".enlace-principal");
            enlace.removeAttribute("aria-disabled");
            enlace.removeAttribute("title");
            const aviso = opcion.querySelector(".aviso-menu");
            if (aviso) aviso.hidden = true;
        });
    });

    opciones.forEach(function (opcion) {
        opcion.querySelector(".enlace-principal").addEventListener("click", function (evento) {
            evento.preventDefault();

            // Opción bloqueada: no se abre, solo se muestra el aviso unos segundos
            if (opcion.classList.contains("bloqueada")) {
                const aviso = opcion.querySelector(".aviso-menu");
                aviso.hidden = false;
                setTimeout(function () { aviso.hidden = true; }, 3000);
                return;
            }

            const yaEstabaAbierta = opcion.classList.contains("abierta");
            opciones.forEach(function (otra) { otra.classList.remove("abierta"); });
            if (!yaEstabaAbierta) opcion.classList.add("abierta");
        });
    });

    // ---------- 3. Marcar la página actual ----------
    menuLateral.querySelectorAll("ul.submenu a").forEach(function (enlace) {
        const destino = enlace.getAttribute("href").split("/").pop().toLowerCase();
        if (destino === paginaActual) {
            enlace.classList.add("enlace-activo");
            enlace.closest("li.opcion-menu").classList.add("opcion-activa", "abierta");
        }
    });

    // ---------- 4. Hamburguesa (solo se ve en pantallas pequeñas) ----------
    if (botonMenu) {
        botonMenu.addEventListener("click", function () {
            document.body.classList.toggle("menu-abierto");
        });

        document.addEventListener("click", function (evento) {
            if (!menuLateral.contains(evento.target) && !botonMenu.contains(evento.target)) {
                document.body.classList.remove("menu-abierto");
            }
        });
    }
});