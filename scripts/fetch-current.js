/**
 * fetch-current.js
 * Obtiene las condiciones actuales de la WeatherLink v2 API
 * y escribe data/current.json y data/today.json
 *
 * Uso: node scripts/fetch-current.js
 *      node scripts/fetch-current.js --dry-run  (solo muestra la respuesta, no escribe)
 */

import 'dotenv/config';
import fetch from 'node-fetch';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DATA_DIR = path.join(__dirname, '..', 'data');
const DRY_RUN = process.argv.includes('--dry-run');

// ─── Configuración ────────────────────────────────────────────────────────────

const API_KEY = process.env.WEATHERLINK_API_KEY;
const API_SECRET = process.env.WEATHERLINK_API_SECRET;
let STATION_ID = process.env.WEATHERLINK_STATION_ID;

if (!API_KEY || !API_SECRET) {
  console.error('[ERROR] Faltan WEATHERLINK_API_KEY o WEATHERLINK_API_SECRET en el .env');
  process.exit(1);
}

/**
 * Auto-descubre el station_id numérico llamando a /v2/stations.
 * Útil cuando solo se conoce el device_id (MAC) del hardware.
 */
async function resolveStationId() {
  if (STATION_ID) return; // ya lo tenemos
  console.log('[SETUP] WEATHERLINK_STATION_ID no configurado — auto-descubriendo...');
  const url = `https://api.weatherlink.com/v2/stations?api-key=${API_KEY}`;
  const res = await fetch(url, { headers: { 'X-Api-Secret': API_SECRET } });
  if (!res.ok) throw new Error(`No se pudo listar estaciones: ${res.status} ${await res.text()}`);
  const json = await res.json();
  const stations = json.stations || [];
  if (stations.length === 0) throw new Error('La cuenta no tiene estaciones asociadas');
  STATION_ID = String(stations[0].station_id);
  console.log(`[SETUP] Estación encontrada: "${stations[0].station_name}" → station_id=${STATION_ID}`);
  console.log('[SETUP] Añade WEATHERLINK_STATION_ID=' + STATION_ID + ' a tu .env para evitar esta llamada extra');
}

// ─── Conversiones de unidades ─────────────────────────────────────────────────

const toC = (f) => f != null ? parseFloat(((f - 32) * 5 / 9).toFixed(1)) : null;
const toHpa = (inHg) => inHg != null ? parseFloat((inHg * 33.8639).toFixed(1)) : null;
const toKmh = (mph) => mph != null ? parseFloat((mph * 1.60934).toFixed(1)) : null;
const toMm = (inch) => inch != null ? parseFloat((inch * 25.4).toFixed(1)) : null;
const toMmh = (inh) => inh != null ? parseFloat((inh * 25.4).toFixed(1)) : null;

/**
 * Convierte grados a punto cardinal (16 direcciones)
 * @param {number} deg - grados (0-360)
 * @returns {string} - ej: "NNE", "WSW"
 */
function degreesToCardinal(deg) {
  if (deg == null) return '—';
  const dirs = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
  return dirs[Math.round(deg / 22.5) % 16];
}

/**
 * Formatea una hora a partir de un timestamp Unix
 * @param {number} ts - Unix timestamp (segundos)
 * @returns {string} - ej: "14:35"
 */
function tsToTime(ts) {
  if (!ts) return null;
  return new Date(ts * 1000).toLocaleTimeString('es-ES', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: process.env.TZ || 'Europe/Madrid'
  });
}

// ─── Llamada a la API ─────────────────────────────────────────────────────────

async function fetchCurrentConditions() {
  const url = `https://api.weatherlink.com/v2/current/${STATION_ID}?api-key=${API_KEY}`;

  console.log(`[FETCH] GET /v2/current/${STATION_ID}`);

  const response = await fetch(url, {
    headers: { 'X-Api-Secret': API_SECRET }
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(`API error ${response.status}: ${text}`);
  }

  return response.json();
}

// ─── Parseo de la respuesta ───────────────────────────────────────────────────

/**
 * Extrae los datos del sensor ISS del WeatherLink Live
 * El sensor principal suele ser data_structure_type 10 (current, WLL ISS)
 */
function parseCurrentData(apiResponse) {
  // Buscar el sensor con data de condiciones actuales (type 10 = WLL Current, type 1/2 = WL IP)
  const validTypes = new Set([10, 1, 2, 6]);
  let sensorData = null;

  for (const sensor of apiResponse.sensors || []) {
    if (validTypes.has(sensor.data_structure_type) && sensor.data?.length > 0) {
      sensorData = sensor.data[0];
      console.log(`[PARSE] Usando sensor lsid=${sensor.lsid}, type=${sensor.data_structure_type}`);
      break;
    }
  }

  if (!sensorData) {
    throw new Error('No se encontraron datos de sensor válidos en la respuesta');
  }

  const now = {
    ts: sensorData.ts || Math.floor(Date.now() / 1000),
    updated_at: new Date().toISOString(),

    // Temperatura
    temp: toC(sensorData.temp_out ?? sensorData.temp),
    temp_feel: toC(sensorData.heat_index_out ?? sensorData.wind_chill ?? sensorData.temp_out),
    hum: sensorData.hum ?? null,
    dew_point: toC(sensorData.dew_point_out ?? sensorData.dew_point),

    // Presión
    pressure: toHpa(sensorData.bar),
    pressure_trend: sensorData.bar_trend ?? null,

    // Viento
    wind_speed: toKmh(sensorData.wind_speed_avg ?? sensorData.wind_speed),
    wind_dir: sensorData.wind_dir ?? null,
    wind_dir_cardinal: degreesToCardinal(sensorData.wind_dir),
    wind_gust: toKmh(sensorData.wind_speed_hi_last_2_min ?? sensorData.wind_speed_hi ?? sensorData.wind_speed),

    // Lluvia
    rain_rate: toMmh(sensorData.rain_rate_hi_last_15_min_clicks != null
      ? sensorData.rain_rate_last * 0.2  // clicks → mm aproximado según resolución del pluviómetro
      : sensorData.rain_rate_hi_mm ?? 0),
    rain_today: toMm(sensorData.rainfall_day_in ?? sensorData.rainfall_in ?? 0),

    // Solar & UV
    uv: sensorData.uv_index ?? null,
    solar: sensorData.solar_rad ?? null,
  };

  // Extremos del día (si están disponibles en la respuesta current)
  const today = {
    date: new Date().toLocaleDateString('sv-SE', { timeZone: process.env.TZ || 'Europe/Madrid' }),
    updated_at: new Date().toISOString(),

    temp_max: toC(sensorData.temp_out_day_hi ?? sensorData.temp_hi),
    temp_max_at: tsToTime(sensorData.temp_out_day_hi_at ?? sensorData.temp_hi_at),
    temp_min: toC(sensorData.temp_out_day_lo ?? sensorData.temp_lo),
    temp_min_at: tsToTime(sensorData.temp_out_day_lo_at ?? sensorData.temp_lo_at),

    rain_total: toMm(sensorData.rainfall_day_in ?? sensorData.rainfall_in ?? 0),
    rain_rate_max: toMmh(sensorData.rain_rate_hi_day_mm ?? null),

    pressure_max: toHpa(sensorData.bar_day_hi ?? null),
    pressure_min: toHpa(sensorData.bar_day_lo ?? null),

    wind_gust_max: toKmh(sensorData.wind_speed_hi_day ?? null),
    wind_gust_dir: sensorData.wind_dir_at_hi_speed_day ?? null,
    wind_gust_dir_cardinal: degreesToCardinal(sensorData.wind_dir_at_hi_speed_day),

    wind_10min_max: toKmh(sensorData.wind_speed_hi_last_10_min ?? null),
    wind_10min_dir: sensorData.wind_dir_at_hi_speed_last_10_min ?? null,
    wind_10min_dir_cardinal: degreesToCardinal(sensorData.wind_dir_at_hi_speed_last_10_min),

    uv_max: sensorData.uv_index_day_hi ?? null,
    solar_max: sensorData.solar_rad_day_hi ?? null,
  };

  return { now, today };
}

// ─── Escritura de archivos ────────────────────────────────────────────────────

function writeJson(filePath, data) {
  if (DRY_RUN) {
    console.log(`[DRY-RUN] Escribiría ${filePath}:`);
    console.log(JSON.stringify(data, null, 2));
    return;
  }
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, JSON.stringify(data, null, 2), 'utf8');
  console.log(`[WRITE] ${filePath}`);
}

// ─── Main ─────────────────────────────────────────────────────────────────────

async function main() {
  try {
    await resolveStationId();
    const apiResponse = await fetchCurrentConditions();
    const { now, today } = parseCurrentData(apiResponse);

    writeJson(path.join(DATA_DIR, 'current.json'), now);
    writeJson(path.join(DATA_DIR, 'today.json'), today);

    console.log(`[OK] Temp: ${now.temp}°C | Hum: ${now.hum}% | Pres: ${now.pressure} hPa | Viento: ${now.wind_speed} km/h`);
  } catch (err) {
    console.error(`[ERROR] ${err.message}`);
    // No salir con código de error para que GitHub Actions no falle el workflow
    // si hay un fallo puntual de red — simplemente no sobreescribe el JSON anterior
    process.exit(0);
  }
}

main();
