/**
 * windrose.js — Rosa de los vientos SVG (16 sectors)
 * Dades: daily JSON → wind_gust_dir + wind_gust_max per calcular freqüència i intensitat.
 */

import { getLastNDates, loadDailyRange } from './app.js';

const DIRS_16 = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];

// Beaufort color scale (by speed km/h)
function beaufortColor(speedKmh) {
  if (speedKmh < 5)  return '#64748b'; // calma — gris
  if (speedKmh < 20) return '#4ade80'; // brisa — verd
  if (speedKmh < 40) return '#facc15'; // moderat — groc
  if (speedKmh < 70) return '#fb923c'; // fort — taronja
  return '#ef4444';                    // temporal — vermell
}

function degreesToSector(deg) {
  if (deg == null) return null;
  const idx = Math.round(((deg % 360) + 360) / (360 / 16)) % 16;
  return idx;
}

// ─── Build frequency + avg speed per sector ───────────────────────────────

function buildSectorData(days) {
  const counts = new Array(16).fill(0);
  const speeds = new Array(16).fill(0);

  for (const d of days) {
    if (!d) continue;
    const sectorIdx = degreesToSector(d.wind_gust_dir);
    if (sectorIdx == null) continue;
    counts[sectorIdx]++;
    speeds[sectorIdx] += (d.wind_gust_max || 0);
  }

  const total = counts.reduce((a, b) => a + b, 0) || 1;
  return counts.map((count, i) => ({
    dir: DIRS_16[i],
    freq: count / total,
    avgSpeed: count > 0 ? speeds[i] / count : 0,
  }));
}

// ─── SVG rendering ────────────────────────────────────────────────────────

const CX = 160, CY = 160, MAX_R = 120;

function sectorPath(i, freq, maxFreq) {
  if (freq === 0 || maxFreq === 0) return null;

  const r = 20 + (freq / maxFreq) * (MAX_R - 20);
  const count = 16;
  const sliceAngle = (2 * Math.PI) / count;
  const startAngle = (i * sliceAngle) - Math.PI / 2 - sliceAngle / 2;
  const endAngle   = startAngle + sliceAngle;

  const innerR = 14;
  const x1 = CX + innerR * Math.cos(startAngle);
  const y1 = CY + innerR * Math.sin(startAngle);
  const x2 = CX + r * Math.cos(startAngle);
  const y2 = CY + r * Math.sin(startAngle);
  const x3 = CX + r * Math.cos(endAngle);
  const y3 = CY + r * Math.sin(endAngle);
  const x4 = CX + innerR * Math.cos(endAngle);
  const y4 = CY + innerR * Math.sin(endAngle);

  return `M ${x1.toFixed(1)} ${y1.toFixed(1)}
    L ${x2.toFixed(1)} ${y2.toFixed(1)}
    A ${r.toFixed(1)} ${r.toFixed(1)} 0 0 1 ${x3.toFixed(1)} ${y3.toFixed(1)}
    L ${x4.toFixed(1)} ${y4.toFixed(1)}
    A ${innerR} ${innerR} 0 0 0 ${x1.toFixed(1)} ${y1.toFixed(1)} Z`;
}

function dirLabelPos(i) {
  const count = 16;
  const angle = (i * 2 * Math.PI / count) - Math.PI / 2;
  const labelR = MAX_R + 18;
  return [CX + labelR * Math.cos(angle), CY + labelR * Math.sin(angle)];
}

function buildRings() {
  const rings = [0.25, 0.5, 0.75, 1.0];
  return rings.map(f => {
    const r = f * MAX_R;
    return `<circle cx="${CX}" cy="${CY}" r="${r.toFixed(1)}" fill="none" stroke="rgba(148,163,184,0.08)" stroke-width="1"/>`;
  }).join('');
}

function buildAxes() {
  const lines = [];
  for (let i = 0; i < 16; i += 2) {
    const angle = (i * 2 * Math.PI / 16) - Math.PI / 2;
    const x2 = CX + MAX_R * Math.cos(angle);
    const y2 = CY + MAX_R * Math.sin(angle);
    lines.push(`<line x1="${CX}" y1="${CY}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="rgba(148,163,184,0.06)" stroke-width="1"/>`);
  }
  return lines.join('');
}

function renderWindroseSVG(sectorData) {
  const maxFreq = Math.max(...sectorData.map(s => s.freq), 0.01);
  const W = 320, H = 360;

  const sectors = sectorData.map((s, i) => {
    const path = sectorPath(i, s.freq, maxFreq);
    if (!path) return '';
    const color = beaufortColor(s.avgSpeed);
    const opacity = 0.7 + 0.3 * (s.freq / maxFreq);
    return `<path d="${path}" fill="${color}" fill-opacity="${opacity.toFixed(2)}" stroke="rgba(7,16,31,0.4)" stroke-width="0.5">
      <title>${s.dir}: ${(s.freq*100).toFixed(1)}% · ${s.avgSpeed.toFixed(1)} km/h avg</title>
    </path>`;
  }).join('');

  const labels = sectorData.map((s, i) => {
    if (!['N','NE','E','SE','S','SW','W','NW'].includes(s.dir)) return '';
    const [lx, ly] = dirLabelPos(i);
    const isMajor = ['N','E','S','W'].includes(s.dir);
    return `<text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="middle" dominant-baseline="middle"
      font-family="'Barlow Condensed', sans-serif" font-size="${isMajor ? 13 : 10}"
      font-weight="${isMajor ? 700 : 400}"
      fill="${isMajor ? '#94a3b8' : '#4e6480'}">${s.dir}</text>`;
  }).join('');

  // Calm circle
  const calmPct = sectorData.filter((_, i) => {
    return true; // calm is days without direction data
  });

  const legend = `
    <g transform="translate(0, ${H - 38})">
      ${[
        { color: '#64748b', label: '< 5 km/h' },
        { color: '#4ade80', label: '5-20' },
        { color: '#facc15', label: '20-40' },
        { color: '#fb923c', label: '40-70' },
        { color: '#ef4444', label: '> 70' },
      ].map((item, i) => `
        <rect x="${10 + i * 60}" y="0" width="10" height="10" rx="2" fill="${item.color}" fill-opacity="0.85"/>
        <text x="${23 + i * 60}" y="9" font-family="'DM Sans', sans-serif" font-size="9" fill="#4e6480">${item.label}</text>
      `).join('')}
    </g>`;

  return `
  <svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" class="windrose-svg">
    ${buildRings()}
    ${buildAxes()}
    ${sectors}
    ${labels}
    <!-- Center dot -->
    <circle cx="${CX}" cy="${CY}" r="4" fill="rgba(148,163,184,0.3)"/>
    ${legend}
  </svg>`;
}

// ─── Public API ───────────────────────────────────────────────────────────

export async function initWindrose() {
  document.querySelectorAll('#windrose-period .ctrl-btn').forEach(btn => {
    btn.addEventListener('click', async () => {
      document.querySelectorAll('#windrose-period .ctrl-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      await renderWindrose(btn.dataset.period);
    });
  });

  await renderWindrose('7d');
}

async function renderWindrose(period) {
  const container = document.getElementById('windrose-container');
  if (!container) return;

  container.innerHTML = `<div class="windrose-loading">Carregant rosa dels vents...</div>`;

  const dayMap = { '7d': 7, '30d': 30, '3m': 90, '1y': 365 };
  const days = dayMap[period] || 7;
  const dates = getLastNDates(days);
  const data = await loadDailyRange(dates);

  const validData = data.filter(Boolean);
  if (validData.length === 0) {
    container.innerHTML = `<div class="windrose-loading">Sense dades per al període</div>`;
    return;
  }

  const sectorData = buildSectorData(validData);
  container.innerHTML = renderWindroseSVG(sectorData);
}
