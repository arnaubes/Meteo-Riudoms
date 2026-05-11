/**
 * charts.js — Gráfica principal con Chart.js
 * Claude Code (Fase 4): implementar todo el módulo.
 *
 * Spec completa en CLAUDE.md → FASE 4
 */

import { getLastNDates, loadDailyRange } from './app.js';

// ─── Estado del módulo ────────────────────────────────────────────────────
let chart = null;
let currentVar = 'temp';
let currentPeriod = '24h';

// Paleta de colores por variable
const VAR_COLORS = {
  temp:     '#fb923c',
  temp_max: '#ef4444',
  temp_min: '#60a5fa',
  hum:      '#818cf8',
  pressure: '#a3e635',
  rain:     '#38bdf8',
  wind:     '#facc15',
  solar:    '#fde68a',
};

// ─── Inicialización ───────────────────────────────────────────────────────

export async function initCharts() {
  const canvas = document.getElementById('main-chart');
  if (!canvas) return;

  // Crear chart base (vacío, se llena con loadChartData)
  chart = new Chart(canvas, {
    type: 'line',
    data: { labels: [], datasets: [] },
    options: getChartOptions(),
  });

  // Conectar selectores de variable
  document.querySelectorAll('#var-selector .ctrl-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#var-selector .ctrl-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentVar = btn.dataset.var;
      loadChartData();
    });
  });

  // Conectar selectores de período
  document.querySelectorAll('#period-selector .ctrl-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#period-selector .ctrl-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentPeriod = btn.dataset.period;
      loadChartData();
    });
  });

  // Botón de exportación PNG
  document.getElementById('chart-export')?.addEventListener('click', exportChartPng);

  // Carga inicial
  await loadChartData();
}

// ─── Carga de datos según el período ─────────────────────────────────────

export async function loadChartData() {
  showLoading(true);

  try {
    const { labels, datasets } = await buildChartDatasets(currentVar, currentPeriod);

    chart.data.labels = labels;
    chart.data.datasets = datasets;
    chart.update('none'); // Sin animación para actualizaciones de datos
  } catch (err) {
    console.error('[CHART] Error al cargar datos:', err.message);
  } finally {
    showLoading(false);
  }
}

// ─── Construcción de datasets ─────────────────────────────────────────────

async function buildChartDatasets(varName, period) {
  // TODO Fase 4: implementar por completo.
  // Para períodos cortos (24h, 48h): leer data/today.json o archivos intradiarios
  // Para períodos largos (7d, 30d, 2m, 6m, 1y): leer N archivos daily/ en paralelo

  const days = periodToDays(period);
  const dates = getLastNDates(days);
  const dailyData = await loadDailyRange(dates);

  // Filtrar nulls (días sin datos)
  const validData = dailyData.filter(Boolean);

  const labels = validData.map(d => formatDateLabel(d.date, period));
  const data = validData.map(d => getFieldValue(d, varName));

  const color = VAR_COLORS[varName] || '#94a3b8';
  const isBar = varName === 'rain';

  const dataset = {
    label: getVarLabel(varName),
    data,
    borderColor: color,
    backgroundColor: isBar ? color + '80' : color + '20',
    borderWidth: isBar ? 0 : 2,
    pointRadius: days <= 7 ? 3 : 0,
    pointHoverRadius: 5,
    fill: !isBar,
    tension: 0.3,
    type: isBar ? 'bar' : 'line',
  };

  return { labels, datasets: [dataset] };
}

// ─── Helpers ──────────────────────────────────────────────────────────────

function periodToDays(period) {
  const map = { '6h': 0, '24h': 1, '48h': 2, '7d': 7, '30d': 30, '2m': 60, '6m': 180, '1y': 365 };
  return map[period] || 30;
}

function getFieldValue(dayData, varName) {
  const fieldMap = {
    temp:     'temp_max',  // Muestra max del día para períodos largos
    hum:      null,        // TODO: no disponible en daily (solo min/max)
    pressure: 'pressure_max',
    rain:     'rain_total',
    wind:     'wind_gust_max',
    solar:    'solar_max',
  };
  return dayData[fieldMap[varName]] ?? null;
}

function getVarLabel(varName) {
  const labels = {
    temp: 'Temperatura màx (°C)',
    hum: 'Humitat (%)',
    pressure: 'Pressió màx (hPa)',
    rain: 'Pluja (mm)',
    wind: 'Racha màx (km/h)',
    solar: 'Radiació solar màx (W/m²)',
  };
  return labels[varName] || varName;
}

function formatDateLabel(dateStr, period) {
  const d = new Date(dateStr + 'T12:00:00');
  if (period === '1y' || period === '6m') {
    return d.toLocaleDateString('ca-ES', { day: '2-digit', month: 'short' });
  }
  return d.toLocaleDateString('ca-ES', { day: '2-digit', month: '2-digit' });
}

// ─── Opciones del gráfico ─────────────────────────────────────────────────

function getChartOptions() {
  return {
    responsive: true,
    maintainAspectRatio: false,
    interaction: {
      mode: 'index',
      intersect: false,
    },
    plugins: {
      legend: {
        display: false,
      },
      tooltip: {
        backgroundColor: '#0c1a2e',
        borderColor: 'rgba(148,163,184,0.2)',
        borderWidth: 1,
        titleColor: '#94a3b8',
        bodyColor: '#dde6f0',
        padding: 10,
      },
      zoom: {
        zoom: {
          wheel: { enabled: true },
          pinch: { enabled: true },
          mode: 'x',
        },
        pan: {
          enabled: true,
          mode: 'x',
        },
      },
    },
    scales: {
      x: {
        grid: {
          color: 'rgba(148,163,184,0.06)',
        },
        ticks: {
          color: '#4e6480',
          font: { size: 11 },
          maxRotation: 45,
        },
      },
      y: {
        grid: {
          color: 'rgba(148,163,184,0.06)',
        },
        ticks: {
          color: '#4e6480',
          font: { size: 11 },
        },
      },
    },
  };
}

// ─── Exportar PNG ─────────────────────────────────────────────────────────

function exportChartPng() {
  if (!chart) return;
  const link = document.createElement('a');
  link.download = `riudoms-meteo-${currentVar}-${currentPeriod}.png`;
  link.href = chart.toBase64Image('image/png', 1.0);
  link.click();
}

// ─── UI helpers ───────────────────────────────────────────────────────────

function showLoading(show) {
  const el = document.getElementById('chart-loading');
  if (el) el.classList.toggle('hidden', !show);
}

// Exportar para uso desde app.js
export function updateChart() {
  if (chart) loadChartData();
}
