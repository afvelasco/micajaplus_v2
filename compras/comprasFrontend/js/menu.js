(function () {
    "use strict";

    document.addEventListener("DOMContentLoaded", function () {
        const menuLateral = document.getElementById("menu-lateral");
        if (!menuLateral) return;

        const opciones = menuLateral.querySelectorAll("li.opcion-menu");
        opciones.forEach(function (opcion) {
            const enlace = opcion.querySelector(".enlace-principal");
            if (!enlace) return;

            enlace.addEventListener("click", function (evento) {
                evento.preventDefault();
                const estabaAbierta = opcion.classList.contains("abierta");
                opciones.forEach(function (otra) {
                    otra.classList.remove("abierta");
                    const otroEnlace = otra.querySelector(".enlace-principal");
                    if (otroEnlace) otroEnlace.setAttribute("aria-expanded", "false");
                });
                if (!estabaAbierta) {
                    opcion.classList.add("abierta");
                    enlace.setAttribute("aria-expanded", "true");
                }
            });
        });
    });
})();
