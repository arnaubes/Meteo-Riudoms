/**
 * table.js — Tabla histórica diaria
 * Claude Code (Fase 5): implementar completo.
 *
 * Spec completa en CLAUDE.md → FASE 5
 * - 10 columnas (ver CLAUDE.md)
 * - Paginación: 31 filas/página
 * - Ordenación por columna
 * - Filtro por mes/año
 * - Colores condicionales
 * - Exportar CSV
 * - Día actual con badge "EN CURS"
 * - Auto-refresco cada 15 min del día actual
 */

import { getLastNDates, loadDailyRange, fmt } from './app.js';

// ─── Estado ───────────────────────────────────────────────────────────────
const state = {
  allData: [],          // Todos los datos cargados (ordenados por fecha desc)
  filteredData: [],     // Datos tras aplicar filtros
  sortKey: 'date',
  sortDir: 'desc',      // 'asc' | 'desc'
  page: 1,
  rowsPerPage: 31,
};

// ─── Inicialización ───────────────────────────────────────────────────────

export async function initTable() {
  await loadAllDailyData();
  populateFilters();
  bindEvents();
  renderTable();
}

// ─── Carga de datos ───────────────────────────────────────────────────────

async function loadAllDailyData() {
  // Cargar los últimos 365 días + today
  const dates = getLastNDates(365);
  const results = await loadDailyRange(dates);

  // Añadir hoy (today.json puede estar más actualizado que el daily)
  let todayData = null;
  try {
    const res = await fetch(`data/today.json?t=${Date.now()}`);
    if (res.ok) todayData = await res.json();
  } catch { /* ignorar */ }

  // Combinar: today primero, luego los días pasados
  const allDays = results.filter(Boolean);
  if (todayData) {
    // Eliminar si ya existe en el array (evitar duplicado)
    const filtered = allDays.filter(d => d.date !== todayData.date);
    state.allData = [{ ...todayData, isToday: true }, ...filtered];
  } else {
    state.allData = allDays;
  }

  state.filteredData = [...state.allData];
}

// ─── Filtros ──────────────────────────────────────────────────────────────

function populateFilters() {
  const monthSel = document.getElementById('table-month-filter');
  const yearSel  = document.getElementById('table-year-filter');
  if (!monthSel || !yearSel) return;

  // Extraer años y meses únicos
  const years = [...new Set(state.allData.map(d => d.date?.slice(0, 4)))].sort().reverse();
  const months = [
    'Gener','Febrer','Març','Abril','Maig','Juny',
    'Juliol','Agost','Setembre','Octubre','Novembre','Desembre'
  ];

  years.forEach(y => {
    yearSel.add(new Option(y, y));
  });

  months.forEach((m, i) => {
    const val = String(i + 1).padStart(2, '0');
    monthSel.add(new Option(m, val));
  });
}

function applyFilters() {
  const month = document.getElementById('table-month-filter')?.value;
  const year  = document.getElementById('table-year-filter')?.value;

  state.filteredData = state.allData.filter(d => {
    if (!d.date) return false;
    if (year  && !d.date.startsWith(year))    return false;
    if (month && d.date.slice(5, 7) !== month) return false;
    return true;
  });

  state.page = 1;
  renderTable();
}

// ─── Ordenación ───────────────────────────────────────────────────────────

function sortData(key) {
  if (state.sortKey === key) {
    state.sortDir = state.sortDir === 'asc' ? 'desc' : 'asc';
  } else {
    state.sortKey = key;
    state.sortDir = key === 'date' ? 'desc' : 'desc';
  }

  state.filteredData.sort((a, b) => {
    const va = a[key] ?? -Infinity;
    const vb = b[key] ?? -Infinity;
    const cmp = va < vb ? -1 : va > vb ? 1 : 0;
    return state.sortDir === 'asc' ? cmp : -cmp;
  });

  state.page = 1;
  renderTable();
}

// ─── Renderizado de la tabla ──────────────────────────────────────────────

function renderTable() {
  const tbody = document.getElementById('table-body');
  if (!tbody) return;

  const start = (state.page - 1) * state.rowsPerPage;
  const pageData = state.filteredData.slice(start, start + state.rowsPerPage);

  if (pageData.length === 0) {
    tbody.innerHTML = `<tr><td colspan="10" class="table-loading">Sense dades per al període seleccionat</td></tr>`;
    updatePagination();
    return;
  }

  tbody.innerHTML = pageData.map(d => renderRow(d)).join('');

  // Actualizar indicadores de ordenación en cabeceras
  document.querySelectorAll('#daily-table th[data-sort]').forEach(th => {
    th.classList.remove('sort-asc', 'sort-desc');
    if (th.dataset.sort === state.sortKey) {
      th.classList.add(state.sortDir === 'asc' ? 'sort-asc' : 'sort-desc');
    }
  });

  updatePagination();
}

function renderRow(d) {
  // Clases de color condicional
  let rowClass = '';
  if (d.rain_total > 20)  rowClass = 'heavy-rain';
  else if (d.rain_total > 0) rowClass = 'has-rain';
  if (d.temp_max > 35)    rowClass += ' hot-day';
  if (d.wind_gust_max > 80) rowClass += ' windy-day';

  const todayBadge = d.isToday
    ? `<span class="in-progress-badge">EN CURS</span>` : '';

  // Formatear fecha DD/MM/YYYY
  const dateFormatted = d.date
    ? d.date.split('-').reverse().join('/') : '—';

  return `
    <tr class="${rowClass.trim()}">
      <td>${dateFormatted}${todayBadge}</td>
      <td>${d.temp_max != null ? `${d.temp_max}` : '—'}<small style="color:var(--text3);font-size:.7em">${d.temp_max_at ? ` (${d.temp_max_at})` : ''}</small></td>
      <td>${d.temp_min != null ? `${d.temp_min}` : '—'}<small style="color:var(--text3);font-size:.7em">${d.temp_min_at ? ` (${d.temp_min_at})` : ''}</small></td>
      <td>${d.rain_total != null ? d.rain_total : '—'}</td>
      <td>${d.rain_rate_max != null ? d.rain_rate_max : '—'}</td>
      <td>${d.pressure_max != null ? d.pressure_max : '—'}</td>
      <td>${d.pressure_min != null ? d.pressure_min : '—'}</td>
      <td>${d.wind_gust_max != null ? d.wind_gust_max : '—'}</td>
      <td>${d.wind_gust_dir_cardinal || '—'}</td>
      <td>${d.wind_10min_max != null ? d.wind_10min_max : '—'}</td>
    </tr>
  `;
}

// ─── Paginación ───────────────────────────────────────────────────────────

function updatePagination() {
  const totalPages = Math.ceil(state.filteredData.length / state.rowsPerPage);

  const info = document.getElementById('page-info');
  const prev = document.getElementById('page-prev');
  const next = document.getElementById('page-next');

  if (info) info.textContent = `Pàgina ${state.page} de ${totalPages || 1}`;
  if (prev) prev.disabled = state.page <= 1;
  if (next) next.disabled = state.page >= totalPages;
}

// ─── Exportar CSV ─────────────────────────────────────────────────────────

function exportCsv() {
  const headers = [
    'Data','T.Max(°C)','Hora Tmax','T.Min(°C)','Hora Tmin',
    'Pluja(mm)','IntMax(mm/h)','PresMax(hPa)','PresMin(hPa)',
    'Racha(km/h)','DirRacha','Vel10min(km/h)','DirVel10min',
    'UVmax','SolarMax(W/m2)'
  ];

  const rows = state.filteredData.map(d => [
    d.date, d.temp_max, d.temp_max_at, d.temp_min, d.temp_min_at,
    d.rain_total, d.rain_rate_max, d.pressure_max, d.pressure_min,
    d.wind_gust_max, d.wind_gust_dir_cardinal, d.wind_10min_max, d.wind_10min_dir_cardinal,
    d.uv_max, d.solar_max
  ].map(v => v ?? '').join(','));

  const csv = [headers.join(','), ...rows].join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = `riudoms-meteo-historial-${new Date().toLocaleDateString('sv-SE')}.csv`;
  link.click();
}

// ─── Eventos ──────────────────────────────────────────────────────────────

function bindEvents() {
  // Filtros
  document.getElementById('table-month-filter')?.addEventListener('change', applyFilters);
  document.getElementById('table-year-filter')?.addEventListener('change', applyFilters);

  // Exportar CSV
  document.getElementById('table-export-csv')?.addEventListener('click', exportCsv);

  // Paginación
  document.getElementById('page-prev')?.addEventListener('click', () => {
    if (state.page > 1) { state.page--; renderTable(); }
  });
  document.getElementById('page-next')?.addEventListener('click', () => {
    const total = Math.ceil(state.filteredData.length / state.rowsPerPage);
    if (state.page < total) { state.page++; renderTable(); }
  });

  // Ordenación
  document.querySelectorAll('#daily-table th[data-sort]').forEach(th => {
    th.addEventListener('click', () => sortData(th.dataset.sort));
  });
}
