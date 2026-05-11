/**
 * astronomy.js — Cálculos de sol y luna sin API externa
 * Claude Code (Fase 8): completar renderizado UI.
 *
 * Los algoritmos de posición solar están implementados.
 * Solo falta el renderizado HTML/SVG en initAstronomy().
 *
 * Coordenadas de Riudoms: 41.1548°N, 1.0455°E
 */

const LAT = 41.1548;
const LON = 1.0455;

// ─── Cálculos solares (NOAA algorithm) ───────────────────────────────────

function calcSun(date) {
  const JD = date.getTime() / 86400000 + 2440587.5;
  const n  = JD - 2451545.0;
  const L  = (280.46 + 0.9856474 * n) % 360;
  const g  = ((357.528 + 0.9856003 * n) % 360) * Math.PI / 180;
  const lambda = (L + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * Math.PI / 180;
  const eps = 23.439 * Math.PI / 180;
  const RA = Math.atan2(Math.cos(eps) * Math.sin(lambda), Math.cos(lambda));
  const dec = Math.asin(Math.sin(eps) * Math.sin(lambda));

  const lst = ((JD - Math.floor(JD)) * 360 + LON) * Math.PI / 180;
  const ha  = lst - RA;
  const lat = LAT * Math.PI / 180;

  const alt = Math.asin(Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(ha));
  const az  = Math.atan2(-Math.cos(dec) * Math.sin(ha), Math.sin(dec) * Math.cos(lat) - Math.cos(dec) * Math.sin(lat) * Math.cos(ha));

  return {
    altitude: alt * 180 / Math.PI,
    azimuth: (az * 180 / Math.PI + 180) % 360,
  };
}

function getSunriseSunset(date) {
  const JD = date.getTime() / 86400000 + 2440587.5;
  const n  = JD - 2451545.0;
  const L  = (280.46 + 0.9856474 * n) % 360;
  const g  = ((357.528 + 0.9856003 * n) % 360) * Math.PI / 180;
  const lambda = (L + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * Math.PI / 180;
  const eps = 23.439 * Math.PI / 180;
  const dec = Math.asin(Math.sin(eps) * Math.sin(lambda));

  const lat = LAT * Math.PI / 180;
  const cosH = (Math.sin(-0.0145) - Math.sin(lat) * Math.sin(dec)) /
               (Math.cos(lat) * Math.cos(dec));

  if (Math.abs(cosH) > 1) return null; // Sol polar

  const H = Math.acos(cosH) * 180 / Math.PI;
  const RA = Math.atan2(Math.cos(eps) * Math.sin(lambda), Math.cos(lambda)) * 180 / Math.PI;
  const transit = 12 - LON / 15 + (360 - RA) / 360 * 0; // simplificado

  // Aproximación
  const sunrise = 12 - LON / 15 - H / 15;
  const sunset  = 12 - LON / 15 + H / 15;

  const toTime = (decimalHour) => {
    const totalMin = Math.round(decimalHour * 60);
    const h = Math.floor(totalMin / 60) % 24;
    const m = totalMin % 60;
    return `${String(h).padStart(2,'0')}:${String(m).padStart(2,'0')}`;
  };

  return {
    sunrise: toTime(sunrise),
    sunset:  toTime(sunset),
    duration: toTime(sunset - sunrise),
    durationMin: Math.round((sunset - sunrise) * 60),
  };
}

// ─── Fase lunar ───────────────────────────────────────────────────────────

function getMoonPhase(date) {
  // Algoritmo simplificado — ciclo lunar de 29.53 días
  const knownNewMoon = new Date('2000-01-06T18:14:00Z');
  const diff = (date - knownNewMoon) / (1000 * 60 * 60 * 24);
  const cycle = 29.53058867;
  const phase = ((diff % cycle) + cycle) % cycle; // 0-29.53

  const pct = phase / cycle; // 0-1

  const phases = [
    { name: 'Lluna Nova',       icon: '🌑', range: [0, 0.0625]  },
    { name: 'Creixent Minvant', icon: '🌒', range: [0.0625, 0.25] },
    { name: 'Quart Creixent',   icon: '🌓', range: [0.25, 0.3125] },
    { name: 'Gibosa Creixent',  icon: '🌔', range: [0.3125, 0.5] },
    { name: 'Lluna Plena',      icon: '🌕', range: [0.5, 0.5625] },
    { name: 'Gibosa Minvant',   icon: '🌖', range: [0.5625, 0.75] },
    { name: 'Quart Minvant',    icon: '🌗', range: [0.75, 0.8125] },
    { name: 'Creixent Minvant', icon: '🌘', range: [0.8125, 1.0] },
  ];

  const current = phases.find(p => pct >= p.range[0] && pct < p.range[1]) || phases[0];

  return { ...current, pct, daysInCycle: phase.toFixed(1) };
}

// ─── Inicialización ───────────────────────────────────────────────────────

export function initAstronomy() {
  const now = new Date();
  const sun  = getSunriseSunset(now);
  const solar = calcSun(now);
  const moon = getMoonPhase(now);

  renderAstronomy({ sun, solar, moon, now });

  // Actualizar cada minuto (azimuth solar)
  setInterval(() => {
    const s = calcSun(new Date());
    const el = document.getElementById('solar-altitude');
    if (el) el.textContent = `${s.altitude.toFixed(1)}°`;
  }, 60 * 1000);
}

function renderAstronomy({ sun, solar, moon, now }) {
  const container = document.getElementById('astro-container');
  if (!container || !sun) return;

  const durationH = Math.floor(sun.durationMin / 60);
  const durationM = sun.durationMin % 60;

  // Progreso del día (%)
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const [sunriseH, sunriseM] = sun.sunrise.split(':').map(Number);
  const [sunsetH,  sunsetM ] = sun.sunset.split(':').map(Number);
  const riseMin = sunriseH * 60 + sunriseM;
  const setMin  = sunsetH  * 60 + sunsetM;
  const nowMin  = now.getHours() * 60 + now.getMinutes();
  const dayPct  = Math.max(0, Math.min(1, (nowMin - riseMin) / (setMin - riseMin)));

  container.innerHTML = `
    <div style="display:flex;flex-direction:column;gap:1rem;padding:.5rem 0">

      <!-- Sol -->
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:.5rem;text-align:center">
        <div>
          <div style="font-size:1.5rem">🌅</div>
          <div style="font-family:var(--font-mono);font-size:1.1rem;color:var(--text)">${sun.sunrise}</div>
          <div style="font-size:.7rem;color:var(--text3);text-transform:uppercase;letter-spacing:.05em">Sortida</div>
        </div>
        <div>
          <div style="font-size:1.5rem">☀️</div>
          <div style="font-family:var(--font-mono);font-size:1.1rem;color:var(--text)">${durationH}h ${durationM}m</div>
          <div style="font-size:.7rem;color:var(--text3);text-transform:uppercase;letter-spacing:.05em">Durada</div>
        </div>
        <div>
          <div style="font-size:1.5rem">🌇</div>
          <div style="font-family:var(--font-mono);font-size:1.1rem;color:var(--text)">${sun.sunset}</div>
          <div style="font-size:.7rem;color:var(--text3);text-transform:uppercase;letter-spacing:.05em">Posta</div>
        </div>
      </div>

      <!-- Barra de progreso del día -->
      <div>
        <div style="height:6px;background:var(--border);border-radius:3px;overflow:hidden">
          <div style="height:100%;width:${(dayPct*100).toFixed(1)}%;background:linear-gradient(90deg,#fbbf24,#fb923c);border-radius:3px;transition:width 1s"></div>
        </div>
        <div style="display:flex;justify-content:space-between;font-size:.65rem;color:var(--text3);margin-top:3px">
          <span>${sun.sunrise}</span>
          <span id="solar-altitude">Alt: ${solar.altitude.toFixed(1)}°</span>
          <span>${sun.sunset}</span>
        </div>
      </div>

      <!-- Luna -->
      <div style="display:flex;align-items:center;gap:1rem;background:var(--bg2);border-radius:var(--radius-sm);padding:.75rem 1rem">
        <span style="font-size:2rem">${moon.icon}</span>
        <div>
          <div style="font-size:.95rem;color:var(--text);font-weight:500">${moon.name}</div>
          <div style="font-size:.75rem;color:var(--text3)">Dia ${moon.daysInCycle} del cicle lunar</div>
        </div>
      </div>

    </div>
  `;
}
