/**
 * backfill.js
 * Rellena el histórico de días pasados llamando a fetch-daily.js en bucle.
 * Respeta el rate limit de la API: 300 llamadas/hora, 2 llamadas/segundo.
 *
 * Uso:
 *   node scripts/backfill.js --days=30      (últimos 30 días)
 *   node scripts/backfill.js --days=365     (último año completo)
 *   node scripts/backfill.js --from=2025-01-01 --to=2026-05-10  (rango específico)
 *   node scripts/backfill.js --days=30 --force   (sobreescribir los que ya existen)
 */

import 'dotenv/config';
import fetch from 'node-fetch';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DATA_DIR = path.join(__dirname, '..', 'data', 'daily');
const TZ = process.env.TZ || 'Europe/Madrid';

const API_KEY = process.env.WEATHERLINK_API_KEY;
const API_SECRET = process.env.WEATHERLINK_API_SECRET;
let STATION_ID = process.env.WEATHERLINK_STATION_ID;
const FORCE = process.argv.includes('--force');

if (!API_KEY || !API_SECRET) {
  console.error('[ERROR] Faltan WEATHERLINK_API_KEY o WEATHERLINK_API_SECRET en el .env');
  process.exit(1);
}

async function resolveStationId() {
  if (STATION_ID) return;
  console.log('[SETUP] Auto-descubriendo station_id...');
  const res = await fetch(`https://api.weatherlink.com/v2/stations?api-key=${API_KEY}`, {
    headers: { 'X-Api-Secret': API_SECRET }
  });
  if (!res.ok) throw new Error(`No se pudo listar estaciones: ${res.status}`);
  const json = await res.json();
  const stations = json.stations || [];
  if (!stations.length) throw new Error('Sin estaciones en la cuenta');
  STATION_ID = String(stations[0].station_id);
  console.log(`[SETUP] Estación: "${stations[0].station_name}" → station_id=${STATION_ID}`);
}

// ─── Conversiones ─────────────────────────────────────────────────────────────
const toC = (f) => f != null ? parseFloat(((f - 32) * 5 / 9).toFixed(1)) : null;
const toHpa = (inHg) => inHg != null ? parseFloat((inHg * 33.8639).toFixed(1)) : null;
const toKmh = (mph) => mph != null ? parseFloat((mph * 1.60934).toFixed(1)) : null;
const toMm = (inch) => inch != null ? parseFloat((inch * 25.4).toFixed(1)) : null;
const toMmh = (inh) => inh != null ? parseFloat((inh * 25.4).toFixed(1)) : null;

function degreesToCardinal(deg) {
  if (deg == null) return '—';
  const dirs = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
  return dirs[Math.round(deg / 22.5) % 16];
}

// ─── Rango de fechas ──────────────────────────────────────────────────────────

function parseDateRange() {
  const args = Object.fromEntries(
    process.argv.slice(2)
      .filter(a => a.startsWith('--'))
      .map(a => {
        const [k, v] = a.slice(2).split('=');
        return [k, v];
      })
  );

  const today = new Date();
  let endDate = new Date(today);
  endDate.setDate(endDate.getDate() - 1); // Ayer

  let startDate;

  if (args.from && args.to) {
    startDate = new Date(args.from);
    endDate = new Date(args.to);
  } else if (args.days) {
    startDate = new Date(today);
    startDate.setDate(startDate.getDate() - parseInt(args.days));
  } else {
    console.error('[ERROR] Especifica --days=N o --from=YYYY-MM-DD --to=YYYY-MM-DD');
    process.exit(1);
  }

  // Generar array de fechas
  const dates = [];
  const cursor = new Date(startDate);
  while (cursor <= endDate) {
    dates.push(cursor.toLocaleDateString('sv-SE', { timeZone: TZ }));
    cursor.setDate(cursor.getDate() + 1);
  }

  return dates;
}

// ─── Fetch de un día ──────────────────────────────────────────────────────────

async function fetchAndSaveDay(dateStr) {
  const outputPath = path.join(DATA_DIR, `${dateStr}.json`);

  if (fs.existsSync(outputPath) && !FORCE) {
    return 'skip';
  }

  // Calcular timestamps del día (inicio y fin en UTC)
  // Usamos offset fijo +01:00 para España (ajuste simplificado)
  // TODO: manejar cambio de horario verano/invierno si es necesario
  const startLocal = new Date(`${dateStr}T00:00:00+01:00`);
  const endLocal   = new Date(`${dateStr}T23:59:59+01:00`);
  const startTs = Math.floor(startLocal.getTime() / 1000);
  const endTs   = Math.floor(endLocal.getTime() / 1000);

  const url = `https://api.weatherlink.com/v2/historic/${STATION_ID}` +
    `?api-key=${API_KEY}&start-timestamp=${startTs}&end-timestamp=${endTs}`;

  const response = await fetch(url, { headers: { 'X-Api-Secret': API_SECRET } });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(`API ${response.status}: ${text.slice(0, 200)}`);
  }

  const apiData = await response.json();

  // Extraer registros del sensor ISS
  const validTypes = new Set([11, 3, 4, 7]);
  let records = [];
  for (const sensor of apiData.sensors || []) {
    if (validTypes.has(sensor.data_structure_type) && sensor.data?.length > 0) {
      records = sensor.data;
      break;
    }
  }

  if (records.length === 0) return 'nodata';

  // Agregar extremos
  let tempMax = -Infinity, tempMaxTs = null;
  let tempMin =  Infinity, tempMinTs = null;
  let rainTotal = 0, rainRateMax = 0;
  let pressureMax = -Infinity, pressureMin = Infinity;
  let windGustMax = 0, windGustDir = null;
  let wind10minMax = 0, wind10minDir = null;
  let uvMax = 0, solarMax = 0;

  for (const rec of records) {
    const tHi = rec.temp_out_hi ?? rec.temp_hi;
    if (tHi != null && tHi > tempMax) { tempMax = tHi; tempMaxTs = rec.ts; }
    const tLo = rec.temp_out_lo ?? rec.temp_lo;
    if (tLo != null && tLo < tempMin) { tempMin = tLo; tempMinTs = rec.ts; }

    rainTotal += rec.rainfall_mm ?? toMm(rec.rainfall_in) ?? 0;
    const rhi = rec.rain_rate_hi_mm ?? toMmh(rec.rain_rate_hi_in) ?? 0;
    if (rhi > rainRateMax) rainRateMax = rhi;

    const bhi = rec.bar_hi ?? rec.bar;
    if (bhi != null && bhi > pressureMax) pressureMax = bhi;
    const blo = rec.bar_lo ?? rec.bar;
    if (blo != null && blo < pressureMin) pressureMin = blo;

    const gust = rec.wind_speed_hi ?? 0;
    if (gust > windGustMax) { windGustMax = gust; windGustDir = rec.wind_dir_of_hi; }
    const w10 = rec.wind_speed_hi_last_10_min ?? 0;
    if (w10 > wind10minMax) { wind10minMax = w10; wind10minDir = rec.wind_dir_at_hi_speed_last_10_min; }

    const uv = rec.uv_index_hi ?? 0;
    if (uv > uvMax) uvMax = uv;
    const sol = rec.solar_rad_hi ?? 0;
    if (sol > solarMax) solarMax = sol;
  }

  const tsToTime = (ts) => ts
    ? new Date(ts * 1000).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit', timeZone: TZ })
    : null;

  const summary = {
    date: dateStr,
    records_count: records.length,
    temp_max: toC(tempMax === -Infinity ? null : tempMax),
    temp_max_at: tsToTime(tempMaxTs),
    temp_min: toC(tempMin === Infinity ? null : tempMin),
    temp_min_at: tsToTime(tempMinTs),
    rain_total: parseFloat(rainTotal.toFixed(1)),
    rain_rate_max: parseFloat(rainRateMax.toFixed(1)),
    pressure_max: toHpa(pressureMax === -Infinity ? null : pressureMax),
    pressure_min: toHpa(pressureMin === Infinity ? null : pressureMin),
    wind_gust_max: toKmh(windGustMax),
    wind_gust_dir: windGustDir,
    wind_gust_dir_cardinal: degreesToCardinal(windGustDir),
    wind_10min_max: toKmh(wind10minMax),
    wind_10min_dir: wind10minDir,
    wind_10min_dir_cardinal: degreesToCardinal(wind10minDir),
    uv_max: uvMax > 0 ? uvMax : null,
    solar_max: solarMax > 0 ? solarMax : null,
  };

  fs.mkdirSync(DATA_DIR, { recursive: true });
  fs.writeFileSync(outputPath, JSON.stringify(summary, null, 2), 'utf8');

  return summary;
}

// ─── Main ─────────────────────────────────────────────────────────────────────

async function main() {
  await resolveStationId();
  const dates = parseDateRange();
  const DELAY_MS = 600; // 600ms entre llamadas → ~1.6 llamadas/segundo (bajo el límite de 2/s)

  console.log(`\n[BACKFILL] ${dates.length} días | ${dates[0]} → ${dates[dates.length - 1]}`);
  console.log(`[BACKFILL] Tiempo estimado: ~${Math.ceil(dates.length * DELAY_MS / 60000)} minutos\n`);

  let ok = 0, skipped = 0, nodata = 0, errors = 0;

  for (let i = 0; i < dates.length; i++) {
    const dateStr = dates[i];
    const pct = Math.round(((i + 1) / dates.length) * 100);
    process.stdout.write(`[${pct}%] ${dateStr} → `);

    try {
      const result = await fetchAndSaveDay(dateStr);
      if (result === 'skip') {
        process.stdout.write('SKIP (ya existe)\n');
        skipped++;
      } else if (result === 'nodata') {
        process.stdout.write('SIN DATOS\n');
        nodata++;
      } else {
        process.stdout.write(`OK (Tmax: ${result.temp_max}°C | Tmin: ${result.temp_min}°C | ${result.rain_total}mm)\n`);
        ok++;
      }
    } catch (err) {
      process.stdout.write(`ERROR: ${err.message.slice(0, 80)}\n`);
      errors++;
    }

    // Pausa entre llamadas (excepto la última)
    if (i < dates.length - 1) {
      await new Promise(r => setTimeout(r, DELAY_MS));
    }
  }

  console.log(`\n[BACKFILL] Resumen: ${ok} OK | ${skipped} saltados | ${nodata} sin datos | ${errors} errores`);
}

main();
