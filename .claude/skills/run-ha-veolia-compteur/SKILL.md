---
name: run-ha-veolia-compteur
description: Run, start, drive and screenshot the Veolia Compteur integration together with its dashboard card in a real Home Assistant with fictional data. Use to check a change for real, take screenshots, reproduce a bug, simulate a Veolia outage, or run the tests.
---

One real Home Assistant 2026.12.3 runs this integration and the dashboard card it ships.
Only Veolia's servers are simulated (`server.py`), with fictional readings, invoices and instalments.
`demo.sh` starts it, `driver.py` pokes it. Nothing leaves the machine and no Veolia account is needed.

Paths are relative to the root of this repository. The card is
`custom_components/veolia_compteur/www/ha-veolia-compteur-card.js`, served and declared by the integration.

## Start

Needs `uv` and a Chromium for Playwright. Python 3.14 and the pinned packages are installed by the script,
in `/tmp/ha-veolia-demo` (`DEMO_DIR` to change it, about 800 MB).

```bash
.claude/skills/run-ha-veolia-compteur/demo.sh start    # about 30 s the first time, then 10 s; prints READY
```

`restart` after changing the integration's Python code. `reset` starts again from an empty Home Assistant,
needed after changing `views()` in `server.py`. `stop` when finished. A change to the card needs nothing:
its file is served directly and every driver run loads it again.

## Drive

```bash
P=/tmp/ha-veolia-demo/venv/bin/python; D=.claude/skills/run-ha-veolia-compteur/driver.py
$P $D goto:semaine 'click:[data-step="-1"]' text shot:/tmp/semaine.png   # previous week
$P $D --mobile goto:finances full:/tmp/finances.png                      # phone, touch
$P $D --english goto:discret text
$P $D goto:/config/integrations/integration/veolia_compteur full:/tmp/integration.png
$P $D states:index_du refresh states:synchronisation                     # no browser
```

Steps run in order in one page; `$P $D` alone lists them. Always look at the screenshots.
JavaScript errors in the page make the command fail.

Views of the `eau-demo` dashboard: `jour` `semaine` `mois` (in €) `annee` `finances` `compact` `sombre`
`discret`, one card filling the page each, and `maison`, an ordinary long page with other cards around a compact
and a complete card. Use `maison --mobile` for size and scroll bugs: `box` prints the card's position, which must
not move when something is pressed.

```bash
$P $D --mobile goto:maison 'click:[data-period="1"]' box 'click:[data-period="3"]' box
```

Card selectors: `[data-period="0..4"]` (day, week, month, year, finances), `[data-step="-1|1"]`,
`[data-unit="0..2"]` (L, m³, €), `[data-action="layout"]` (compact or complete), `.col` (bars), `.fold-chart > summary`.

Veolia outage: the readings must stay visible.

```bash
$P $D outage:on refresh states:synchronisation goto:jour shot:/tmp/outage.png
$P $D outage:off && .claude/skills/run-ha-veolia-compteur/demo.sh restart
```

By hand: http://127.0.0.1:8129, user `demo`, password `demo-demo`.

## Tests

The same environment runs them all, from the root of the repository:

```bash
$P -m unittest discover -s tests
for t in smoke history blueprints card; do PYTHONPATH=. $P tests/core_$t.py; done
uvx ruff check .
node --test tests/card.test.cjs
CHROMIUM_PATH=/opt/pw-browsers/chromium $P tests/card_browser.py
```

## Gotchas

- After a failed refresh the integration really waits 15 minutes or more, and `outage:off` does not shorten it.
  `demo.sh restart` does. The five-minute wait between two manual refreshes is the only delay removed here.
- `requirements.txt` pins everything Home Assistant loads. With a package missing, Home Assistant installs it during
  startup without a word, and the start seems frozen. After changing the version of Home Assistant, start once, then
  freeze again: `VIRTUAL_ENV=/tmp/ha-veolia-demo/venv uv pip freeze`.
- Home Assistant treats HTTP settings as a trial: a dialog covers every page and the port is reverted after five
  minutes. `server.py` confirms them.
- The card lives in shadow DOM: `inner_text()` on `veolia-compteur-card` is empty, ask its `ha-card`.
- The dates are the real ones: the simulated readings always stop two days ago, like Veolia's.
- `Endpoint not simulated` in the log: the integration calls something new, add it to `Veolia.get` in `server.py`.
- The `core_*.py` tests start a web server on port 8123. To run several at once, give each its own `SETUP_PORT`.
- `Error loading libturbojpeg` in the log is harmless.

If it does not start, `demo.sh` prints the end of `/tmp/ha-veolia-demo/server.log`. `DEMO_LOG=INFO` says more.
