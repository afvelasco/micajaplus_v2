const historial = document.getElementById("historial_compras");
const detalle = document.getElementById("detalle_compra");
const filtros = document.getElementById("filtros_busqueda");
const agregarCompras = document.getElementById("agg_compras");
const nuevaCompra = document.getElementById("nueva_compra");

const listaCompras = document.getElementById("lista_compras");

// Mostrar detalle de la compra
listaCompras.addEventListener("click", (evento) => {

    const boton = evento.target.closest(".btn_detalle_compra");

    if (!boton) return;

    const tarjeta = boton.closest(".tarjeta_compra");

    document.getElementById("detalle_nombre_proveedor").textContent =
        tarjeta.querySelector(".nombre_proveedor").textContent.trim();

    document.getElementById("detalle_numero_factura").textContent =
        tarjeta.querySelector(".id_compra").textContent;

    document.getElementById("detalle_forma_pago").textContent =
        tarjeta.querySelector(".forma_pago").textContent;

    document.getElementById("detalle_fecha_emision").textContent =
        tarjeta.querySelector(".fecha_compra").textContent;

    document.getElementById("detalle_total_compra").textContent =
        tarjeta.querySelector(".total_compra").textContent;

    // Ocultar historial
    historial.hidden = true;
    filtros.hidden = true;
    agregarCompras.hidden = true;
    nuevaCompra.hidden = true;

    // Mostrar detalle
    detalle.hidden = false;

    window.scrollTo(0, 0);
});

// Volver al historial
document.getElementById("volver_historial_compra")
    .addEventListener("click", (evento) => {

        evento.preventDefault();

        detalle.hidden = true;
        historial.hidden = false;
        filtros.hidden = false;
        agregarCompras.hidden = false;

        window.scrollTo(0, 0);
    });