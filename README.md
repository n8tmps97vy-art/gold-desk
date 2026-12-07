# Gold Desk

A phone app (installable web app) for trading XAU/USD: live gold price every 30 seconds, gold-relevant headlines, a UK-time economic calendar, and an AI outlook with key levels. Not financial advice.

- `index.html`, `app.js`, `sw.js`, `manifest.webmanifest`, `icons/`: the app.
- `data/gold.json`: the AI outlook, written by Claude. `data/extra.json`: headline tilt tags and actual figures, written by Claude.
- `scripts/update.py` and `.github/workflows/update.yml`: refresh headlines and the calendar every few minutes and publish to GitHub Pages.

Install: open https://n8tmps97vy-art.github.io/gold-desk/ on your phone, then Share > Add to Home Screen (iPhone) or menu > Install app (Android).
