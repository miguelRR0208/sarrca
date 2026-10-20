// Dibuja las gráficas de cada lámina del reporte diario (y de las láminas del mensual, que llegan
// después con HTMX). Cada lámina dice en `data-lamina` el id del <script type="application/json">
// con sus series. El eje horizontal va en minutos desde las 00:00 del día, para no depender de
// la zona horaria del navegador.
(function () {
  "use strict";

  const COLORES = ["#0E5F58", "#B4651B", "#3D5A99", "#8E3B73", "#5B7A2A", "#8C3B2E", "#55615C"];
  const MINUTOS_DEL_DIA = 24 * 60;

  function minutosDesdeMedianoche(iso) {
    // "2026-09-26T12:18:11" -> 738.18
    const [h, m, s] = iso.slice(11, 19).split(":").map(Number);
    return h * 60 + m + s / 60;
  }

  function horaLegible(minutos) {
    const h = Math.floor(minutos / 60);
    const m = Math.floor(minutos % 60);
    return String(h).padStart(2, "0") + ":" + String(m).padStart(2, "0");
  }

  function dibujar(lamina, grafica) {
    const lienzo = lamina.querySelector('canvas[data-variable="' + grafica.variable + '"]');
    if (!lienzo) {
      return;
    }
    const conjuntos = grafica.series.map(function (serie, i) {
      return {
        label: serie.sensor,
        data: serie.puntos.map(function (punto) {
          return { x: minutosDesdeMedianoche(punto[0]), y: punto[1] };
        }),
        borderColor: serie.color || COLORES[i % COLORES.length],
        backgroundColor: serie.color || COLORES[i % COLORES.length],
        borderWidth: 2,
        pointRadius: 1.5,
        spanGaps: false,
      };
    });

    new Chart(lienzo, {
      type: "line",
      data: { datasets: conjuntos },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        parsing: false,
        interaction: { mode: "nearest", intersect: false },
        plugins: {
          // Siempre visible: dice de qué color va cada sensor, aunque sea uno solo.
          legend: {
            display: conjuntos.length > 0,
            position: "bottom",
            labels: { boxWidth: 14, boxHeight: 14, font: { weight: "600" } },
          },
          tooltip: {
            callbacks: {
              title: function (elementos) {
                return elementos.length ? horaLegible(elementos[0].parsed.x) : "";
              },
              label: function (elemento) {
                return elemento.dataset.label + ": " + elemento.parsed.y + " " + grafica.unidad;
              },
            },
          },
        },
        scales: {
          x: {
            type: "linear",
            min: 0,
            max: MINUTOS_DEL_DIA,
            ticks: {
              stepSize: 180,
              callback: function (valor) {
                return horaLegible(valor).slice(0, 2);
              },
            },
          },
          y: {
            beginAtZero: true,
            title: { display: true, text: grafica.unidad },
          },
        },
      },
    });
  }

  // Gráficas de barras del detalle de un sensor: el promedio de cada hora, con el límite de
  // 24 h punteado (referencia) y el promedio de 24 h como línea continua. Las barras por encima
  // del límite van en otro color.
  const COLOR_BARRA = "#2a9d84";
  const COLOR_SOBRE_LIMITE = "#b4461f";
  const COLOR_LIMITE = "#b4461f";
  const COLOR_PROMEDIO = "#10302d";

  function lineaConstante(etiqueta, valor, color, punteada) {
    return {
      type: "line",
      label: etiqueta,
      data: new Array(24).fill(valor),
      borderColor: color,
      backgroundColor: color,
      borderWidth: 2,
      borderDash: punteada ? [6, 4] : [],
      pointRadius: 0,
      order: 0,
    };
  }

  function dibujarBarrasDe(contenedor, grafica) {
    const lienzo = contenedor.querySelector('canvas[data-variable="' + grafica.variable + '"]');
    if (!lienzo) {
      return;
    }
    const colores = grafica.horas.map(function (valor) {
      return grafica.limite !== null && valor !== null && valor > grafica.limite
        ? COLOR_SOBRE_LIMITE
        : COLOR_BARRA;
    });
    const conjuntos = [
      {
        type: "bar",
        label: grafica.etiqueta + " por hora",
        data: grafica.horas,
        backgroundColor: colores,
        borderRadius: 2,
        order: 1,
      },
    ];
    if (grafica.limite !== null) {
      conjuntos.push(lineaConstante("Límite 24 h · " + grafica.limite + " " + grafica.unidad, grafica.limite, COLOR_LIMITE, true));
    }
    if (grafica.promedio !== null) {
      conjuntos.push(lineaConstante("Promedio de 24 h · " + grafica.promedio + " " + grafica.unidad, grafica.promedio, COLOR_PROMEDIO, false));
    }
    new Chart(lienzo, {
      data: {
        labels: grafica.horas.map(function (_v, h) {
          return String(h).padStart(2, "0");
        }),
        datasets: conjuntos,
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              boxWidth: 14,
              boxHeight: 14,
              // La serie de barras se explica con sus dos colores: normal y por encima del límite.
              generateLabels: function (chart) {
                const etiquetas = Chart.defaults.plugins.legend.labels.generateLabels(chart);
                const resultado = [];
                etiquetas.forEach(function (etiqueta) {
                  if (chart.data.datasets[etiqueta.datasetIndex].type !== "bar") {
                    resultado.push(etiqueta);
                    return;
                  }
                  resultado.push(Object.assign({}, etiqueta, { text: "Promedio de la hora", fillStyle: COLOR_BARRA, strokeStyle: COLOR_BARRA }));
                  if (grafica.limite !== null) {
                    resultado.push(Object.assign({}, etiqueta, { text: "Por encima del límite", fillStyle: COLOR_SOBRE_LIMITE, strokeStyle: COLOR_SOBRE_LIMITE }));
                  }
                });
                return resultado;
              },
            },
          },
          tooltip: {
            filter: function (elemento) {
              return elemento.dataset.type === "bar";
            },
            callbacks: {
              title: function (elementos) {
                return elementos.length ? elementos[0].label + ":00" : "";
              },
              label: function (elemento) {
                return grafica.etiqueta + ": " + elemento.parsed.y + " " + grafica.unidad;
              },
            },
          },
        },
        scales: {
          x: { grid: { display: false } },
          y: { beginAtZero: true, title: { display: true, text: grafica.unidad } },
        },
      },
    });
  }

  function dibujarBarras(raiz) {
    if (typeof Chart === "undefined") {
      return;
    }
    raiz.querySelectorAll("[data-barras]:not([data-dibujada])").forEach(function (contenedor) {
      const fuente = contenedor.querySelector('script[type="application/json"]');
      if (!fuente) {
        return;
      }
      contenedor.dataset.dibujada = "1";
      JSON.parse(fuente.textContent).forEach(function (grafica) {
        dibujarBarrasDe(contenedor, grafica);
      });
    });
  }

  function dibujarLaminas(raiz) {
    if (typeof Chart === "undefined") {
      return;
    }
    raiz.querySelectorAll("[data-lamina]:not([data-dibujada])").forEach(function (lamina) {
      const fuente = document.getElementById(lamina.dataset.lamina);
      if (!fuente) {
        return;
      }
      lamina.dataset.dibujada = "1";
      JSON.parse(fuente.textContent).forEach(function (grafica) {
        dibujar(lamina, grafica);
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    dibujarLaminas(document);
    dibujarBarras(document);
  });
  // Una lámina que llega con HTMX reemplaza a su marcador, así que se busca en todo el documento.
  document.addEventListener("htmx:afterSettle", function () {
    dibujarLaminas(document);
    dibujarBarras(document);
  });
})();
