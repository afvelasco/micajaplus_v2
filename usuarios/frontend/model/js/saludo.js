const hora = new Date().getHours();
const elementoSaludo = document.getElementById("saludo"); 

if (hora >= 6 && hora <12 ) {
    elementoSaludo.textContent = "Buenos días";
} else if (hora >= 12 && hora < 19) {
    elementoSaludo.textContent = "Buenas tardes";
} else {
    elementoSaludo.textContent = "Buenas noches";
}