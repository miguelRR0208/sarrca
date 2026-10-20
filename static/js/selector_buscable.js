// Convierte cada <select data-buscable> en un campo donde se puede escribir para filtrar la lista.
// El <select> original se queda oculto y es el que se envía, así el formulario no cambia.
(function () {
  "use strict";

  const ALTO_LISTA = 260;

  function sinAcentos(texto) {
    return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  }

  function opcionesDe(select) {
    const opciones = [];
    for (const hijo of select.children) {
      if (hijo.tagName === "OPTGROUP") {
        for (const opcion of hijo.children) {
          opciones.push({ valor: opcion.value, texto: opcion.textContent, grupo: hijo.label });
        }
      } else if (hijo.value !== "") {
        opciones.push({ valor: hijo.value, texto: hijo.textContent, grupo: null });
      }
    }
    return opciones;
  }

  function preparar(select) {
    const opciones = opcionesDe(select);
    const vacia = select.querySelector('option[value=""]');
    const idLista = select.id + "-lista";

    const caja = document.createElement("div");
    caja.className = "buscable";
    const entrada = document.createElement("input");
    entrada.type = "text";
    entrada.autocomplete = "off";
    entrada.placeholder = vacia ? vacia.textContent : "";
    entrada.setAttribute("role", "combobox");
    entrada.setAttribute("aria-controls", idLista);
    entrada.setAttribute("aria-expanded", "false");
    entrada.setAttribute("aria-autocomplete", "list");
    const flecha = document.createElement("button");
    flecha.type = "button";
    flecha.className = "buscable-flecha";
    flecha.tabIndex = -1;
    flecha.setAttribute("aria-label", "Mostrar la lista");
    flecha.innerHTML =
      '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 5l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    const lista = document.createElement("ul");
    lista.className = "buscable-lista";
    lista.id = idLista;
    lista.setAttribute("role", "listbox");
    lista.hidden = true;

    // La etiqueta del campo apunta ahora a la entrada de texto.
    const etiqueta = document.querySelector('label[for="' + select.id + '"]');
    if (etiqueta) {
      entrada.id = select.id + "-buscar";
      etiqueta.htmlFor = entrada.id;
    }
    select.hidden = true;
    select.tabIndex = -1;
    select.after(caja);
    caja.append(entrada, flecha, lista);

    let visibles = [];
    let activa = -1;

    function textoElegido() {
      const elegida = opciones.find((o) => o.valor === select.value);
      return elegida ? elegida.texto : "";
    }

    function pintar(filtro) {
      const buscado = sinAcentos(filtro || "");
      visibles = opciones.filter((o) => sinAcentos(o.texto).includes(buscado));
      lista.innerHTML = "";
      let grupo = null;
      visibles.forEach((opcion, i) => {
        if (opcion.grupo && opcion.grupo !== grupo) {
          grupo = opcion.grupo;
          const titulo = document.createElement("li");
          titulo.className = "buscable-grupo";
          titulo.setAttribute("role", "presentation");
          titulo.textContent = grupo;
          lista.append(titulo);
        }
        const fila = document.createElement("li");
        fila.className = "buscable-opcion";
        fila.id = idLista + "-" + i;
        fila.setAttribute("role", "option");
        fila.setAttribute("aria-selected", String(opcion.valor === select.value));
        fila.textContent = opcion.texto;
        fila.addEventListener("mousedown", (evento) => {
          evento.preventDefault();
          elegir(i);
        });
        lista.append(fila);
      });
      if (!visibles.length) {
        const nada = document.createElement("li");
        nada.className = "buscable-vacio";
        nada.textContent = "Sin coincidencias";
        lista.append(nada);
      }
      marcar(visibles.length ? 0 : -1);
    }

    function marcar(i) {
      lista.querySelectorAll(".buscable-activa").forEach((el) => el.classList.remove("buscable-activa"));
      activa = i;
      if (i < 0) {
        entrada.removeAttribute("aria-activedescendant");
        return;
      }
      const fila = document.getElementById(idLista + "-" + i);
      fila.classList.add("buscable-activa");
      entrada.setAttribute("aria-activedescendant", fila.id);
      fila.scrollIntoView({ block: "nearest" });
    }

    // Se abre hacia abajo; hacia arriba solo si abajo no cabe y arriba hay más espacio.
    function ubicar() {
      const rect = caja.getBoundingClientRect();
      const abajo = window.innerHeight - rect.bottom;
      const arriba = rect.top;
      caja.classList.toggle("buscable-arriba", abajo < ALTO_LISTA && arriba > abajo);
    }

    function abrir(filtro) {
      pintar(filtro);
      ubicar();
      lista.hidden = false;
      entrada.setAttribute("aria-expanded", "true");
    }

    function cerrar() {
      lista.hidden = true;
      entrada.setAttribute("aria-expanded", "false");
      entrada.value = textoElegido();
    }

    function elegir(i) {
      const opcion = visibles[i];
      if (!opcion) return;
      select.value = opcion.valor;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      cerrar();
    }

    entrada.value = textoElegido();

    entrada.addEventListener("input", () => abrir(entrada.value));
    entrada.addEventListener("focus", () => entrada.select());
    entrada.addEventListener("blur", cerrar);
    entrada.addEventListener("keydown", (evento) => {
      if (evento.key === "ArrowDown") {
        evento.preventDefault();
        if (lista.hidden) abrir("");
        else if (activa < visibles.length - 1) marcar(activa + 1);
      } else if (evento.key === "ArrowUp") {
        evento.preventDefault();
        if (activa > 0) marcar(activa - 1);
      } else if (evento.key === "Enter" && !lista.hidden) {
        evento.preventDefault();
        elegir(activa);
      } else if (evento.key === "Escape" && !lista.hidden) {
        evento.preventDefault();
        cerrar();
      }
    });
    flecha.addEventListener("mousedown", (evento) => {
      evento.preventDefault();
      if (lista.hidden) {
        entrada.focus();
        abrir("");
      } else {
        cerrar();
      }
    });
  }

  document.querySelectorAll("select[data-buscable]").forEach(preparar);
})();
