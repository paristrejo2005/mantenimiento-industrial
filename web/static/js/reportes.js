// Gráficas de la pantalla Reportes (Chart.js).
// Flask manda los datos ya listos en <script id="datos-graficas">; aquí solo se dibujan.
// Las gráficas son fijas: sin animación y sin reaccionar al mouse.
const datos = JSON.parse(document.getElementById("datos-graficas").textContent);
const MORADO = "#ad46ff";

Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
Chart.defaults.color = "#4a5565";
Chart.defaults.borderColor = "#e5e7eb";
Chart.defaults.animation = false;
Chart.defaults.events = [];
Chart.defaults.plugins.tooltip.enabled = false;

// Porcentajes enteros que siempre suman 100
function porcentajes(valores) {
    const total = valores.reduce((a, b) => a + b, 0);
    if (total === 0) return valores.map(() => 0);
    const exactos = valores.map(v => v * 100 / total);
    const enteros = exactos.map(Math.floor);
    let faltan = 100 - enteros.reduce((a, b) => a + b, 0);
    const orden = exactos.map((x, i) => i).sort((a, b) => (exactos[b] - enteros[b]) - (exactos[a] - enteros[a]));
    for (let k = 0; k < faltan; k++) enteros[orden[k]]++;
    return enteros;
}

// Escribe el porcentaje sobre cada rebanada del pastel
const textoPorcentaje = {
    id: "textoPorcentaje",
    afterDatasetsDraw(chart) {
        const ctx = chart.ctx;
        const pct = porcentajes(chart.data.datasets[0].data);
        ctx.save();
        ctx.font = "bold 13px " + Chart.defaults.font.family;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        chart.getDatasetMeta(0).data.forEach((rebanada, i) => {
            if (pct[i] < 4) return;
            const p = rebanada.tooltipPosition();
            const texto = pct[i] + "%";
            const ancho = ctx.measureText(texto).width + 10;
            ctx.fillStyle = "rgba(255,255,255,0.9)";
            ctx.beginPath();
            if (ctx.roundRect) ctx.roundRect(p.x - ancho / 2, p.y - 10, ancho, 20, 6);
            else ctx.rect(p.x - ancho / 2, p.y - 10, ancho, 20);
            ctx.fill();
            ctx.fillStyle = "#1e2939";
            ctx.fillText(texto, p.x, p.y);
        });
        ctx.restore();
    }
};

// Pastel: fallas por área
const pastel = document.getElementById("g-areas");
if (pastel) {
    const pct = porcentajes(datos.areas.valores);
    new Chart(pastel, {
        type: "pie",
        data: {
            labels: datos.areas.etiquetas.map((e, i) => e + ": " + datos.areas.valores[i] + " (" + pct[i] + "%)"),
            datasets: [{ data: datos.areas.valores, backgroundColor: datos.areas.colores, borderColor: "#fff", borderWidth: 2 }]
        },
        options: {
            animation: false,
            maintainAspectRatio: false,
            plugins: { legend: { position: "right" } }
        },
        plugins: [textoPorcentaje]
    });
}

// Líneas: se usa para las otras tres gráficas
function lineas(id, etiquetas, series) {
    const lienzo = document.getElementById(id);
    if (!lienzo) return;
    new Chart(lienzo, {
        type: "line",
        data: {
            labels: etiquetas,
            datasets: series.map(s => ({
                label: s.nombre, data: s.valores, borderColor: s.color, backgroundColor: s.color,
                borderWidth: 2, pointRadius: 4
            }))
        },
        options: {
            animation: false,
            maintainAspectRatio: false,
            plugins: { legend: { display: series.length > 1, position: "bottom" } },
            scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { grid: { display: false } } }
        }
    });
}

lineas("g-meses", datos.meses.etiquetas, [{ nombre: "Órdenes cerradas", valores: datos.meses.valores, color: MORADO }]);
lineas("g-ranking", datos.ranking.etiquetas, [{ nombre: "Fallas", valores: datos.ranking.valores, color: MORADO }]);
lineas("g-recurrentes", datos.recurrentes.etiquetas,
       [{ nombre: "Veces", valores: datos.recurrentes.valores, color: MORADO }]);
