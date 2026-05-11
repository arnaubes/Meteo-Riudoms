/**
 * gauges.js — Gauges SVG circulares animados
 * SVG pur, animació d'entrada de 1.2s amb easing.
 */

let currentData = null;
const gaugeInstances = {};

const GAUGE_CONFIGS = {
  temp:     { min: -10, max: 45,   unit: '°C',   label: 'TEMPERATURA',
              colorStops: [{pct:0,color:'#60a5fa'},{pct:0.5,color:'#a3e635'},{pct:0.8,color:'#fb923c'},{pct:1,color:'#ef4444'}],
              field: 'temp' },
  hum:      { min: 0,   max: 100,  unit: '%',    label: 'HUMITAT',
              colorStops: [{pct:0,color:'#fbbf24'},{pct:0.4,color:'#a3e635'},{pct:0.8,color:'#38bdf8'}],
              field: 'hum' },
  pressure: { min: 960, max: 1040, unit: 'hPa',  label: 'PRESSIÓ',
              colorStops: [{pct:0,color:'#60a5fa'},{pct:0.5,color:'#a3e635'},{pct:1,color:'#fb923c'}],
              field: 'pressure' },
  wind:     { min: 0,   max: 120,  unit: 'km/h', label: 'VENT (RATXA)',
              colorStops: [{pct:0,color:'#4ade80'},{pct:0.3,color:'#facc15'},{pct:0.6,color:'#fb923c'},{pct:1,color:'#ef4444'}],
              field: 'wind_gust' },
  uv:       { min: 0,   max: 11,   unit: 'UV',   label: 'ÍNDEX UV',
              colorStops: [{pct:0,color:'#4ade80'},{pct:0.27,color:'#facc15'},{pct:0.55,color:'#fb923c'},{pct:0.75,color:'#ef4444'},{pct:1,color:'#a855f7'}],
              field: 'uv' },
};

// ─── Color interpolation ──────────────────────────────────────────────────

function hexToRgb(hex) {
  const r = parseInt(hex.slice(1,3), 16);
  const g = parseInt(hex.slice(3,5), 16);
  const b = parseInt(hex.slice(5,7), 16);
  return [r, g, b];
}

function lerpColor(stops, pct) {
  pct = Math.max(0, Math.min(1, pct));
  let lo = stops[0], hi = stops[stops.length - 1];
  for (let i = 0; i < stops.length - 1; i++) {
    if (pct >= stops[i].pct && pct <= stops[i+1].pct) {
      lo = stops[i]; hi = stops[i+1]; break;
    }
  }
  const range = hi.pct - lo.pct;
  const t = range === 0 ? 0 : (pct - lo.pct) / range;
  const [r1,g1,b1] = hexToRgb(lo.color);
  const [r2,g2,b2] = hexToRgb(hi.color);
  const r = Math.round(r1 + (r2-r1)*t);
  const g = Math.round(g1 + (g2-g1)*t);
  const b = Math.round(b1 + (b2-b1)*t);
  return `rgb(${r},${g},${b})`;
}

// ─── SVG arc helpers ──────────────────────────────────────────────────────

const CX = 100, CY = 100, R = 75;
const START_ANGLE = 135;
const SWEEP = 270;

function polarToXY(angleDeg, r) {
  if (r === undefined) r = R;
  const rad = (angleDeg - 90) * Math.PI / 180;
  return [CX + r * Math.cos(rad), CY + r * Math.sin(rad)];
}

function arcPath(startDeg, endDeg, r) {
  if (r === undefined) r = R;
  const [x1, y1] = polarToXY(startDeg, r);
  const [x2, y2] = polarToXY(endDeg, r);
  const largeArc = (endDeg - startDeg) > 180 ? 1 : 0;
  return `M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`;
}

// ─── Create gauge ─────────────────────────────────────────────────────────

function createGauge(containerId, options) {
  const container = document.getElementById(containerId);
  if (!container) return null;

  const { min, max, value, unit, label, colorStops } = options;
  const pct = value != null ? Math.max(0, Math.min(1, (value - min) / (max - min))) : 0;
  const arcColor = lerpColor(colorStops, pct);

  const gradId = `grad-${containerId}`;
  const trackStart = START_ANGLE;
  const trackEnd   = START_ANGLE + SWEEP;
  const valueEnd   = START_ANGLE + SWEEP * pct;

  const [minX, minY] = polarToXY(trackStart, R - 18);
  const [maxX, maxY] = polarToXY(trackEnd, R - 18);

  container.innerHTML = `
  <svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" class="gauge-svg" role="img" aria-label="${label}">
    <defs>
      <linearGradient id="${gradId}" gradientUnits="userSpaceOnUse"
        x1="${polarToXY(trackStart)[0].toFixed(1)}" y1="${polarToXY(trackStart)[1].toFixed(1)}"
        x2="${polarToXY(trackEnd)[0].toFixed(1)}"   y2="${polarToXY(trackEnd)[1].toFixed(1)}">
        ${colorStops.map(s => `<stop offset="${(s.pct*100).toFixed(0)}%" stop-color="${s.color}"/>`).join('')}
      </linearGradient>
    </defs>

    <!-- Track -->
    <path d="${arcPath(trackStart, trackEnd)}"
      fill="none" stroke="rgba(148,163,184,0.10)" stroke-width="12" stroke-linecap="round"/>

    <!-- Value arc (starts tiny, animated to full value) -->
    <path class="gauge-arc" data-id="${containerId}"
      d="${arcPath(trackStart, trackStart + 0.01)}"
      data-target="${valueEnd.toFixed(4)}"
      data-color="${arcColor}"
      fill="none" stroke="${arcColor}" stroke-width="12" stroke-linecap="round"/>

    <!-- Center: value -->
    <text x="${CX}" y="${CY - 8}" text-anchor="middle" dominant-baseline="middle"
      font-family="'JetBrains Mono', monospace" font-size="24" font-weight="500"
      fill="#dde6f0" class="gauge-val-text">
      ${value != null ? value : '—'}
    </text>
    <!-- Center: unit -->
    <text x="${CX}" y="${CY + 15}" text-anchor="middle"
      font-family="'DM Sans', sans-serif" font-size="11"
      fill="#4e6480">
      ${unit}
    </text>

    <!-- Min/max -->
    <text x="${minX.toFixed(1)}" y="${minY.toFixed(1)}" text-anchor="middle"
      font-family="'JetBrains Mono', monospace" font-size="9" fill="#3a5070">
      ${min}
    </text>
    <text x="${maxX.toFixed(1)}" y="${maxY.toFixed(1)}" text-anchor="middle"
      font-family="'JetBrains Mono', monospace" font-size="9" fill="#3a5070">
      ${max}
    </text>

    <!-- Label -->
    <text x="${CX}" y="178" text-anchor="middle"
      font-family="'Barlow Condensed', sans-serif" font-size="11" font-weight="600"
      letter-spacing="0.07em" fill="#4e6480">
      ${label}
    </text>
  </svg>`;

  return { containerId };
}

// ─── Arc animation (shared entrance) ─────────────────────────────────────

function animateArcs() {
  const duration = 1200;
  const startTime = performance.now();

  function easeOutCubic(t) { return 1 - Math.pow(1 - t, 3); }

  function step(now) {
    const t = Math.min(1, (now - startTime) / duration);
    const ease = easeOutCubic(t);

    document.querySelectorAll('.gauge-arc').forEach(path => {
      const targetEnd = parseFloat(path.dataset.target);
      if (!targetEnd || isNaN(targetEnd)) return;
      const currentEnd = START_ANGLE + (targetEnd - START_ANGLE) * ease;
      path.setAttribute('d', arcPath(START_ANGLE, Math.max(START_ANGLE + 0.01, currentEnd)));
    });

    if (t < 1) requestAnimationFrame(step);
  }

  requestAnimationFrame(step);
}

// ─── Public API ───────────────────────────────────────────────────────────

export function initGauges(data) {
  currentData = data;
  for (const [key, cfg] of Object.entries(GAUGE_CONFIGS)) {
    const value = data != null ? (data[cfg.field] ?? null) : null;
    createGauge(`gauge-${key}`, { ...cfg, value });
  }
  animateArcs();
}

export function updateGauges(data) {
  if (!data) return;
  currentData = data;

  for (const [key, cfg] of Object.entries(GAUGE_CONFIGS)) {
    const containerId = `gauge-${key}`;
    const container = document.getElementById(containerId);
    if (!container) continue;

    const value = data[cfg.field] ?? null;
    const pct = value != null ? Math.max(0, Math.min(1, (value - cfg.min) / (cfg.max - cfg.min))) : 0;
    const arcColor = lerpColor(cfg.colorStops, pct);
    const valueEnd = START_ANGLE + SWEEP * pct;

    const arcEl = container.querySelector('.gauge-arc');
    if (arcEl) {
      arcEl.setAttribute('d', arcPath(START_ANGLE, Math.max(START_ANGLE + 0.01, valueEnd)));
      arcEl.setAttribute('stroke', arcColor);
      arcEl.dataset.target = valueEnd.toFixed(4);
    }

    const valText = container.querySelector('.gauge-val-text');
    if (valText) valText.textContent = value != null ? value : '—';
  }
}
