"""Verify the guide, player popovers, and shared match regression over local HTTP."""

import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from build import OBSOLETE


VIEWPORT = {"width": 1600, "height": 1100}
MOBILE = {"width": 390, "height": 844}
WIDE = "viewer/match.html?match=1899585&period=1&frame=86"


def seeded(page):
    page.add_init_script("try { localStorage.setItem('presslens-welcome-complete', 'yes'); } catch {}")
    return page


class ReturningBrowser:
    def __init__(self, browser):
        self.browser = browser

    def new_page(self, **kwargs):
        return seeded(self.browser.new_page(**kwargs))


def guide(browser, base, helpers, output):
    context = browser.new_context(viewport=VIEWPORT)
    page = context.new_page()
    faults = helpers.watch(page)
    page.goto(base)
    dialog = page.locator("#pl-guide-dialog")
    welcome = dialog.get_by_role("heading", name="See the opportunities defenders take away.")
    welcome.wait_for(state="visible")
    dialog.screenshot(path=output / "welcome-desktop.png", animations="disabled")
    dialog.get_by_role("button", name="View Full Guide").click()
    overview = dialog.get_by_role("heading", name="What is PressLens?")
    overview.wait_for(state="visible")
    assert page.evaluate("document.activeElement.id") == "pl-guide-overview"
    labels = {"Core metrics": "metrics", "Two frameworks": "frameworks", "Time and exposure": "time",
              "Match Viewer": "viewer", "Player Analytics": "analytics", "Football use cases": "use-cases",
              "Scientific interpretation": "interpretation", "Welcome to PressLens": "overview"}
    for label, topic in labels.items():
        dialog.get_by_role("button", name=label, exact=True).click()
        assert page.evaluate("document.activeElement.id") == "pl-guide-" + topic
        assert dialog.get_by_role("button", name=label, exact=True).get_attribute("aria-current") == "location"
    dialog.get_by_role("button", name="Core metrics", exact=True).click()
    assert "SAE = APP − EPP" in dialog.locator(".pl-guide-formula").text_content()
    assert dialog.locator("table caption").text_content().startswith("Illustrative")
    dialog.screenshot(path=output / "guide-metrics-desktop.png", animations="disabled")
    page.keyboard.press("Escape")
    assert not dialog.is_visible()
    page.reload()
    assert page.get_by_role("button", name="Quick Start Guide", exact=True).is_visible()
    assert not dialog.is_visible()
    page.get_by_role("button", name="Quick Start Guide", exact=True).click()
    dialog.wait_for(state="visible")
    dialog.get_by_role("button", name="Close Quick Start Guide").click()

    page.goto(base + WIDE)
    helpers.viewer_ready(page)
    state = page.evaluate("""() => {
        togglePlayerSelection('50951');
        const select=document.querySelector('#rank-window');select.value='roll5';
        select.dispatchEvent(new Event('change'));
        return [presslensQualifiedSnapshot().period,presslensQualifiedSnapshot().frame,presslensQualifiedSnapshot().selected,select.value];
    }""")
    page.get_by_role("button", name="Help with rolling values and qualified exposure").click()
    dialog.wait_for(state="visible")
    assert page.evaluate("document.activeElement.id") == "pl-guide-time"
    page.keyboard.press("Space")
    page.keyboard.press("Escape")
    assert page.evaluate("() => {const r=presslensQualifiedSnapshot();return [r.period,r.frame,r.selected,document.querySelector('#rank-window').value]}") == state
    page.locator("#play").evaluate("el => el.click()")
    page.get_by_role("button", name="Quick Start Guide", exact=True).click()
    dialog.wait_for(state="visible")
    paused = page.evaluate("presslensQualifiedSnapshot().frame")
    page.wait_for_function("document.querySelector('#play').textContent.includes('Play')")
    page.wait_for_timeout(250)
    assert page.evaluate("presslensQualifiedSnapshot().frame") == paused
    page.keyboard.press("Escape")
    page.wait_for_function("f => presslensQualifiedSnapshot().frame > f", arg=paused)
    page.locator("#play").evaluate("el => el.click()")

    page.goto(base + "analytics.html?match=1899585&players=50951")
    helpers.dashboard_ready(page)
    for control, value in (("basis", "mechanical"), ("phase", "Mid-block")):
        page.locator("#" + control).select_option(value)
    fields = ["dashboard-match", "basis", "phase", "min", "dashboard-support"]
    snapshot = [page.locator("#" + field).input_value() for field in fields]
    player = page.locator("#leader tr.selected").get_attribute("data-id")
    page.get_by_role("button", name="Help with native and matched support").click()
    dialog.wait_for(state="visible")
    assert page.evaluate("document.activeElement.id") == "pl-guide-support"
    assert dialog.get_by_text("Compare like-for-like intervals", exact=True).is_visible()
    page.keyboard.press("Escape")
    assert snapshot == [page.locator("#" + field).input_value() for field in fields]
    assert page.locator("#leader tr.selected").get_attribute("data-id") == player
    page.get_by_role("button", name="Quick Start Guide", exact=True).click()
    dialog.wait_for(state="visible")
    page.keyboard.press("Escape")
    assert not faults, faults
    context.close()

    phone = browser.new_page(viewport=MOBILE)
    phone.goto(base + "analytics.html")
    dialog = phone.locator("#pl-guide-dialog")
    dialog.get_by_role("heading", name="See the opportunities defenders take away.").wait_for(state="visible")
    dialog.screenshot(path=output / "welcome-mobile.png", animations="disabled")
    dialog.get_by_role("button", name="Start Exploring").click()
    phone.reload()
    assert not dialog.is_visible()
    phone.get_by_role("button", name="Quick Start Guide", exact=True).click()
    dialog.wait_for(state="visible")
    support = dialog.get_by_role("button", name="Scientific interpretation")
    support.click()
    assert phone.evaluate("document.activeElement.id") == "pl-guide-interpretation"
    assert dialog.evaluate("el => el.getBoundingClientRect().right <= innerWidth && el.scrollWidth <= el.clientWidth")
    dialog.screenshot(path=output / "guide-mobile.png", animations="disabled")
    phone.close()
    return dict(opened_on=["home", "viewer", "analytics"], sections=list(labels.values()),
                welcome_desktop_and_phone=True, returning_users=True, play_resumes=True, viewer_and_dashboard_state=True)


def popovers(browser, base, helpers, output):
    page = seeded(browser.new_page(viewport=VIEWPORT))
    faults = helpers.watch(page)
    page.goto(base + WIDE)
    helpers.viewer_ready(page)
    assert OBSOLETE not in page.locator("body").inner_text()
    for label in ("Visualization legend", "Possession", "Mechanical restriction", "Danger-weighted restriction"):
        assert page.get_by_text(label, exact=True).count() > 0
    popup = page.locator("#pl-player-popover")

    def state():
        return page.evaluate("""() => {
          const s=presslensQualifiedSnapshot();
          return [s.period,s.frame,s.selected,document.querySelector('#play').textContent];
        }""")

    def choose(row, **kwargs):
        pid = row.get_attribute("data-player-id")
        if kwargs.pop("keyboard", False):
            row.focus()
            page.keyboard.press("Space")
        else:
            row.click(**kwargs)
        popup.wait_for(state="visible")
        assert popup.locator("[data-analytics-player]").get_attribute("data-analytics-player") == pid
        assert popup.get_by_role("heading").inner_text()
        check_bounds(popup)
        return pid

    boxes = (("#rank-rows .rank-row", "rolling rankings", None),
             ("#rank-rows .rank-row", "current rankings", "instant"),
             ("#sae-body tr[data-player-id]", "instantaneous and aggregate tables", None),
             ("#lr-detail-body tr[data-player-id]", "advanced averages", None),
             ("#pl-phase-body tr[data-player-id]", "phase comparison", None))
    for selector, label, window in boxes:
        if window:
            page.locator("#rank-window").select_option(window)
        if "phase-body" in selector:
            page.locator("#pl-phase-compare").evaluate("el => el.open=true")
        else:
            page.locator("#clear-player-filter").evaluate("button => {if(!button.hidden) button.click()}")
        row = page.locator(selector).first
        pid = choose(row, keyboard="sae-body" in selector)
        current = state()
        assert pid in current[2], label
        if "sae-body" in selector:
            assert page.evaluate("document.activeElement.id") == "pl-popover-analytics"
            assert page.locator(f'#sae-body tr[data-player-id="{pid}"]').first.get_attribute("aria-selected") == "true"
        page.keyboard.press("Escape")
        assert not popup.is_visible()
        assert current == state(), label
        print("Popover passed from " + label, flush=True)
    page.locator("#rank-window").select_option("roll2")
    page.locator("#clear-player-filter").evaluate("button => button.click()")
    ranks = page.locator("#rank-rows .rank-row")
    pid = choose(ranks.nth(0))
    other = page.locator(f'#rank-rows .rank-row:not([data-player-id="{pid}"])').first
    modifier = "Meta" if sys.platform == "darwin" else "Control"
    second = choose(other, modifiers=[modifier])
    assert set(state()[2]) == {pid, second}
    page.locator("#rank-caption").click()
    assert not popup.is_visible()
    page.locator("#rank-sort").select_option("d")
    assert set(state()[2]) == {pid, second}
    page.locator("#clear-player-filter").evaluate("button => button.click()")
    pid = choose(page.locator("#sae-body tr[data-player-id]").first)
    page.locator("#play").evaluate("button => button.click()")
    current = state()[1]
    page.wait_for_function("f => presslensQualifiedSnapshot().frame > f", arg=current)
    assert popup.is_visible()
    assert popup.locator("[data-analytics-player]").get_attribute("data-analytics-player") == pid
    assert "Pause" in state()[3]
    page.keyboard.press("Escape")
    assert "Pause" in state()[3] and state()[2] == [pid]
    page.locator("#play").evaluate("button => button.click()")
    page.goto(base + WIDE)
    helpers.viewer_ready(page)

    action = page.evaluate("""() => {
      const groups=[...document.querySelectorAll('.action-group')];
      const events=JSON.parse(document.querySelector('#provenance-json').textContent).events;
      const e=events.find(r=>r.p===1 && r.e-r.s>=15 && groups.some(g=>g.dataset.rootId===r.id));
      const group=groups.find(g=>g.dataset.rootId===e.id);
      group.querySelector('.ev-action-stack .action-seek').click();
      const play=document.querySelector('#play');
      if(play.textContent.includes('Pause'))play.click();
      return e.id;
    }""")
    assert page.locator("#mode-action").get_attribute("aria-pressed") == "true"
    pid = choose(page.locator("#sae-body tr[data-player-id]").first)
    # A second selection must be the dashboard focus, while the viewer restores both.
    second = choose(page.locator(f'#sae-body tr[data-player-id]:not([data-player-id="{pid}"])').first, modifiers=[modifier])
    matched_name = popup.get_by_role("heading").inner_text()
    origin = state()
    popup.get_by_role("link", name="Open Player Analytics", exact=True).click()
    helpers.dashboard_ready(page)
    parameters = parse_qs(urlsplit(page.url).query)
    assert parameters["player"] == [second] and parameters["match"] == ["1899585"]
    assert parameters["frame"] == [str(origin[1])] and "context" in parameters
    assert page.locator("#player-title").inner_text().startswith(matched_name + " · ")
    page.locator("#back-viewer").click()
    helpers.viewer_ready(page)
    assert state() == origin and page.locator("#mode-action").get_attribute("aria-pressed") == "true"
    assert page.locator('.action-group[aria-current="true"]').first.get_attribute("data-root-id") == action
    assert not faults, faults
    page.close()

    phone = seeded(browser.new_page(viewport=MOBILE))
    phone.goto(base + WIDE)
    helpers.viewer_ready(phone)
    row = phone.locator("#sae-body tr[data-player-id]").first
    row.evaluate("el => el.scrollIntoView({block:'end'})")
    row.click()
    card = phone.locator("#pl-player-popover")
    card.wait_for(state="visible")
    check_bounds(card)
    assert card.bounding_box()["y"] < phone.locator('#sae-body tr[aria-selected="true"]').first.bounding_box()["y"]
    phone.screenshot(path=output / "player-popover-mobile-edge.png", animations="disabled")
    card.get_by_role("button", name="Continue viewing match").click()
    assert not card.is_visible()
    assert phone.evaluate("presslensQualifiedSnapshot().selected.length") == 1
    phone.close()
    return dict(surfaces=[b[1] for b in boxes], no_obsolete_text=True, selection_during_playback=True,
                selected_player_action_round_trip=True, mouse_and_keyboard=True, phone_edge=True)


def check_bounds(popup):
    assert popup.evaluate("""el => {
      const r=el.getBoundingClientRect();
      return r.left>=0 && r.top>=0 && r.right<=innerWidth && r.bottom<=innerHeight;
    }""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--ux-only", action="store_true")
    options.add_argument("--matches-only", action="store_true")
    args = parser.parse_args()
    stage = args.release.resolve()
    site = stage / "site"
    evidence = stage / "evidence/experience"
    output = evidence / "screenshots"
    output.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(stage / "dashboard_source"))
    sys.path.insert(0, str(stage / "unified_source/fpedq"))
    import verify_browser as helpers
    import verify_unified as unified

    spec = importlib.util.spec_from_file_location("live_server", stage / "serve_presslens.py")
    server = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(server)

    class Quiet(server.PressLensHandler):
        def log_message(self, *_):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(site)))
    Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_port}/"
    result = {}
    try:
        with helpers.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(helpers.CHROME) if helpers.CHROME.exists() else None,
                args=["--disable-background-networking", "--disable-crash-reporter", "--disable-gpu", "--disk-cache-size=1048576"])
            result["chromium"] = browser.version
            if not args.matches_only:
                result["guide"] = guide(browser, base, helpers, output)
                print("Shared guide, welcome, help and context preservation passed", flush=True)
                result["popovers"] = popovers(browser, base, helpers, output)
                print("Measurement popovers and navigation passed", flush=True)
            if not args.ux_only:
                returning = ReturningBrowser(browser)
                match_index = unified.read(site / "data/matches.json")
                reg_index = unified.read(site / "data/index.json")["matches"]
                result["matches"] = [unified.viewer(returning, base, mid, meta, reg_index[mid], helpers, site, output)
                                     for mid, meta in match_index.items()]
                result["historical_populations"] = unified.population_parity(returning, base, helpers, site)
                result["dashboard_filters"] = helpers.functional(returning, base, unified.read(site / "data/dashboard_r21b.json.gz"))
                result["mobile_home"] = helpers.verify_mobile_home(returning, base)
            browser.close()
    finally:
        http.shutdown()
        http.server_close()
    result["runtime"] = {name: helpers.digest(site / name) for name in ("index.html", "viewer/match.html",
        "analytics.html", "experience.css", "guide.html", "guide.js", "player-popover.js", "navigation.js")}
    file = "ux.json" if args.ux_only else "matches.json" if args.matches_only else "browser.json"
    (evidence / file).write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
