/**
 * Nova Desk admin dashboard charts — tiny wrapper around Chart.js so each
 * template can render charts by dropping a <canvas data-labels data-values>
 * inside a fixed-height parent (e.g. a `.chart-box` div) and one line of JS.
 *
 * Reads labels/values from the canvas's `data-labels` / `data-values` attrs
 * (which the Jinja template populates as JSON). No external state.
 *
 * If the canvas is NOT wrapped in a sized parent we fall back to its own
 * height attribute and turn off responsive mode, so the chart still renders.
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

  // If the canvas's parent has no measurable height we can't use
  // responsive mode (Chart.js would resize to 0). Detect that and fall back.
  function sizingFor(el) {
    const parent = el.parentElement;
    const parentH = parent ? parent.clientHeight : 0;
    const inSizedBox = parentH > 20;
    if (inSizedBox) {
      return { responsive: true, maintainAspectRatio: false };
    }
    // Use the canvas's own height attribute (default 220).
    const fallbackH = parseInt(el.getAttribute("height"), 10) || 220;
    el.style.height = fallbackH + "px";
    el.style.width  = "100%";
    return { responsive: false, maintainAspectRatio: false };
  }

  function defaults(el, withScales = true) {
    const t = applyTheme();
    const cfg = Object.assign({
      plugins: {
        legend: { labels: { color: t.text, font: { family: "Inter, sans-serif", size: 11 } } },
        tooltip: {
          backgroundColor: "#1e1b4b", titleColor: "#fff", bodyColor: "#fff",
          padding: 10, cornerRadius: 8,
        },
      },
    }, sizingFor(el));
    if (withScales) {
      cfg.scales = {
        x: { ticks: { color: t.faint, font: { size: 10 } }, grid: { color: t.grid, drawBorder: false } },
        y: { ticks: { color: t.faint, font: { size: 10 } }, grid: { color: t.grid, drawBorder: false }, beginAtZero: true },
      };
    }
    return cfg;
  }

  function emptyMessage(canvas) {
    const div = document.createElement("div");
    div.className = "muted";
    div.style.cssText = "padding:1.5rem;text-align:center;font-size:0.85rem";
    div.textContent = "No data yet.";
    if (canvas.parentElement) {
      canvas.parentElement.appendChild(div);
      canvas.style.display = "none";
    } else {
      canvas.replaceWith(div);
    }
  }

  function ensureChartLib() {
    if (typeof window.Chart === "undefined") {
      console.error("Chart.js failed to load — global Chart is undefined.");
      return false;
    }
    return true;
  }

  function lineChart(canvasId, opts = {}) {
    const el = document.getElementById(canvasId);
    if (!el || !ensureChartLib()) return null;
    const labels = readJSON(el, "labels");
    const values = readJSON(el, "values");
    if (!labels.length) {
      emptyMessage(el);
      return null;
    }
    const ctx = el.getContext("2d");
    const color = opts.color || PALETTE[0];

    let bg = color + "33";
    if (opts.fill) {
      const g = ctx.createLinearGradient(0, 0, 0, 220);
      g.addColorStop(0, color + "55");
      g.addColorStop(1, color + "00");
      bg = g;
    }

    const base = defaults(el, true);
    base.plugins.legend = { display: false };
    if (opts.valuePrefix) {
      base.plugins.tooltip.callbacks = {
        label: (ctx) => " " + opts.valuePrefix + Number(ctx.parsed.y).toLocaleString(),
      };
    }

    return new window.Chart(ctx, {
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
      options: base,
    });
  }

  function barChart(canvasId, opts = {}) {
    const el = document.getElementById(canvasId);
    if (!el || !ensureChartLib()) return null;
    const labels = readJSON(el, "labels");
    const values = readJSON(el, "values");
    if (!labels.length) {
      emptyMessage(el);
      return null;
    }
    const colors = labels.map((_, i) => PALETTE[i % PALETTE.length]);

    const base = defaults(el, true);
    base.plugins.legend = { display: false };
    if (opts.horizontal) {
      base.indexAxis = "y";
    }

    return new window.Chart(el.getContext("2d"), {
      type: "bar",
      data: {
        labels,
        datasets: [{
          data: values,
          backgroundColor: colors,
          borderRadius: 6,
          borderSkipped: false,
          maxBarThickness: 24,
        }],
      },
      options: base,
    });
  }

  function doughnutChart(canvasId) {
    const el = document.getElementById(canvasId);
    if (!el || !ensureChartLib()) return null;
    const labels = readJSON(el, "labels");
    const values = readJSON(el, "values");
    if (!labels.length) {
      emptyMessage(el);
      return null;
    }
    const colors = labels.map((_, i) => PALETTE[i % PALETTE.length]);
    const t = applyTheme();

    const base = defaults(el, false);
    base.cutout = "62%";
    base.plugins.legend = {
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
    };

    return new window.Chart(el.getContext("2d"), {
      type: "doughnut",
      data: {
        labels,
        datasets: [{ data: values, backgroundColor: colors, borderWidth: 0, hoverOffset: 6 }],
      },
      options: base,
    });
  }

  // Re-draw on theme toggle so colors stay readable.
  window.addEventListener("nova:theme-changed", () => {
    // Caller can re-init by reloading the page; we only update color tokens here.
  });

  window.NovaCharts = { lineChart, barChart, doughnutChart };
  // Backwards-compat alias for older templates still referencing RetrivaCharts.
  window.RetrivaCharts = window.NovaCharts;
})();
