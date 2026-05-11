# CLAUDE.md — Instrucciones para Claude Code
## Estació Meteorològica Riudoms · Dashboard v2.0

Este archivo guía a Claude Code en el desarrollo del proyecto.
Lee este archivo completo antes de tocar cualquier código.

---

## Contexto del proyecto

Dashboard web estático de la estación meteorológica Davis (WeatherLink Live + Consola 6313)
ubicada en Riudoms (Tarragona, Cataluña). Coordenadas: 41.1548° N, 1.0455° E. Altitud: ~130m.

Los datos vienen exclusivamente de la **WeatherLink v2 API** de Davis Instruments.
El HTML es estático (GitHub Pages), los datos los sirven archivos JSON pre-generados
por GitHub Actions. **Nunca** exponer las API Keys en el código front-end.

---

## Estructura del repositorio

```
riudoms-meteo/
├── CLAUDE.md                        ← Este archivo (instrucciones para Claude Code)
├── README.md                        ← Documentación pública del proyecto
├── package.json                     ← Dependencias Node.js para los scripts
├── .env.example                     ← Plantilla de variables de entorno
├── .gitignore
│
├── .github/
│   └── workflows/
│       ├── fetch-current.yml        ← Cron cada 15 min → data/current.json + data/today.json
│       └── fetch-daily.yml          ← Cron 23:55 cada noche → data/daily/YYYY-MM-DD.json
│
├── scripts/
│   ├── fetch-current.js             ← Llama a /v2/current, escribe data/current.json
│   ├── fetch-daily.js               ← Llama a /v2/historic (día completo), escribe daily JSON
│   └── backfill.js                  ← Rellena histórico masivo (ejecutar una sola vez)
│
├── data/
│   ├── current.json                 ← Condiciones actuales (sobreescrito c/15 min)
│   ├── today.json                   ← Extremos del día actual (sobreescrito c/15 min)
│   └── daily/
│       └── YYYY-MM-DD.json          ← Un archivo por día (nunca se sobreescriben)
│
├── index.html                       ← Dashboard principal
├── css/
│   └── style.css                    ← Estilos separados para mantenibilidad
└── js/
    ├── app.js                       ← Lógica principal, inicialización
    ├── charts.js                    ← Toda la lógica de Chart.js
    ├── table.js                     ← Tabla histórica diaria
    ├── gauges.js                    ← Gauges SVG circulares
    ├── windrose.js                  ← Rosa de los vientos
    └── astronomy.js                 ← Cálculos sol/luna (sin API externa)
```

---

## Variables de entorno necesarias

Crear `.env` (nunca commitear, está en .gitignore):
```
WEATHERLINK_API_KEY=tu_api_key_aqui
WEATHERLINK_API_SECRET=tu_api_secret_aqui
WEATHERLINK_STATION_ID=tu_station_id_aqui
```

En GitHub: Settings → Secrets and variables → Actions → New repository secret
- `WEATHERLINK_API_KEY`
- `WEATHERLINK_API_SECRET`
- `WEATHERLINK_STATION_ID`

---

## API WeatherLink v2 — Referencia rápida

### Autenticación
```
GET https://api.weatherlink.com/v2/{endpoint}?api-key={API_KEY}
Header: X-Api-Secret: {API_SECRET}
```

### Endpoints que usamos
```
GET /v2/current/{station-id}              → Condiciones actuales
GET /v2/historic/{station-id}             → Histórico (máx 86400s = 24h por llamada)
  Params: start-timestamp, end-timestamp  (Unix timestamps)
GET /v2/stations                          → Listar estaciones (para obtener station-id)
```

### ⚠️ Límites importantes
- Máximo 24 horas por llamada histórica (86.400 segundos)
- Rate limit: 300 llamadas/hora, 2 llamadas/segundo
- Histórico solo disponible con suscripción Pro o Pro+

### Conversiones de unidades (la API devuelve unidades imperiales)
```javascript
const toC = f => ((f - 32) * 5/9).toFixed(1)           // °F → °C
const toHpa = inHg => (inHg * 33.8639).toFixed(1)       // inHg → hPa
const toKmh = mph => (mph * 1.60934).toFixed(1)         // mph → km/h
const toMmh = inH => (inH * 25.4).toFixed(1)            // in/h → mm/h
const toMm = inch => (inch * 25.4).toFixed(1)           // in → mm
```

### Campos clave del sensor WeatherLink Live (data_structure_type: 10 = current, 11 = historic)

**Temperatura & humedad**
- `temp_out` → temperatura actual
- `temp_out_hi` → máxima del periodo
- `temp_out_lo` → mínima del periodo
- `hum` → humedad relativa (%)
- `dew_point_out` → punto de rocío

**Presión**
- `bar` → presión actual
- `bar_hi` → presión máxima del periodo  *(solo en historic, type 11)*
- `bar_lo` → presión mínima del periodo  *(solo en historic, type 11)*

**Lluvia**
- `rainfall_mm` → lluvia acumulada del periodo
- `rain_rate_hi_mm` → intensidad máxima (mm/h)

**Viento**
- `wind_speed_avg` → velocidad media
- `wind_speed_hi` → racha máxima (2 min)
- `wind_dir_of_hi` → dirección de la racha máxima (grados)
- `wind_speed_hi_last_10_min` → velocidad máxima 10-minutal
- `wind_dir_at_hi_speed_last_10_min` → dirección a vel. máx 10-min

**Solar & UV**
- `uv_index_hi` → UV máximo del periodo
- `solar_rad_hi` → radiación solar máxima (W/m²)

---

## Formato de los JSON de datos

### `data/current.json`
```json
{
  "ts": 1715432100,
  "updated_at": "2026-05-11T14:15:00Z",
  "temp": 22.4,
  "temp_feel": 21.1,
  "hum": 61,
  "dew_point": 14.6,
  "pressure": 1013.2,
  "pressure_trend": 0.3,
  "wind_speed": 12.3,
  "wind_dir": 245,
  "wind_dir_cardinal": "WSW",
  "wind_gust": 18.7,
  "rain_rate": 0,
  "rain_today": 3.2,
  "uv": 4,
  "solar": 512
}
```

### `data/today.json`
```json
{
  "date": "2026-05-11",
  "updated_at": "2026-05-11T14:15:00Z",
  "temp_max": 27.3,
  "temp_max_at": "15:20",
  "temp_min": 14.1,
  "temp_min_at": "06:45",
  "rain_total": 3.2,
  "rain_rate_max": 12.4,
  "pressure_max": 1015.8,
  "pressure_min": 1011.2,
  "wind_gust_max": 42.3,
  "wind_gust_dir": 290,
  "wind_gust_dir_cardinal": "WNW",
  "wind_10min_max": 28.1,
  "wind_10min_dir": 285,
  "wind_10min_dir_cardinal": "WNW",
  "uv_max": 7,
  "solar_max": 892
}
```

### `data/daily/YYYY-MM-DD.json`
```json
{
  "date": "2026-05-11",
  "temp_max": 27.3,
  "temp_max_at": "15:20",
  "temp_min": 14.1,
  "temp_min_at": "06:45",
  "rain_total": 3.2,
  "rain_rate_max": 12.4,
  "pressure_max": 1015.8,
  "pressure_min": 1011.2,
  "wind_gust_max": 42.3,
  "wind_gust_dir": 290,
  "wind_gust_dir_cardinal": "WNW",
  "wind_10min_max": 28.1,
  "wind_10min_dir": 285,
  "wind_10min_dir_cardinal": "WNW",
  "uv_max": 7,
  "solar_max": 892
}
```

---

## Fases de desarrollo

### FASE 0 — Verificación del entorno
Antes de empezar cualquier fase, Claude Code debe:
1. Verificar que existe el archivo `.env` con las 3 variables
2. Ejecutar `node scripts/fetch-current.js` y confirmar que llega respuesta de la API
3. Verificar que `data/current.json` se actualiza correctamente
4. Si hay errores de autenticación, revisar la sección de autenticación de este CLAUDE.md

### FASE 1 — Scripts de fetching (scripts/)
**Archivos a completar:** `fetch-current.js`, `fetch-daily.js`, `backfill.js`

Instrucciones para Claude Code:
- Usar `node-fetch` para las llamadas HTTP
- Siempre convertir las unidades imperiales a métricas antes de guardar
- Calcular `wind_dir_cardinal` con la función `degreesToCardinal()` definida en el script
- Para `fetch-daily.js`: hacer llamada histórica de medianoche a 23:59 del día pedido
- Para `backfill.js`: aceptar parámetro `--days=365` y hacer las llamadas con pausa de 600ms entre ellas para respetar el rate limit
- Manejar errores: si la API falla, no sobreescribir el JSON existente
- Logging claro: `console.log('[FETCH] current → OK (22.4°C, 61%, 1013.2 hPa)')`

### FASE 2 — GitHub Actions (.github/workflows/)
**Archivos a completar:** `fetch-current.yml`, `fetch-daily.yml`

Instrucciones para Claude Code:
- `fetch-current.yml`: cron `*/15 * * * *` (cada 15 min)
- `fetch-daily.yml`: cron `55 22 * * *` (23:55 hora española = 22:55 UTC en invierno)
- Ambos workflows deben hacer `git add data/ && git commit && git push` tras el fetch
- Usar `actions/checkout@v4` con token para poder hacer push
- Configurar `git config user.name "WeatherBot"` y `user.email "bot@riudoms.meteo"`
- Si no hay cambios en los datos, no hacer commit (evitar commits vacíos)

### FASE 3 — HTML principal (index.html)
**Diseño objetivo:** Oscuro, profesional, estilo panel de control científico.
Inspiración: WeatherLink bulletin + tempsbanyeres.com

Secciones del HTML:
1. **Header fijo** con logo, nombre estación, badge LIVE y 4-5 métricas clave en tiempo real
2. **Hero cards** (6 cards grandes): Temperatura, Humedad, Presión, Viento, Lluvia hoy, UV
3. **Extremos del día** (2 columnas: máximas y mínimas con hora)
4. **Gráfica principal** con selector de variable y selector de período (ver especificación abajo)
5. **Gauges circulares** (4 gauges SVG): barómetro, humedad, UV, viento
6. **Rosa de los vientos**
7. **Tabla histórica diaria** (ver especificación abajo)
8. **Panel astronomía** (sol, luna, duración del día)
9. **Footer** con última actualización, créditos

### FASE 4 — js/charts.js
**Gráfica principal con Chart.js:**

Variables disponibles (selector tabs o dropdown):
- Temperatura (°C) — color: #fb923c
- Temperatura máx/mín — doble línea: #ef4444 y #60a5fa
- Humedad (%) — color: #818cf8
- Presión (hPa) — color: #a3e635
- Lluvia acumulada (mm) — color: #38bdf8 (barras)
- Intensidad lluvia (mm/h) — color: #6366f1 (barras)
- Viento velocidad (km/h) — color: #facc15
- Radiación solar (W/m²) — color: #fbbf24

Períodos (selector de botones):
- 6h, 24h, 48h → leer archivos intradiarios (future: data/hourly/)
- 7d → leer 7 archivos daily/
- 30d → leer 30 archivos daily/
- 2m → leer ~60 archivos daily/
- 6m → leer ~180 archivos daily/
- 1y → leer ~365 archivos daily/

Para períodos ≥ 30d: fetch paralelo con `Promise.all()` de los JSON diarios.
Mostrar spinner durante la carga. Cachear en memoria (Map) para evitar re-fetches.

Opciones del gráfico:
- Zoom/pan con chartjs-plugin-zoom (scroll = zoom, drag = pan)
- Tooltip personalizado mostrando fecha, hora y valor con unidad
- Responsive (mobile-friendly)
- Botón "Exportar PNG" en la esquina del gráfico

### FASE 5 — js/table.js
**Tabla histórica diaria:**

Columnas (en este orden):
| # | Columna | Campo JSON | Formato |
|---|---------|-----------|---------|
| 1 | Fecha | date | DD/MM/YYYY |
| 2 | T. Máx (°C) | temp_max | 23.4 (15:20) |
| 3 | T. Mín (°C) | temp_min | 11.2 (06:45) |
| 4 | Lluvia (mm) | rain_total | 3.2 |
| 5 | Int. máx (mm/h) | rain_rate_max | 12.4 |
| 6 | Pres. máx (hPa) | pressure_max | 1018.3 |
| 7 | Pres. mín (hPa) | pressure_min | 1012.7 |
| 8 | Racha (km/h) | wind_gust_max | 42.3 |
| 9 | Dir. racha | wind_gust_dir_cardinal | WNW ↗ |
| 10 | Vel. 10' (km/h) | wind_10min_max | 28.1 |

Funcionalidades requeridas:
- Paginación: 31 filas/página (un mes visible)
- Ordenación: clic en cabecera → ordena asc/desc (icono de flecha)
- Filtro rápido: selector de mes + año
- Filas con color condicional:
  - rain_total > 0: fondo azul muy sutil (#38bdf808)
  - rain_total > 20: fondo azul moderado
  - temp_max > 35: fondo naranja sutil
  - wind_gust_max > 80: fondo rojo sutil
- Botón "Exportar CSV" → genera y descarga el CSV completo
- El día actual (incompleto) aparece en la primera fila con badge "EN CURSO"
- Actualización automática cada 15 min (re-fetch de today.json)

### FASE 6 — js/gauges.js
**Gauges SVG circulares animados:**

Implementar con SVG puro (no canvas, para que sean escalables):
- `createGauge(containerId, options)` → función reutilizable
- Animación de entrada: la aguja va de 0 al valor real en 1.2s (easing)
- Colores de arco degradado según valor (ej: UV: verde→amarillo→naranja→rojo)
- Texto central: valor grande + unidad pequeña debajo
- Texto inferior: label del gauge (ej: "PRESIÓ ATMOSFÈRICA")
- Min/max en los extremos del arco
- 5 gauges: Temperatura, Humedad, Presión, Viento, UV

### FASE 7 — js/windrose.js
**Rosa de los vientos SVG:**

- 16 sectores (N, NNE, NE, ENE, E, ESE, SE, SSE, S, SSW, SW, WSW, W, WNW, NW, NNW)
- Datos: leer los archivos daily/ del período seleccionado, acumular frecuencia por dirección
- Color de cada sector por intensidad media (escala Beaufort):
  - Calma (0-5 km/h): gris
  - Brisa (5-20 km/h): verde
  - Moderado (20-40 km/h): amarillo
  - Fuerte (40-70 km/h): naranja
  - Temporal (>70 km/h): rojo
- Selector de período: 7d, 30d, 3m, 1y
- Leyenda de colores debajo del diagrama
- Animación de entrada de cada sector

### FASE 8 — js/astronomy.js
**Cálculos astronómicos sin API externa:**

Implementar en JavaScript puro (algoritmos de posición solar):
- Salida del sol (hora local)
- Puesta del sol (hora local)
- Duración del día (horas y minutos)
- Azimut solar actual
- Elevación solar actual
- Fase lunar (icono SVG + nombre de la fase)
- Progreso del día: barra visual de amanecer→mediodía→atardecer

Coordenadas hardcodeadas: lat=41.1548, lon=1.0455

---

## Comandos útiles

```bash
# Instalar dependencias
npm install

# Probar fetch de datos actuales
node scripts/fetch-current.js

# Probar fetch de un día específico
node scripts/fetch-daily.js --date=2026-05-10

# Rellenar histórico (últimos 30 días)
node scripts/backfill.js --days=30

# Rellenar histórico completo (1 año, tarda ~4 min)
node scripts/backfill.js --days=365

# Servidor local para desarrollo
npx serve . -p 3000
# o simplemente abrir index.html en el navegador
```

---

## Convenciones de código

- **JavaScript:** ES2022, sin frameworks, vanilla JS puro
- **CSS:** Variables CSS, sin preprocesadores, BEM-lite para clases
- **Sin bundlers:** El HTML carga los JS directamente con `<script type="module">`
- **Comentarios:** En inglés, concisos. Cada función con JSDoc mínimo
- **Errores:** Siempre mostrar en UI si falla el fetch (badge rojo "Sin datos")
- **Unidades:** Siempre métricas en la UI (°C, hPa, km/h, mm). Conversión en los scripts.

---

## Checklist por fase

Antes de dar una fase por terminada, Claude Code debe verificar:

- [ ] El código funciona con los JSON de `data/` actuales
- [ ] Funciona en mobile (viewport 375px) — usar DevTools
- [ ] No hay API keys ni secrets en el código JS/HTML
- [ ] Los errores de fetch muestran mensaje en UI, no rompen la página
- [ ] El modo demo (sin API key) funciona con datos de ejemplo de `data/`
- [ ] `git status` está limpio (no hay archivos sin trackear no intencionados)

---

## Estado actual del proyecto

- [x] Estructura de carpetas creada
- [x] CLAUDE.md escrito
- [x] package.json configurado
- [x] .env.example creado
- [x] .gitignore configurado
- [x] Workflows YAML de GitHub Actions escritos
- [x] Scripts de fetching escritos (con datos demo)
- [x] JSON de ejemplo en data/
- [ ] index.html — **pendiente: Fase 3**
- [ ] css/style.css — **pendiente: Fase 3**
- [ ] js/app.js — **pendiente: Fase 3**
- [ ] js/charts.js — **pendiente: Fase 4**
- [ ] js/table.js — **pendiente: Fase 5**
- [ ] js/gauges.js — **pendiente: Fase 6**
- [ ] js/windrose.js — **pendiente: Fase 7**
- [ ] js/astronomy.js — **pendiente: Fase 8**
- [ ] Backfill histórico ejecutado — **pendiente: tras configurar .env**
- [ ] GitHub Pages activo — **pendiente: tras crear repo**
