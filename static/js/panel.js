// Panel del estado de la red: el reloj de «sin transmitir» y la lista plegable de sensores.
// HTMX reemplaza el contenido al elegir un sensor, al filtrar y cada 15 min; por eso todo se
// vuelve a preparar en cada carga.
(function () {
  "use strict";

  const CLAVE_PLEGABLE = "sarrca-panel-sensores-abierto";

  // HTMX avisa por cada elemento nuevo; el que se busca puede ser ese mismo elemento.
  function buscar(raiz, selector) {
    if (raiz.matches && raiz.matches(selector)) return raiz;
    return raiz.querySelector ? raiz.querySelector(selector) : null;
  }

  // Mismo formato que el servidor: [«12», «min»], [«3 h», «20 min»], [«2 d», «5 h»].
  function partes(segundos) {
    let minutos = Math.floor(segundos / 60);
    const dias = Math.floor(minutos / 1440);
    minutos -= dias * 1440;
    const horas = Math.floor(minutos / 60);
    minutos -= horas * 60;
    if (dias) return [dias + " d", horas + " h"];
    if (horas) return [horas + " h", minutos + " min"];
    return [String(minutos), "min"];
  }

  // El reloj cuenta desde lo que el servidor midió al armar la página, con el reloj del
  // navegador solo para el tiempo transcurrido desde entonces.
  function prepararReloj(raiz) {
    const reloj = buscar(raiz, "[data-reloj]");
    if (!reloj) return;
    const base = Number(reloj.dataset.segundos);
    const corte = Number(reloj.dataset.corte);
    const grande = reloj.querySelector("[data-reloj-grande]");
    const chica = reloj.querySelector("[data-reloj-chica]");
    const avance = reloj.querySelector("[data-reloj-avance]");
    const cargado = Date.now();
    // El anillo se llena hacia el corte: verde hasta la mitad, ámbar después, rojizo al pasarlo.
    function pintar() {
      const segundos = base + (Date.now() - cargado) / 1000;
      const [texto, complemento] = partes(segundos);
      grande.textContent = texto;
      chica.textContent = complemento;
      const fraccion = segundos / corte;
      avance.style.strokeDashoffset = String(100 - Math.min(100, Math.round(100 * fraccion)));
      reloj.classList.toggle("reloj-normal", fraccion < 0.5);
      reloj.classList.toggle("reloj-cerca", fraccion >= 0.5 && fraccion < 1);
      reloj.classList.toggle("reloj-pasado", fraccion >= 1);
    }
    pintar();
    reloj._intervalo = setInterval(function () {
      if (!document.body.contains(reloj)) {
        clearInterval(reloj._intervalo);
        return;
      }
      pintar();
    }, 15000);
  }

  function prepararPlegable(raiz) {
    const plegable = buscar(raiz, "[data-plegable]");
    if (!plegable) return;
    try {
      plegable.open = sessionStorage.getItem(CLAVE_PLEGABLE) === "1";
    } catch (error) {
      plegable.open = false;
    }
    plegable.addEventListener("toggle", function () {
      try {
        sessionStorage.setItem(CLAVE_PLEGABLE, plegable.open ? "1" : "0");
      } catch (error) {
        // Sin almacenamiento, la lista solo se pliega de nuevo al actualizarse.
      }
    });
  }

  htmx.onLoad(function (raiz) {
    prepararReloj(raiz);
    prepararPlegable(raiz);
  });
})();
