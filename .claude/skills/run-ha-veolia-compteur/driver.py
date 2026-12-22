"""Drive the demo: `driver.py [--mobile] [--english] STEP [STEP ...]`. Steps run in order:

  goto:VIEW        jour semaine mois annee finances compact sombre discret maison, or a /path
  click:SELECTOR   Playwright selector, looked up inside the first card (tap with --mobile)
  page:SELECTOR    the same, anywhere on the page
  config:JSON      give the first card on the page this configuration (not saved)
  text             print the card's text
  box              print the card's position and the page's scroll offset
  shot:FILE        screenshot of the card; full:FILE for the whole window
  eval:JS          evaluate a function with the card element as argument
  states[:FILTER]  print the integration's entities (no browser)
  refresh          press the integration's refresh button and wait (no browser)
  outage:on|off    make the simulated Veolia answer 503, or answer again (no browser)
"""

import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

DEMO = Path(os.environ.get("DEMO_DIR", "/tmp/ha-veolia-demo"))
CHROMIUM = os.environ.get("CHROMIUM_PATH") or next(
    (p for p in ("/opt/pw-browsers/chromium",) if Path(p).exists()), None)
session = json.loads((DEMO / "session.json").read_text())


def api(path, body=None):
    request = urllib.request.Request(
        session["url"] + path, None if body is None else json.dumps(body).encode(),
        {"Authorization": f"Bearer {session['token']}", "Content-Type": "application/json"})
    # No proxy: the server is local.
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request) as reply:
        return json.load(reply)


def entities():
    return [s for s in api("/api/states") if ".veolia_compteur_" in s["entity_id"]]


def refresh():
    button = next(s for s in entities() if s["entity_id"].startswith("button."))
    try:
        api("/api/services/button/press", {"entity_id": button["entity_id"]})
    except urllib.error.HTTPError:
        print("Refresh refused or failed: the reason is at the end of server.log")
    time.sleep(2)


class Browser:
    def __init__(self, mobile, english):
        from playwright.sync_api import sync_playwright

        self.mobile = mobile
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(executable_path=CHROMIUM, args=["--no-proxy-server"])
        size = {"width": 390, "height": 844} if mobile else {"width": 1100, "height": 1000}
        context = self.browser.new_context(
            viewport=size, device_scale_factor=2, is_mobile=mobile, has_touch=mobile,
            locale="en-GB" if english else "fr-FR", timezone_id="Europe/Paris")
        tokens = {"access_token": session["token"], "token_type": "Bearer", "refresh_token": "",
                  "expires_in": 10**9, "expires": int(time.time() * 1000) + 10**12,
                  "hassUrl": session["url"], "clientId": session["client_id"]}
        context.add_init_script(
            f"localStorage.hassTokens = JSON.stringify({json.dumps(tokens)});"
            f"localStorage.selectedLanguage = JSON.stringify('{'en' if english else 'fr'}');")
        self.page = context.new_page()
        self.page.set_default_timeout(15000)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.card = self.page.locator("veolia-compteur-card").first

    def goto(self, view):
        self.page.goto(session["url"] + (view if view.startswith("/") else f"/eau-demo/{view}"))
        if not view.startswith("/"):
            self.card.locator("ha-card").wait_for()
        else:
            self.page.wait_for_function(
                "document.querySelector('home-assistant')?.hass?.connected"
                " && !document.querySelector('#ha-launch-screen')")
        self.page.wait_for_timeout(1500)

    def press(self, target):
        target.tap() if self.mobile else target.click()
        self.page.wait_for_timeout(700)

    def run(self, step, value):
        if step == "goto":
            self.goto(value)
        elif step == "click":
            self.press(self.card.locator(value).first)
        elif step == "page":
            self.press(self.page.locator(value).first)
        elif step == "config":
            self.card.evaluate("(c, config) => c.setConfig(config)", json.loads(value))
            self.page.wait_for_timeout(1000)
        elif step == "text":
            print(self.card.locator("ha-card").inner_text())
        elif step == "box":
            print(json.dumps({**self.card.bounding_box(), "scrollY": self.page.evaluate("scrollY")}))
        elif step == "shot":
            self.card.screenshot(path=value)
            print(value)
        elif step == "full":
            self.page.screenshot(path=value)
            print(value)
        elif step == "eval":
            print(json.dumps(self.card.evaluate(value), ensure_ascii=False))
        else:
            raise SystemExit(f"Unknown step: {step}\n{__doc__}")

    def close(self):
        self.browser.close()
        self.pw.stop()


def main(args):
    flags = {a for a in args if a.startswith("--")}
    steps = [a for a in args if not a.startswith("--")]
    if not steps or flags - {"--mobile", "--english"}:
        raise SystemExit(__doc__)
    browser = None
    try:
        for raw in steps:
            step, _, value = raw.partition(":")
            if step == "states":
                for s in entities():
                    if value in s["entity_id"]:
                        print(f"{s['entity_id']} = {s['state']}")
            elif step == "refresh":
                refresh()
            elif step == "outage" and value in ("on", "off"):
                (DEMO / "outage").touch() if value == "on" else (DEMO / "outage").unlink(missing_ok=True)
            else:
                browser = browser or Browser("--mobile" in flags, "--english" in flags)
                browser.run(step, value)
        if browser and browser.errors:
            raise SystemExit("JavaScript errors:\n" + "\n".join(browser.errors))
    finally:
        if browser:
            browser.close()


main(sys.argv[1:])
