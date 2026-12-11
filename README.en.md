# Drought Radar

A **free, open-source** tool that warns farmers when their field starts to dry out, using satellite data, and tells them what to do. Arabic first, built for Saudi Arabia.

[العربية](README.md)

## How farmers use it

1. **WhatsApp (main channel):** the farmer sends the farm's location pin once and gets a short weekly message: field status plus two simple actions.
2. **Website (backup):** one big button, "I'm at my farm, check it", and a "listen" button that reads the report aloud.

## Signals

| Signal | Meaning | Source |
|---|---|---|
| NDVI | Is the crop green and healthy | Sentinel-2 L2A via Microsoft Planetary Computer |
| NDMI | Does the crop hold enough water | Sentinel-2 L2A |
| Soil moisture | Area soil moisture vs. the last 12 months | ERA5-Land via Open-Meteo |

All sources are free and need no API key or sign-up.

**Note:** ERA5-Land soil moisture is a ~9 km regional estimate and cannot see irrigation inside a field, so the main call comes from Sentinel-2 vegetation indices (10-20 m).

## Alert levels
`green` (fine), `amber` (watch), `red` (drought), plus `bare` (no crop seen) and `unknown` (clouds or outage). Every alert ends with one or two practical water-saving actions and a pointer to the Ministry of Environment, Water and Agriculture extension office. The advice is general guidance only, never fertilizer or pesticide advice. Rules live in `bot/drought_radar/alerts.py`.

## Run it

Site and bot run free on Netlify: `web/` is the static site (logic in `web/radar.mjs`), `netlify/functions/whatsapp.mjs` is the webhook at `/api/whatsapp`, and `netlify/functions/weekly.mjs` sends a weekly report every Thursday 07:00 Riyadh time. `npm install && npm test` runs the JS tests. WhatsApp setup: [docs/whatsapp-setup.md](docs/whatsapp-setup.md).

The Python package in `bot/` mirrors the same rules for the command line and self-hosting:
```bash
cd bot
python -m drought_radar check 26.45 43.75
python -m drought_radar chat
python -m pytest -q
```

## Privacy
Farmer phone numbers and locations stay in a private Netlify Blobs store (or `farms.json` for the Python version); never in Git.

## Roadmap
GRACE groundwater layer ([docs/data-sources.md](docs/data-sources.md)), Arabic voice notes, crop-specific rules with agronomists, partnerships to keep it free.

## License
MIT.
