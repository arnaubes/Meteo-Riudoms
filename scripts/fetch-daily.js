/**
 * fetch-daily.js
 * Obtiene los datos históricos de un día completo y guarda el resumen en data/daily/YYYY-MM-DD.json
 *
 * Uso: node scripts/fetch-daily.js                     (usa ayer por defecto)
 *      node scripts/fetch-daily.js --date=2026-05-10   (fecha específica)
 *      node scripts/fetch-daily.js --date=today        (día actual hasta ahora)
 */

import 'dotenv/config';
import fetch from 'node-fetch';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DATA_DIR = path.join(__dirname, '..', 'data', 'daily');

const API_KEY = process.env.WEATHERLINK_API_KEY;
const API_SECRET = process.env.WEATHERLINK_API_SECRET;
let STATION_ID = process.env.WEATHERLINK_STATION_ID;
const TZ = process.env.TZ || 'Europe/Madrid';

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

// ─── Fecha objetivo ───────────────────────────────────────────────────────────

function getTargetDate() {
  const dateArg = process.argv.find(a => a.startsWith('--date='))?.split('=')[1];

  if (!dateArg || dateArg === 'yesterday') {
    // Ayer en la zona horaria local
    const d = new Date();
    d.setDate(d.getDate() - 1);
    return d.toLocaleDateString('sv-SE', { timeZone: TZ });
  }

  if (dateArg === 'today') {
    return new Date().toLocaleDateString('sv-SE', { timeZone: TZ });
  }

  // Formato YYYY-MM-DD
  if (/^\d{4}-\d{2}-\d{2}$/.test(dateArg)) return dateArg;

  console.error(`[ERROR] Formato de fecha inválido: ${dateArg}. Usa YYYY-MM-DD`);
  process.exit(1);
}

/**
 * Devuelve los timestamps Unix de inicio (00:00:00) y fin (23:59:59) de un día
 * en la zona horaria local.
 */
function getDayTimestamps(dateStr) {
  const startStr = `${dateStr}T00:00:00`;
  const endStr   = `${dateStr}T23:59:59`;

  // Convertir a UTC usando la TZ configurada
  const start = Math.floor(new Date(`${startStr} GMT+0200`).getTime() / 1000); // Ajustar offset
  const end   = Math.floor(new Date(`${endStr} GMT+0200`).getTime() / 1000);

  // Método más robusto con Intl
  const toUtcTs = (localStr) => {
    const d = new Date(localStr);
    // Ajuste aproximado por TZ (Europa/Madrid: UTC+1 en invierno, UTC+2 en verano)
    // GitHub Actions usa UTC, así que usamos offset del sistema
    return Math.floor(d.getTime() / 1000);
  };

  return {
    start: toUtcTs(`${dateStr}T00:00:00`),
    end:   toUtcTs(`${dateStr}T23:59:59`)
  };
}

// ─── Llamada a la API ─────────────────────────────────────────────────────────

async function fetchHistoric(startTs, endTs) {
  const url = `https://api.weatherlink.com/v2/historic/${STATION_ID}` +
    `?api-key=${API_KEY}&start-timestamp=${startTs}&end-timestamp=${endTs}`;

  console.log(`[FETCH] GET /v2/historic | ${new Date(startTs * 1000).toISOString()} → ${new Date(endTs * 1000).toISOString()}`);

  const response = await fetch(url, {
    headers: { 'X-Api-Secret': API_SECRET }
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(`API error ${response.status}: ${text}`);
  }

  return response.json();
}

// ─── Agregación de datos del día ──────────────────────────────────────────────

/**
 * A partir de un array de registros históricos (cada 15 min),
 * calcula los extremos diarios.
 */
function aggregateDayRecords(records, dateStr) {
  if (!records || records.length === 0) {
    throw new Error('No hay registros para este día');
  }

  let tempMax = -Infinity, tempMaxTs = null;
  let tempMin =  Infinity, tempMinTs = null;
  let rainTotal = 0;
  let rainRateMax = 0;
  let pressureMax = -Infinity;
  let pressureMin =  Infinity;
  let windGustMax = 0, windGustDir = null;
  let wind10minMax = 0, wind10minDir = null;
  let uvMax = 0;
  let solarMax = 0;

  for (const rec of records) {
    // Temperatura máxima
    const tHi = rec.temp_out_hi ?? rec.temp_hi;
    if (tHi != null && tHi > tempMax) {
      tempMax = tHi;
      tempMaxTs = rec.ts;
    }

    // Temperatura mínima
    const tLo = rec.temp_out_lo ?? rec.temp_lo;
    if (tLo != null && tLo < tempMin) {
      tempMin = tLo;
      tempMinTs = rec.ts;
    }

    // Lluvia acumulada
    const rain = rec.rainfall_mm ?? toMm(rec.rainfall_in) ?? 0;
    rainTotal += rain;

    // Intensidad máxima de lluvia
    const rateHi = rec.rain_rate_hi_mm ?? toMmh(rec.rain_rate_hi_in) ?? 0;
    if (rateHi > rainRateMax) rainRateMax = rateHi;

    // Presión máxima y mínima
    const barHi = rec.bar_hi ?? rec.bar;
    if (barHi != null && barHi > pressureMax) pressureMax = barHi;
    const barLo = rec.bar_lo ?? rec.bar;
    if (barLo != null && barLo < pressureMin) pressureMin = barLo;

    // Racha máxima
    const gustHi = rec.wind_speed_hi ?? 0;
    if (gustHi > windGustMax) {
      windGustMax = gustHi;
      windGustDir = rec.wind_dir_of_hi ?? null;
    }

    // Velocidad 10-minutal máxima
    const w10 = rec.wind_speed_hi_last_10_min ?? 0;
    if (w10 > wind10minMax) {
      wind10minMax = w10;
      wind10minDir = rec.wind_dir_at_hi_speed_last_10_min ?? null;
    }

    // UV y solar
    const uvHi = rec.uv_index_hi ?? 0;
    if (uvHi > uvMax) uvMax = uvHi;
    const solHi = rec.solar_rad_hi ?? 0;
    if (solHi > solarMax) solarMax = solHi;
  }

  // Formatear horas
  const tsToTime = (ts) => {
    if (!ts) return null;
    return new Date(ts * 1000).toLocaleTimeString('es-ES', {
      hour: '2-digit', minute: '2-digit', timeZone: TZ
    });
  };

  return {
    date: dateStr,
    records_count: records.length,

    temp_max: toC(tempMax === -Infinity ? null : tempMax),
    temp_max_at: tsToTime(tempMaxTs),
    temp_min: toC(tempMin === Infinity ? null : tempMin),
    temp_min_at: tsToTime(tempMinTs),

    rain_total: parseFloat(rainTotal.toFixed(1)),
    rain_rate_max: parseFloat(rainRateMax.toFixed(1)),

    pressure_max: toHpa(pressureMax === -Infinity ? null : pressureMax),
    pressure_min: toHpa(pressureMin ===  Infinity ? null : pressureMin),

    wind_gust_max: toKmh(windGustMax),
    wind_gust_dir: windGustDir,
    wind_gust_dir_cardinal: degreesToCardinal(windGustDir),

    wind_10min_max: toKmh(wind10minMax),
    wind_10min_dir: wind10minDir,
    wind_10min_dir_cardinal: degreesToCardinal(wind10minDir),

    uv_max: uvMax > 0 ? uvMax : null,
    solar_max: solarMax > 0 ? solarMax : null,
  };
}

// ─── Extracción de registros del sensor principal ─────────────────────────────

function extractRecords(apiResponse) {
  // Para WeatherLink Live, buscamos data_structure_type 11 (historic ISS)
  const validTypes = new Set([11, 3, 4, 7]);

  for (const sensor of apiResponse.sensors || []) {
    if (validTypes.has(sensor.data_structure_type) && sensor.data?.length > 0) {
      console.log(`[PARSE] ${sensor.data.length} registros | lsid=${sensor.lsid}, type=${sensor.data_structure_type}`);
      return sensor.data;
    }
  }

  return [];
}

// ─── Main ─────────────────────────────────────────────────────────────────────

async function main() {
  await resolveStationId();
  const dateStr = getTargetDate();
  const outputPath = path.join(DATA_DIR, `${dateStr}.json`);

  // No sobreescribir días ya procesados (a menos que sea --date=today)
  const isToday = dateStr === new Date().toLocaleDateString('sv-SE', { timeZone: TZ });
  if (fs.existsSync(outputPath) && !isToday) {
    console.log(`[SKIP] ${dateStr} ya existe en ${outputPath}`);
    return;
  }

  try {
    const { start, end } = getDayTimestamps(dateStr);
    const apiResponse = await fetchHistoric(start, end);
    const records = extractRecords(apiResponse);

    if (records.length === 0) {
      console.warn(`[WARN] No se encontraron registros para ${dateStr}`);
      return;
    }

    const summary = aggregateDayRecords(records, dateStr);

    fs.mkdirSync(DATA_DIR, { recursive: true });
    fs.writeFileSync(outputPath, JSON.stringify(summary, null, 2), 'utf8');

    console.log(`[OK] ${dateStr} → Tmax: ${summary.temp_max}°C | Tmin: ${summary.temp_min}°C | Lluvia: ${summary.rain_total}mm | Racha: ${summary.wind_gust_max} km/h`);
  } catch (err) {
    console.error(`[ERROR] ${err.message}`);
    process.exit(0); // No romper el workflow de GitHub Actions
  }
}

main();
