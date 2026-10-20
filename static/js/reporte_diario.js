// Reporte diario: al elegir la fila de un sensor se abre su día debajo de la tabla (HTMX).
// La fila elegida queda marcada; al elegirla otra vez, el detalle se cierra.
(function () {
  "use strict";

  function filas() {
    return document.querySelectorAll(".fila-sensor");
  }

  function marcar(fila) {
    filas().forEach(function (otra) {
      otra.classList.toggle("fila-elegida", otra === fila);
      otra.setAttribute("aria-expanded", String(otra === fila));
    });
  }

  document.addEventListener("htmx:beforeRequest", function (evento) {
    const fila = evento.detail.elt;
    if (!fila.classList || !fila.classList.contains("fila-sensor")) {
      return;
    }
    if (fila.classList.contains("fila-elegida")) {
      evento.preventDefault();
      document.getElementById("detalle-sensor").innerHTML = "";
      marcar(null);
    }
  });

  document.addEventListener("htmx:afterRequest", function (evento) {
    const fila = evento.detail.elt;
    if (fila.classList && fila.classList.contains("fila-sensor") && evento.detail.successful) {
      marcar(fila);
    }
  });
})();
