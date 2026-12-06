(function () {
    "use strict";

    // Rutas de API servidas por el reverse proxy.
    window.MI_CAJA_API_BASES = Object.freeze({
        agw: "/agw",
        clientes: "/api/v1/clientes",
        catalogo: "/api/v1/catalogo",
        ventas: "/api/v1/ventas",
        reportes: "/api/v1/reportes"
    });

    // Desactivar para exigir una sesión y una empresa seleccionada.
    window.MI_CAJA_API_PREVIEW = false;
}());
