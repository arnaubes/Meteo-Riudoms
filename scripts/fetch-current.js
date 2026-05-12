/**
 * fetch-current.js
 * Obtiene las condiciones actuales de la WeatherLink v2 API
 * y escribe data/current.json y data/today.json
 */

import 'dotenv/config';
import fetch from 'node-fetch';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DATA_DIR = path.join(__dirname, '..', 'data');
const DRY_RUN = process.argv.includes('--dry-run');

const API_KEY = process.env.WEATHERLINK_API_KEY;
const API_SECRET = process.env.WEATHERLINK_API_SECRET;
let STATION_ID = process.env.WEATHERLINK_STATION_ID;

if (!API_KEY || !API_SECRET) {
  console.error('[ERROR] Faltan WEATHERLINK_API_KEY o WEATHERLINK_API_SECRET');
  process.exit(1);
}

async function resolveStationId() {
  if (STATION_ID) return;
  const res = await fetch(`https://api.weatherlink.com/v2/stations?api-key=${API_KEY}`, {
    headers: { 'X-Api-Secret': API_SECRET }
  });
  const json = await res.json();
  STATION_ID = String(json.stations[0].station_id);
  console.log(`[SETUP] station_id=${STATION_ID}`);
}

const toC   = (f)    => f    != null ? parseFloat(((f - 32) * 5 / 9).toFixed(1))  : null;
const toHpa = (inHg) => inHg != null ? parseFloat((inHg * 33.8639).toFixed(1))    : null;
const toKmh = (mph)  => mph  != null ? parseFloat((mph * 1.60934).toFixed(1))     : null;
const toMm  = (inch) => inch != null ? parseFloat((inch * 25.4).toFixed(1))       : null;
const toMmh = (inh)  => inh  != null ? parseFloat((inh * 25.4).toFixed(1))        : null;

function degreesToCardinal(deg) {
  if (deg == null) return '—';
  const dirs = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
  return dirs[Math.round(deg / 22.5) % 16];
}

function tsToTime(ts) {
  if (!ts) return null;
  return new Date(ts * 1000).toLocaleTimeString('es-ES', {
    hour: '2-digit', minute: '2-digit',
    timeZone: process.env.TZ || 'Europe/Madrid'
  });
}

async function fetchCurrentConditions() {
  const url = `https://api.weatherlink.com/v2/current/${STATION_ID}?api-key=${API_KEY}`;
  console.log(`[FETCH] GET /v2/current/${STATION_ID}`);
  const response = await fetch(url, { headers: { 'X-Api-Secret': API_SECRET } });
  if (!response.ok) throw new Error(`API error ${response.status}: ${await response.text()}`);
  return response.json();
}

function parseCurrentData(apiResponse) {
  // Log all sensors to diagnose structure types
  console.log('[DEBUG] Sensors found:');
  for (const sensor of apiResponse.sensors || []) {
    const keys = sensor.data?.[0] ? Object.keys(sensor.data[0]).slice(0, 8).join(', ') : 'no data';
    console.log(`  lsid=${sensor.lsid} type=${sensor.data_structure_type} records=${sensor.data?.length ?? 0} fields: ${keys}`);
  }

  // Try all sensors with data, pick the one with temperature
  let sensorData = null;
  let chosenType = null;

  for (const sensor of apiResponse.sensors || []) {
    const d = sensor.data?.[0];
    if (!d) continue;
    // Look for any sensor that has temperature-like data
    if (d.temp != null || d.temp_out != null || d.temp_in != null) {
      sensorData = d;
      chosenType = sensor.data_structure_type;
      console.log(`[PARSE] Using sensor lsid=${sensor.lsid} type=${sensor.data_structure_type}`);
      break;
    }
  }

  // Fallback: use the first sensor with any data
  if (!sensorData) {
    for (const sensor of apiResponse.sensors || []) {
      if (sensor.data?.length > 0) {
        sensorData = sensor.data[0];
        chosenType = sensor.data_structure_type;
        console.log(`[PARSE] Fallback sensor lsid=${sensor.lsid} type=${sensor.data_structure_type}`);
        break;
      }
    }
  }

  if (!sensorData) throw new Error('No sensor data found in API response');

  // Normalize field names — Console uses different names than WLL
  const tempRaw  = sensorData.temp_out ?? sensorData.temp ?? sensorData.temp_in;
  const humRaw   = sensorData.hum_out  ?? sensorData.hum  ?? sensorData.hum_in;
  const dewRaw   = sensorData.dew_point_out ?? sensorData.dew_point;
  const barRaw   = sensorData.bar_sea_level ?? sensorData.bar_absolute ?? sensorData.bar;
  const windSpd  = sensorData.wind_speed_avg_last_1_min ?? sensorData.wind_speed_avg ?? sensorData.wind_speed_last ?? sensorData.wind_speed;
  const windDir  = sensorData.wind_dir_last ?? sensorData.wind_dir_scalar_avg_last_1_min ?? sensorData.wind_dir;
  const windGust = sensorData.wind_speed_hi_last_2_min ?? sensorData.wind_speed_hi ?? sensorData.wind_run;
  const rainRate = sensorData.rain_rate_last_mm ?? sensorData.rain_rate_hi_mm ?? (sensorData.rain_rate_last != null ? toMmh(sensorData.rain_rate_last) : 0);
  const rainDay  = sensorData.rainfall_day_mm ?? sensorData.rainfall_year_mm ?? toMm(sensorData.rainfall_day_in ?? sensorData.rainfall_in);
  const uvIdx    = sensorData.uv_index ?? null;
  const solarRad = sensorData.solar_rad ?? null;

  console.log(`[VALUES] temp=${tempRaw} hum=${humRaw} bar=${barRaw} wind=${windSpd} rain_day=${rainDay}`);

  const now = {
    ts: sensorData.ts || Math.floor(Date.now() / 1000),
    updated_at: new Date().toISOString(),
    temp: toC(tempRaw),
    temp_feel: toC(sensorData.heat_index_out ?? sensorData.heat_index ?? sensorData.wind_chill ?? tempRaw),
    hum: humRaw ?? null,
    dew_point: toC(dewRaw),
    pressure: toHpa(barRaw),
    pressure_trend: sensorData.bar_trend ?? null,
    wind_speed: toKmh(windSpd),
    wind_dir: windDir ?? null,
    wind_dir_cardinal: degreesToCardinal(windDir),
    wind_gust: toKmh(windGust),
    rain_rate: typeof rainRate === 'number' && rainRate < 1000 ? rainRate : 0,
    rain_today: rainDay ?? 0,
    uv: uvIdx,
    solar: solarRad,
  };

  const today = {
    date: new Date().toLocaleDateString('sv-SE', { timeZone: process.env.TZ || 'Europe/Madrid' }),
    updated_at: new Date().toISOString(),
    temp_max: toC(sensorData.temp_out_day_hi ?? sensorData.temp_day_hi ?? sensorData.temp_hi),
    temp_max_at: tsToTime(sensorData.temp_out_day_hi_at ?? sensorData.temp_day_hi_at ?? sensorData.temp_hi_at),
    temp_min: toC(sensorData.temp_out_day_lo ?? sensorData.temp_day_lo ?? sensorData.temp_lo),
    temp_min_at: tsToTime(sensorData.temp_out_day_lo_at ?? sensorData.temp_day_lo_at ?? sensorData.temp_lo_at),
    rain_total: rainDay ?? 0,
    rain_rate_max: toMmh(sensorData.rain_rate_hi_day_mm ?? sensorData.rain_rate_hi_mm ?? null),
    pressure_max: toHpa(sensorData.bar_day_hi ?? null),
    pressure_min: toHpa(sensorData.bar_day_lo ?? null),
    wind_gust_max: toKmh(sensorData.wind_speed_hi_day ?? sensorData.wind_speed_hi ?? null),
    wind_gust_dir: sensorData.wind_dir_at_hi_speed_day ?? sensorData.wind_dir_of_hi ?? null,
    wind_gust_dir_cardinal: degreesToCardinal(sensorData.wind_dir_at_hi_speed_day ?? sensorData.wind_dir_of_hi),
    wind_10min_max: toKmh(sensorData.wind_speed_hi_last_10_min ?? null),
    wind_10min_dir: sensorData.wind_dir_at_hi_speed_last_10_min ?? null,
    wind_10min_dir_cardinal: degreesToCardinal(sensorData.wind_dir_at_hi_speed_last_10_min),
    uv_max: sensorData.uv_index_day_hi ?? null,
    solar_max: sensorData.solar_rad_day_hi ?? null,
  };

  return { now, today };
}

function writeJson(filePath, data) {
  if (DRY_RUN) {
    console.log(`[DRY-RUN] ${filePath}:`);
    console.log(JSON.stringify(data, null, 2));
    return;
  }
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, JSON.stringify(data, null, 2), 'utf8');
  console.log(`[WRITE] ${filePath}`);
}

async function main() {
  try {
    await resolveStationId();
    const apiResponse = await fetchCurrentConditions();
    const { now, today } = parseCurrentData(apiResponse);
    writeJson(path.join(DATA_DIR, 'current.json'), now);
    writeJson(path.join(DATA_DIR, 'today.json'), today);
    console.log(`[OK] Temp: ${now.temp}°C | Hum: ${now.hum}% | Pres: ${now.pressure} hPa | Vent: ${now.wind_speed} km/h`);
  } catch (err) {
    console.error(`[ERROR] ${err.message}`);
    process.exit(0);
  }
}

main();
