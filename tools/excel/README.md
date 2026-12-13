# Generador de l'Excel de l'estació

`build_excel.py` construeix `Dades meteorologiques Riudoms.xlsx` a partir de:

- `data/estacio/serie_base.csv` — sèrie original (01/07/2025 – 17/07/2026), extreta de l'Excel fet a mà.
- `data/estacio/diari/*.json` — un resum per dia descarregat de WeatherLink pel workflow `estacio-diari.yml`.

```bash
pip install openpyxl pandas matplotlib
python tools/excel/build_excel.py "Dades meteorologiques Riudoms.xlsx"
# després, recalcular amb LibreOffice perquè les fórmules tinguin valors desats
```

Cada nit a la 01:00 (hora de Madrid) una tasca programada de Claude clona aquest repositori,
executa el generador, recalcula el llibre i el puja a Google Drive.

Per corregir una dada antiga, edita `serie_base.csv` (fins al 17/07/2026) o el JSON del dia.

## Contingut (v2)

- **Resum mensual / Resum anual / Any AAAA**: mitjana, mediana, desviació estàndard, P10/P90, extrems amb data,
  dies per llindars de pluja (>0, ≥1, ≥10, ≥30 mm), índexs (dies d'estiu, calor, nits tropicals, gelades,
  graus-dia de calefacció i refrigeració), direcció dominant. En vermell/blau, el valor més alt/baix de cada columna.
- **Climatologia**: per mes de l'any (tots els anys junts) i per estacions; precipitació mensual només amb mesos complets.
- **Any hidrològic** (setembre–agost) al Resum anual.
- **Gràfics** (`charts.py`, matplotlib): imatges regenerades cada nit; una sola escala per panell i etiquetes als extrems.
