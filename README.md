# Nigel

Ajay's project agent for OVI Real Estate. This repo is Nigel's toolkit; the instructions live in the Claude skill **nigel** (a copy is in `SKILL.md`).

- `build.py` — makes the A4 option-sheet PDF from Ovi's live data (`data/db.json`) plus presentation extras (`data/extras.json`). Run `python3 build.py --help`.
- `template.html` — the sheet design: Ovi's Forest Evening palette (default) or Daylight Stone (`--theme daylight`), Cormorant Garamond + Jost.
- `sql/export.sql` — read-only query that exports one area's projects from Ovi's Supabase.
- `img/` — two images per project (`<slug>_hero.jpg`, `<slug>_2.jpg`), prepared from developer brochures.
- `scripts/` — brochure helpers: largest image on a PDF page, contact sheets.

Ovi's database is the source of truth for prices, sizes, RERA numbers, possession dates, "Best for" lines and highlights. Nothing here changes Ovi's app code.
