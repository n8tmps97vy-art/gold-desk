# Gold Desk

A phone app (installable web app) for trading XAU/USD: live gold price every 30 seconds, gold-relevant headlines, a UK-time economic calendar, and an AI outlook with key levels. Not financial advice.

- `index.html`, `app.js`, `sw.js`, `manifest.webmanifest`, `icons/`: the app.
- `data/gold.json`: the AI outlook, written by Claude. `data/extra.json`: headline tilt tags and actual figures, written by Claude.
- `scripts/update.py` and `.github/workflows/update.yml`: refresh headlines and the calendar every few minutes and publish to GitHub Pages.

Install: open https://n8tmps97vy-art.github.io/gold-desk/ on your phone, then Share > Add to Home Screen (iPhone) or menu > Install app (Android).

## Phone alerts
Free push alerts through the ntfy app (iPhone or Android), about 20 minutes before each high-impact US event, 7 am to 10 pm UK.
Setup: add the repository secret `NTFY_TOPIC` (Settings > Secrets and variables > Actions) and subscribe to the same topic in the ntfy app.
`scripts/alerts.py` runs after each refresh and schedules the upcoming alerts on ntfy.sh, so they arrive on time even when GitHub's schedule runs late.
To send a test, change the id in `data/alert-test.json` and push.
