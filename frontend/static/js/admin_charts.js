/**
 * Retriva admin dashboard charts — tiny wrapper around Chart.js so each
 * template can render charts by dropping a <canvas data-labels data-values>
 * and one line of JS.
 *
 * Reads labels/values from the canvas's `data-labels` / `data-values` attrs
 * (which the Jinja template populates as JSON). No external state.
 */
(function () {
  const PALETTE = [
    "#7c3aed", // brand violet
    "#4f46e5", // indigo
    "#a78bfa",
    "#22d3ee",
    "#f97316",
    "#facc15",
    "#34d399",
    "#fb7185",
  ];

  function readJSON(el, attr) {
    try {
      return JSON.parse(el.dataset[attr] || "[]");
    } catch (e) {
      console.warn("chart attr parse failed", attr, e);
      return [];
    }
  }

  function applyTheme() {
    const dark = document.documentElement.classList.contains("dark");
    return {
      grid:  dark ? "rgba(255,255,255,0.08)" : "rgba(30,27,75,0.07)",
      text:  dark ? "#c4b8e8" : "#4c4570",
      faint: dark ? "#6e6494" : "#8b87a8",
    };
  }

  function defaults() {
    const t = applyTheme();
    return {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: t.text, font: { family: "Inter, sans-serif", size: 11 } } },
        tooltip: { backgroundColor: "#1e1b4b", titleColor: "#fff", bodyColor: "#fff", padding: 10, cornerRadius: 8 },
      },
      scales: {
        x: { ticks: { color: t.faint, font: { size: 10 } }, grid: { color: t.grid, drawBorder: false } },
        y: { ticks: { color: t.faint, font: { size: 10 } }, grid: { color: t.grid, drawBorder: false }, beginAtZero: true },
      },
    };
  }

  function lineChart(canvasId, opts = {}) {
    const el = document.getElementById(canvasId);
    if (!el || !window.Chart) return null;
    const labels = readJSON(el, "labels");
    const values = readJSON(el, "values");
    if (!labels.length) {
      el.replaceWith(makeEmpty(el));
      return null;
    }
    const ctx = el.getContext("2d");
    const color = opts.color || PALETTE[0];

    // Subtle vertical gradient for the fill.
    let bg = "rgba(124,58,237,0.18)";
    if (opts.fill) {
      const g = ctx.createLinearGradient(0, 0, 0, 220);
      g.addColorStop(0, color + "55");
      g.addColorStop(1, color + "00");
      bg = g;
    }

    const cfg = {
      type: "line",
      data: {
        labels,
        datasets: [{
          label: opts.label || "",
          data: values,
          fill: !!opts.fill,
          borderColor: color,
          backgroundColor: bg,
          borderWidth: 2.5,
          pointRadius: 0,
          pointHoverRadius: 4,
          pointHoverBackgroundColor: color,
          tension: 0.35,
        }],
      },
      options: Object.assign(defaults(), {
        plugins: Object.assign(defaults().plugins, {
          legend: { display: false },
          tooltip: Object.assign(defaults().plugins.tooltip, {
            callbacks: opts.valuePrefix
              ? { label: (ctx) => " " + opts.valuePrefix + Number(ctx.parsed.y).toLocaleString() }
              : undefined,
          }),
        }),
      }),
    };
    return new Chart(ctx, cfg);
  }

  function barChart(canvasId, opts = {}) {
    const el = document.getElementById(canvasId);
    if (!el || !window.Chart) return null;
    const labels = readJSON(el, "labels");
    const values = readJSON(el, "values");
    if (!labels.length) {
      el.replaceWith(makeEmpty(el));
      return null;
    }
    const colors = labels.map((_, i) => PALETTE[i % PALETTE.length]);
    const opt = defaults();
    if (opts.horizontal) {
      opt.indexAxis = "y";
    }
    return new Chart(el.getContext("2d"), {
      type: "bar",
      data: {
        labels,
        datasets: [{
          data: values,
          backgroundColor: colors,
          borderRadius: 6,
          borderSkipped: false,
          maxBarThickness: 22,
        }],
      },
      options: Object.assign(opt, {
        plugins: Object.assign(opt.plugins, { legend: { display: false } }),
      }),
    });
  }

  function doughnutChart(canvasId) {
    const el = document.getElementById(canvasId);
    if (!el || !window.Chart) return null;
    const labels = readJSON(el, "labels");
    const values = readJSON(el, "values");
    if (!labels.length) {
      el.replaceWith(makeEmpty(el));
      return null;
    }
    const colors = labels.map((_, i) => PALETTE[i % PALETTE.length]);
    const t = applyTheme();
    return new Chart(el.getContext("2d"), {
      type: "doughnut",
      data: {
        labels,
        datasets: [{ data: values, backgroundColor: colors, borderWidth: 0, hoverOffset: 6 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              color: t.text,
              font: { family: "Inter, sans-serif", size: 11 },
              boxWidth: 10,
              boxHeight: 10,
              padding: 12,
              usePointStyle: true,
              pointStyle: "circle",
            },
          },
          tooltip: { backgroundColor: "#1e1b4b", titleColor: "#fff", bodyColor: "#fff", padding: 10, cornerRadius: 8 },
        },
      },
    });
  }

  function makeEmpty(canvas) {
    const div = document.createElement("div");
    div.className = "muted";
    div.style.cssText = "padding:2rem;text-align:center;font-size:0.85rem";
    div.textContent = "No data yet.";
    return div;
  }

  window.RetrivaCharts = { lineChart, barChart, doughnutChart };
})();
