# Generador de l'Excel de l'estació

`build_excel.py` construeix `Dades meteorologiques Riudoms.xlsx` a partir de:

- `data/estacio/serie_base.csv` — sèrie original (01/07/2025 – 17/07/2026), extreta de l'Excel fet a mà.
- `data/estacio/diari/*.json` — un resum per dia descarregat de WeatherLink pel workflow `estacio-diari.yml`.

```bash
pip install openpyxl
python tools/excel/build_excel.py "Dades meteorologiques Riudoms.xlsx"
# després, recalcular amb LibreOffice perquè les fórmules tinguin valors desats
```

Cada nit a la 01:00 (hora de Madrid) una tasca programada de Claude clona aquest repositori,
executa el generador, recalcula el llibre i el puja a Google Drive.

Per corregir una dada antiga, edita `serie_base.csv` (fins al 17/07/2026) o el JSON del dia.
