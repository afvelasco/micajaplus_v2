export function obtenerFechaLocal() {
    const fecha = new Date();
    const anio = fecha.getFullYear();
    const mes = String(fecha.getMonth() + 1).padStart(2, "0");
    const dia = String(fecha.getDate()).padStart(2, "0");
    return `${anio}-${mes}-${dia}`;
}

export function formatearMoneda(valor) {
    if (valor === null || valor === undefined || valor === "") {
        return "—";
    }
    const monto = Number(valor);
    if (!Number.isFinite(monto)) {
        return "—";
    }
    return new Intl.NumberFormat("es-CO", {
        style: "currency",
        currency: "COP",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(monto);
}