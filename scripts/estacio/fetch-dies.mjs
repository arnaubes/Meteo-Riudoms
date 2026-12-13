/**
 * fetch-dies.mjs — Resum diari complet per al llibre Excel de l'estació de Riudoms.
 *
 * Per a cada dia (hora local Europe/Madrid) que encara no tingui fitxer:
 *   1. Demana /v2/historic a WeatherLink (trossos de ≤ 24 h).
 *   2. Desa la resposta crua comprimida a data/estacio/raw/AAAA-MM-DD.json.gz
 *      (permet recalcular-ho tot en el futur sense tornar a cridar l'API).
 *   3. Desa el resum diari a data/estacio/diari/AAAA-MM-DD.json amb les
 *      mateixes variables que els fulls mensuals de l'Excel.
 *   4. Escriu data/estacio/estat.json amb el resultat de l'execució
 *      (així es pot diagnosticar sense accedir als logs d'Actions).
 *
 * Ús:
 *   node scripts/estacio/fetch-dies.mjs                    # dies que falten dels darrers 10 dies
 *   node scripts/estacio/fetch-dies.mjs --since=2026-07-18 # tots els que falten des d'aquesta data
 *   node scripts/estacio/fetch-dies.mjs --date=2026-12-12 --force
 *
 * No necessita dependències (Node ≥ 18, fetch natiu).
 */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const OUT = path.join(ROOT, 'data', 'estacio');
const DIR_DIARI = path.join(OUT, 'diari');
const DIR_RAW = path.join(OUT, 'raw');
const TZ = 'Europe/Madrid';

const { WEATHERLINK_API_KEY: KEY, WEATHERLINK_API_SECRET: SECRET, WEATHERLINK_STATION_ID: STATION } = process.env;

const args = Object.fromEntries(process.argv.slice(2).map(a => {
  const [k, v] = a.replace(/^--/, '').split('=');
  return [k, v ?? true];
}));

const estat = { execucio_utc: new Date().toISOString(), ok: [], buits: [], errors: [], avisos: [] };
const desaEstat = () => {
  fs.mkdirSync(OUT, { recursive: true });
  fs.writeFileSync(path.join(OUT, 'estat.json'), JSON.stringify(estat, null, 2));
};

// ─── Dates en hora local ─────────────────────────────────────────────────────
const localDate = (d = new Date()) => d.toLocaleDateString('sv-SE', { timeZone: TZ });
const addDays = (iso, n) => {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
/** Unix ts de les 00:00 locals (Europe/Madrid) d'un dia AAAA-MM-DD. */
function midnightTs(iso) {
  const guess = Date.parse(`${iso}T00:00:00Z`) / 1000;
  for (const off of [3600, 7200]) {            // CET o CEST
    const ts = guess - off;
    const p = new Date(ts * 1000).toLocaleString('sv-SE', { timeZone: TZ });
    if (p.startsWith(`${iso} 00:00`)) return ts;
  }
  throw new Error(`No puc calcular la mitjanit local de ${iso}`);
}

// ─── Conversions (l'API retorna unitats imperials) ───────────────────────────
const r1 = x => (x == null || Number.isNaN(x) ? null : Math.round(x * 10) / 10);
const fToC = f => (f == null ? null : (f - 32) * 5 / 9);
const mphToKmh = m => (m == null ? null : m * 1.609344);
const toHpa = b => (b == null ? null : b > 100 ? b : b * 33.8639);   // inHg → hPa si cal
const CARD = ['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSO','SO','OSO','O','ONO','NO','NNO'];
const card = deg => (deg == null ? null : CARD[Math.round((((deg % 360) + 360) % 360) / 22.5) % 16]);

const asDeg = v => v;   // l'API v2 retorna graus (0-360)

const pick = (rec, names) => {
  for (const n of names) if (rec[n] != null && !Number.isNaN(rec[n])) return rec[n];
  return null;
};

// ─── API ─────────────────────────────────────────────────────────────────────
async function historic(start, end) {
  const url = `https://api.weatherlink.com/v2/historic/${STATION}?api-key=${KEY}&start-timestamp=${start}&end-timestamp=${end}`;
  for (let intent = 1; intent <= 3; intent++) {
    const res = await fetch(url, { headers: { 'X-Api-Secret': SECRET } });
    if (res.ok) return res.json();
    const txt = (await res.text()).slice(0, 300);
    if (res.status === 429 || res.status >= 500) { await sleep(3000 * intent); continue; }
    const e = new Error(`HTTP ${res.status}: ${txt}`);
    e.status = res.status;
    throw e;
  }
  throw new Error('HTTP: massa reintents');
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function fetchDay(iso) {
  const t0 = midnightTs(iso), t1 = midnightTs(addDays(iso, 1));
  const parts = [];
  for (let s = t0; s < t1; s += 86400) {
    parts.push(await historic(s, Math.min(s + 86400, t1)));
    await sleep(700);
  }
  return { start: t0, end: t1, parts };
}

// ─── Agregació ───────────────────────────────────────────────────────────────
function resum(iso, raw) {
  // Uneix tots els registres de tots els sensors per marca de temps
  const byTs = new Map();
  const tipus = new Set();
  for (const part of raw.parts) {
    for (const s of part.sensors || []) {
      tipus.add(`${s.sensor_type}/${s.data_structure_type}`);
      for (const rec of s.data || []) {
        if (rec.ts == null || rec.ts <= raw.start || rec.ts > raw.end) continue;
        byTs.set(rec.ts, Object.assign(byTs.get(rec.ts) || {}, rec));
      }
    }
  }
  const recs = [...byTs.values()].sort((a, b) => a.ts - b.ts);
  if (!recs.length) return null;

  const vals = (names, fn = x => x) => recs.map(r => fn(pick(r, names))).filter(v => v != null);
  const max = a => (a.length ? Math.max(...a) : null);
  const min = a => (a.length ? Math.min(...a) : null);
  const mean = a => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : null);

  const tHi = vals(['temp_hi', 'temp_out_hi', 'temp_max'], fToC);
  const tLo = vals(['temp_lo', 'temp_out_lo', 'temp_min'], fToC);
  const tAvg = vals(['temp_avg', 'temp_out', 'temp_last', 'temp'], fToC);
  const hHi = vals(['hum_hi', 'hum_out_hi', 'hum_max']);
  const hLo = vals(['hum_lo', 'hum_out_lo', 'hum_min']);
  const hAny = vals(['hum_last', 'hum_out', 'hum']);
  const rain = vals(['rainfall_mm']);
  const rainIn = vals(['rainfall_in']).map(x => x * 25.4);
  const rate = vals(['rain_rate_hi_mm']).concat(vals(['rain_rate_hi_in']).map(x => x * 25.4));
  const wAvg = vals(['wind_speed_avg'], mphToKmh);
  const pHi = vals(['bar_hi', 'bar_sea_level_hi', 'bar_max'], toHpa);
  const pLo = vals(['bar_lo', 'bar_sea_level_lo', 'bar_min'], toHpa);
  const pAny = vals(['bar_sea_level', 'bar', 'bar_last', 'bar_absolute'], toHpa);
  const thwHi = vals(['thw_index_hi', 'thw_hi'], fToC);
  const thwLo = vals(['thw_index_lo', 'thw_lo'], fToC);

  // Ratxa màxima i la seva direcció
  let gust = null, gustDir = null;
  for (const r of recs) {
    const g = pick(r, ['wind_speed_hi', 'wind_gust', 'wind_speed_hi_last_10_min']);
    if (g != null && (gust == null || g > gust)) {
      gust = g;
      gustDir = asDeg(pick(r, ['wind_speed_hi_dir', 'wind_dir_of_hi', 'wind_dir_at_hi_speed_last_10_min']));
    }
  }
  // Direcció dominant: moda dels 16 sectors de la direcció predominant de cada registre
  const sect = new Array(16).fill(0);
  for (const r of recs) {
    const d = asDeg(pick(r, ['wind_dir_of_prevail', 'wind_dir_of_dominant', 'wind_dir_last', 'wind_dir']));
    const v = pick(r, ['wind_speed_avg']) ?? 0;
    if (d != null && v > 0) sect[Math.round((((d % 360) + 360) % 360) / 22.5) % 16] += 1;
  }
  const domIdx = sect.some(x => x > 0) ? sect.indexOf(Math.max(...sect)) : null;

  const rainTotal = rain.length ? rain.reduce((a, b) => a + b, 0) : rainIn.length ? rainIn.reduce((a, b) => a + b, 0) : null;
  const intervalMin = recs.length > 1 ? Math.round((recs[recs.length - 1].ts - recs[0].ts) / 60 / (recs.length - 1)) : null;
  const esperats = intervalMin ? Math.round((raw.end - raw.start) / 60 / intervalMin) : null;

  const out = {
    data: iso,
    tmax: r1(max(tHi.length ? tHi : tAvg)),
    tmin: r1(min(tLo.length ? tLo : tAvg)),
    tmed: r1(mean(tAvg)),
    hrmax: r1(max(hHi.length ? hHi : hAny)),
    hrmin: r1(min(hLo.length ? hLo : hAny)),
    prec: rainTotal == null ? null : r1(rainTotal),
    int_max: rate.length ? r1(max(rate)) : null,
    ratxa: r1(mphToKmh(gust)),
    vel_mitjana: r1(mean(wAvg)),
    dir_ratxa: gustDir == null ? null : Math.round(gustDir),
    dir_dominant: domIdx == null ? null : CARD[domIdx],
    pmax: r1(max(pHi.length ? pHi : pAny)),
    pmin: r1(min(pLo.length ? pLo : pAny)),
    thw_max: r1(max(thwHi)),
    thw_min: r1(min(thwLo)),
    _qualitat: {
      registres: recs.length,
      registres_esperats: esperats,
      interval_min: intervalMin,
      complet: esperats ? recs.length >= 0.9 * esperats : false,
      sensors: [...tipus],
    },
  };
  return out;
}

// ─── Main ────────────────────────────────────────────────────────────────────
async function main() {
  if (!KEY || !SECRET || !STATION) {
    estat.errors.push('Falten els secrets WEATHERLINK_API_KEY / WEATHERLINK_API_SECRET / WEATHERLINK_STATION_ID');
    desaEstat();
    console.error(estat.errors[0]);
    process.exit(1);
  }
  fs.mkdirSync(DIR_DIARI, { recursive: true });
  fs.mkdirSync(DIR_RAW, { recursive: true });

  const avui = localDate();
  const ahir = addDays(avui, -1);
  let dies = [];
  if (args.date) dies = [args.date];
  else {
    const since = args.since || addDays(avui, -10);
    for (let d = since; d <= ahir; d = addDays(d, 1)) dies.push(d);
  }
  const maxDies = Number(args.max || 400);

  let fets = 0;
  for (const iso of dies) {
    const f = path.join(DIR_DIARI, `${iso}.json`);
    if (fs.existsSync(f) && !args.force) {
      // Reintenta dies incomplets dels darrers 3 dies
      const prev = JSON.parse(fs.readFileSync(f, 'utf8'));
      if (prev._qualitat?.complet || iso < addDays(avui, -3)) continue;
    }
    if (fets++ >= maxDies) break;
    try {
      const raw = await fetchDay(iso);
      fs.writeFileSync(path.join(DIR_RAW, `${iso}.json.gz`), zlib.gzipSync(JSON.stringify(raw)));
      const s = resum(iso, raw);
      if (!s) { estat.buits.push(iso); console.warn(`[BUIT] ${iso}: cap registre`); continue; }
      fs.writeFileSync(f, JSON.stringify(s, null, 2));
      estat.ok.push(iso);
      if (!s._qualitat.complet) estat.avisos.push(`${iso}: dia incomplet (${s._qualitat.registres}/${s._qualitat.registres_esperats})`);
      console.log(`[OK] ${iso} Tmàx ${s.tmax} Tmín ${s.tmin} Prec ${s.prec} Ratxa ${s.ratxa} (${s._qualitat.registres} reg.)`);
    } catch (e) {
      estat.errors.push(`${iso}: ${e.message}`);
      console.error(`[ERROR] ${iso}: ${e.message}`);
      if (e.status === 401 || e.status === 403) break;   // credencials o pla sense històric: no cal seguir
    }
  }
  estat.darrer_dia_disponible = fs.readdirSync(DIR_DIARI).filter(n => n.endsWith('.json')).sort().pop()?.slice(0, 10) ?? null;
  desaEstat();
}

main().catch(e => { estat.errors.push(e.message); desaEstat(); console.error(e); process.exit(1); });
