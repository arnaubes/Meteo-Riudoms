/**
 * app.js — Punto de entrada principal
 * - Carga data/current.json y data/today.json al iniciar
 * - Actualiza la UI cada 15 minutos
 * - Importa e inicializa los módulos: charts, table, gauges, windrose, astronomy
 */

// ─── Importaciones de módulos ─────────────────────────────────────────────
import { initCharts, updateChart } from './charts.js';
import { initTable } from './table.js';
import { initGauges, updateGauges } from './gauges.js';
import { initWindrose } from './windrose.js';
import { initAstronomy } from './astronomy.js';

// ─── Configuración ────────────────────────────────────────────────────────
const UPDATE_INTERVAL_MS = 15 * 60 * 1000;
const BASE_URL = '';

const state = {
  current: null,
  today: null,
  dailyCache: new Map(),
  lastUpdated: null,
};

// ─── Utilidades de fetch ───────────────────────────────────────────────────

async function loadJson(path, noCache = false) {
  const url = noCache ? `${path}?t=${Date.now()}` : path;
  const response = await fetch(url);
  if (!response.ok) throw new Error(`HTTP ${response.status} al cargar ${path}`);
  return response.json();
}

export async function loadDailyRange(dates) {
  const promises = dates.map(async (date) => {
    if (state.dailyCache.has(date)) return state.dailyCache.get(date);
    try {
      const data = await loadJson(`data/daily/${date}.json`);
      state.dailyCache.set(date, data);
      return data;
    } catch {
      return null;
    }
  });
  return Promise.all(promises);
}

// ─── Generación de rangos de fechas ──────────────────────────────────────

export function getLastNDates(days) {
  const dates = [];
  for (let i = days; i >= 1; i--) {
    const d = new Date();
    d.setDate(d.getDate() - i);
    dates.push(d.toLocaleDateString('sv-SE'));
  }
  return dates;
}

// ─── Formatters ───────────────────────────────────────────────────────────

export const fmt = {
  temp:     (v) => v != null ? `${v}°C` : '—',
  hum:      (v) => v != null ? `${v}%` : '—',
  pressure: (v) => v != null ? `${v} hPa` : '—',
  wind:     (v) => v != null ? `${v} km/h` : '—',
  rain:     (v) => v != null ? `${v} mm` : '—',
  rainRate: (v) => v != null ? `${v} mm/h` : '—',
  uv:       (v) => v != null ? `${v}` : '—',
  solar:    (v) => v != null ? `${v} W/m²` : '—',
  time:     (v) => v || '—',
};

export function formatDateTime(isoStr) {
  if (!isoStr) return '—';
  const d = new Date(isoStr);
  return d.toLocaleString('ca-ES', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
    timeZone: 'Europe/Madrid'
  });
}

// ─── Actualización del Topbar ─────────────────────────────────────────────

function updateTopbar(current) {
  const metrics = document.getElementById('topbar-metrics');
  if (!metrics || !current) return;

  const items = [
    { val: fmt.temp(current.temp),         lbl: 'Temperatura' },
    { val: fmt.hum(current.hum),           lbl: 'Humitat'     },
    { val: fmt.pressure(current.pressure), lbl: 'Pressió'     },
    { val: fmt.wind(current.wind_speed),   lbl: 'Vent'        },
    { val: fmt.rain(current.rain_today),   lbl: 'Pluja avui'  },
  ];

  metrics.innerHTML = items.map(({ val, lbl }) => `
    <div class="tb-metric">
      <span class="tb-val">${val}</span>
      <span class="tb-lbl">${lbl}</span>
    </div>
  `).join('');

  document.getElementById('updated-at').textContent = formatDateTime(current.updated_at);
}

// ─── Indicador de tendencia de presión ───────────────────────────────────

function pressureTrendArrow(trend) {
  if (trend == null) return '';
  if (trend > 0.5)  return ' ↑';
  if (trend < -0.5) return ' ↓';
  return ' →';
}

// ─── Actualización de Hero Cards ──────────────────────────────────────────

function updateHeroCards(current) {
  if (!current) return;

  const cards = {
    temp: {
      value: current.temp ?? '—',
      sub: `Sensació: ${fmt.temp(current.temp_feel)}`,
    },
    hum: {
      value: current.hum ?? '—',
      sub: `Punt rosada: ${fmt.temp(current.dew_point)}`,
    },
    pressure: {
      value: current.pressure ?? '—',
      sub: `Tendència: ${current.pressure_trend != null
        ? (current.pressure_trend > 0 ? '+' : '') + current.pressure_trend + ' hPa/h'
        : '—'}${pressureTrendArrow(current.pressure_trend)}`,
    },
    wind: {
      value: current.wind_speed ?? '—',
      sub: `Ratxa: ${fmt.wind(current.wind_gust)} | Dir: ${current.wind_dir_cardinal || '—'}`,
    },
    rain: {
      value: current.rain_today ?? '—',
      sub: `Intensitat: ${fmt.rainRate(current.rain_rate)}`,
    },
    uv: {
      value: current.uv ?? '—',
      sub: `Solar: ${fmt.solar(current.solar)}`,
    },
  };

  for (const [varName, cfg] of Object.entries(cards)) {
    const card = document.querySelector(`.hero-card[data-var="${varName}"]`);
    if (!card) continue;
    card.querySelector('.card-value').textContent = cfg.value;
    card.querySelector('.card-sub').textContent = cfg.sub;
    card.classList.remove('loading');
  }
}

// ─── Actualización de Extremos del día ───────────────────────────────────

function updateExtremes(today) {
  const container = document.getElementById('extremes-content');
  if (!container || !today) return;

  const renderItem = (icon, label, value, time, color, sub) => {
    if (value == null || value === '—') return '';
    return `
      <div class="extreme-item">
        <span class="extreme-icon">${icon}</span>
        <div class="extreme-body">
          <span class="extreme-label">${label}</span>
          <span class="extreme-value" style="color:${color}">${value}${sub ? ` <span class="extreme-dir">${sub}</span>` : ''}</span>
          ${time ? `<span class="extreme-time">${time}</span>` : ''}
        </div>
      </div>`;
  };

  const maxCol = [
    renderItem('🌡️', 'T. Màxima',      fmt.temp(today.temp_max),        today.temp_max_at, 'var(--c-temp-max)'),
    renderItem('🌧️', 'Pluja total',     fmt.rain(today.rain_total),      null,              'var(--c-rain)'),
    renderItem('💨', 'Ratxa màx',       fmt.wind(today.wind_gust_max),   null,              'var(--c-wind)',     today.wind_gust_dir_cardinal),
    renderItem('🔵', 'Pressió màx',     fmt.pressure(today.pressure_max),null,              'var(--c-pressure)'),
    renderItem('☀️', 'Índex UV màx',    fmt.uv(today.uv_max),            null,              'var(--c-uv)'),
    renderItem('⚡', 'Int. pluja màx',  fmt.rainRate(today.rain_rate_max),null,             'var(--c-rain)'),
  ].filter(Boolean).join('');

  const minCol = [
    renderItem('🌡️', 'T. Mínima',      fmt.temp(today.temp_min),        today.temp_min_at, 'var(--c-temp-min)'),
    renderItem('🌬️', 'Vel. 10\' màx',  fmt.wind(today.wind_10min_max),  null,              'var(--c-wind)',     today.wind_10min_dir_cardinal),
    renderItem('🔵', 'Pressió mín',     fmt.pressure(today.pressure_min),null,              'var(--c-pressure)'),
    renderItem('🌅', 'Radiació màx',    fmt.solar(today.solar_max),      null,              'var(--c-solar)'),
  ].filter(Boolean).join('');

  container.innerHTML = `
    <div class="extremes-col">
      <div class="extremes-col-title">Màximes</div>
      ${maxCol || '<div class="extreme-empty">Sense dades</div>'}
    </div>
    <div class="extremes-col">
      <div class="extremes-col-title">Mínimes i altres</div>
      ${minCol || '<div class="extreme-empty">Sense dades</div>'}
    </div>
  `;
}

// ─── Footer ───────────────────────────────────────────────────────────────

function updateFooter(current) {
  const el = document.getElementById('footer-updated');
  if (el && current) el.textContent = formatDateTime(current.updated_at);
}

// ─── Carga principal de datos ─────────────────────────────────────────────

async function fetchAndUpdate() {
  try {
    const [current, today] = await Promise.all([
      loadJson('data/current.json', true),
      loadJson('data/today.json', true),
    ]);

    state.current = current;
    state.today   = today;
    state.lastUpdated = new Date();

    updateTopbar(current);
    updateHeroCards(current);
    updateExtremes(today);
    updateFooter(current);
    updateGauges(current);

  } catch (err) {
    console.error('[APP] Error al cargar datos:', err.message);
    document.getElementById('updated-at').textContent = 'Error de connexió';
  }
}

// ─── Inicialización ───────────────────────────────────────────────────────

async function init() {
  console.log('[APP] Inicialitzant dashboard...');

  await fetchAndUpdate();

  await Promise.all([
    initCharts(),
    initTable(),
    initGauges(state.current),
    initWindrose(),
    initAstronomy(),
  ]);

  setInterval(fetchAndUpdate, UPDATE_INTERVAL_MS);

  console.log('[APP] Dashboard inicialitzat correctament');
}

document.addEventListener('DOMContentLoaded', init);
