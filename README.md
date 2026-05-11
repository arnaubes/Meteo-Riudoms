# 🌦️ Estació Meteorològica Riudoms

Dashboard web estático para la estación meteorológica Davis (WeatherLink Live + Consola 6313) ubicada en Riudoms, Tarragona.

**🌐 Web:** `https://[tu-usuario].github.io/riudoms-meteo/`

---

## Características

- ⚡ **Datos en tiempo real** actualizados cada 15 minutos vía GitHub Actions
- 📊 **Gráficas interactivas** con rangos: 6h, 24h, 48h, 7d, 30d, 2m, 6m, 1 año
- 📋 **Tabla histórica diaria** con todos los extremos (temperatura, lluvia, viento, presión)
- 🌬️ **Rosa de los vientos** calculada sobre el período seleccionado
- 🔵 **Gauges circulares** animados para variables principales
- 🌅 **Panel astronómico** (sol, luna) sin APIs externas
- 📱 **100% responsive**, funciona en móvil
- 🔒 **Sin API keys en el front-end** — los datos se pre-procesan en GitHub Actions

---

## Requisitos previos

- Cuenta en [weatherlink.com](https://weatherlink.com) con **suscripción Pro o Pro+**
  (necesaria para el endpoint `/historic`)
- API Key v2 y API Secret de WeatherLink
- Station ID de tu estación
- Cuenta en GitHub

---

## Setup inicial

### 1. Clonar y configurar

```bash
git clone https://github.com/[usuario]/riudoms-meteo.git
cd riudoms-meteo
npm install
cp .env.example .env
# Editar .env con tus credenciales
```

### 2. Configurar GitHub Secrets

En GitHub → Settings → Secrets and variables → Actions:

| Secret | Descripción |
|--------|-------------|
| `WEATHERLINK_API_KEY` | Tu API Key v2 de WeatherLink |
| `WEATHERLINK_API_SECRET` | Tu API Secret v2 |
| `WEATHERLINK_STATION_ID` | ID numérico de tu estación |

### 3. Obtener tu Station ID

```bash
node -e "
import('node-fetch').then(({default: fetch}) => {
  fetch('https://api.weatherlink.com/v2/stations?api-key=' + process.env.WEATHERLINK_API_KEY, {
    headers: { 'X-Api-Secret': process.env.WEATHERLINK_API_SECRET }
  }).then(r => r.json()).then(d => console.log(JSON.stringify(d, null, 2)));
});
"
```

### 4. Rellenar el histórico (primera vez)

```bash
# Últimos 30 días (recomendado para empezar)
node scripts/backfill.js --days=30

# Último año completo (~4 minutos)
node scripts/backfill.js --days=365
```

### 5. Habilitar GitHub Pages

GitHub → Settings → Pages → Branch: `main` → Folder: `/`

---

## Comandos disponibles

```bash
npm run fetch          # Actualizar datos actuales
npm run fetch:daily    # Procesar resumen de ayer
npm run backfill       # Rellenar histórico (ver opciones)
npm run serve          # Servidor local en puerto 3000
```

---

## Arquitectura

```
Sensores Davis ISS
       ↓
WeatherLink Live (LAN)
       ↓
WeatherLink Cloud (API v2)
       ↓
GitHub Actions (cron c/15 min + noche)
       ↓ escribe
data/current.json + data/today.json + data/daily/YYYY-MM-DD.json
       ↓
GitHub Pages → index.html (lee JSON estáticos)
       ↓
Navegador del usuario
```

---

## Estructura de archivos

Ver [CLAUDE.md](./CLAUDE.md) para documentación técnica completa destinada a Claude Code.

---

## Créditos

- Datos: [Davis Instruments](https://www.davisinstruments.com) / [WeatherLink](https://www.weatherlink.com)
- Gráficas: [Chart.js](https://www.chartjs.org)
- Fuentes: Google Fonts
