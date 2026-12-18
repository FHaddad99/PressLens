"""Exercise all 20 matches through the same canonical loopback application."""

import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import importlib.util
from pathlib import Path
import re
import sys
from threading import Thread

from PIL import Image, ImageChops

from anchor import REFERENCE
from integrate import read
from prepare import digest, require, write_json
from unify import PLAYBACK


def viewer(browser, base, mid, meta, registry, tests, site, captures):
    page = browser.new_page(viewport=tests.VIEWPORT)
    failures = tests.watch(page)
    page.goto(base)
    page.locator(f'a[href="viewer/match.html?match={mid}"]').click()
    tests.viewer_ready(page)
    require(page.url.startswith(base + "viewer/match.html?match="), "Match opened a different viewer")
    require(page.evaluate("D.rows.length") == meta["frames"], "Viewer tracking census differs")
    require(page.evaluate("D.ids") == list(map(int, meta["ids"])), "Viewer player identities differ")
    controls = ["pitch", "seek", "play", "frame-jump", "speed", "ev-list", "mode-action", "history", "history-danger", "sae-body"]
    require(all(page.locator("#" + id).count() == 1 for id in controls), "A canonical viewer control is missing")
    require(page.locator(".action-group").count() > 0, "Grouped Match Actions unavailable")
    before = page.evaluate("presslensQualifiedSnapshot().frame")
    page.locator("#play").click()
    page.wait_for_function("start => presslensQualifiedSnapshot().frame > start", arg=before)
    page.locator("#play").click()
    grouped = page.evaluate("""() => {
      const group = [...document.querySelectorAll('.action-group')].find(el=>el.querySelector('.ev-action-stack button'));
      const button = group.querySelector('.ev-action-stack button');
      button.click();
      const play=document.querySelector('#play');
      if(play.textContent.includes('Pause'))play.click();
      return group.dataset.rootId;
    }""")
    require(bool(grouped), "A grouped action could not open")

    measurements = {}
    for basis, field in (("mechanical", "Q.channels"), ("danger", "DW")):
        measurements[basis] = {}
        for ch, pair in registry["channels"].items():
            info = pair[basis]
            count = page.evaluate(f"c => Object.keys({field}[c] ?? {{}}).length", ch)
            require(count == info.get("frames", 0), f"Viewer channel census differs: {mid} {basis} {ch}")
            if info["status"] != "available":
                require(count == 0, f"Unsupported channel has data: {mid} {basis} {ch}")
                continue
            reg = read(site / "data" / info["file"])
            key = next(iter(reg))
            observed = page.evaluate(f"([c,k]) => {field}[c][k].instant", [ch, key])
            require(observed == reg[key]["instant"], f"Viewer instantaneous APP/EPP differs: {mid} {basis} {ch}")
            measurements[basis][ch] = count
    playback_only = int(mid) in PLAYBACK
    if playback_only:
        expected = read(site / "data" / meta["outcomes"]["file"])["final"]
        last = page.evaluate("() => {const j=visibleIndices.at(-1);return [D.rows[j].period,D.rows[j].frame]}")
        page.goto(base + f"viewer/match.html?match={mid}&period={last[0]}&frame={last[1]}")
        tests.viewer_ready(page)
        actual = [int(page.locator(f"#score-{side}-value").text_content()) for side in ("home", "away")]
        require(actual == expected, "Playback-only scoreboard differs from provider metadata")
        player = page.evaluate("""() => {
          const j=visibleIndices.at(-1),r=D.rows[j],p=r.present.findIndex(Boolean);
          togglePlayerSelection(String(D.ids[p]));return String(D.ids[p]);
        }""")
        require(page.evaluate("presslensQualifiedSnapshot().data") is None and
                page.evaluate("presslensQualifiedSnapshot().danger") is None, "Unavailable PP appeared as a score")
        panel = page.locator("#r11-context-body")
        require(panel.locator('[data-kpi] b').all_text_contents() == ["—"] * 3, "Unavailable values appeared as numbers")
        require(panel.locator("#r13d-cohort").count() == 1, "Comparison control is absent")
        panel.get_by_text("Match-specific route computation", exact=True).click()
        require("unavailable" in panel.inner_text().lower(), "Explanation has no unavailable state")
        page.screenshot(path=captures / f"{mid}-viewer.png", animations="disabled")
    elif meta["population"] != "all":
        page.evaluate("scrollTo(0,0)")
        page.screenshot(path=captures / f"{mid}-viewer.png", animations="disabled")
    page.locator("#pl-analytics-nav").click()
    tests.dashboard_ready(page)
    require(page.locator("#dashboard-match").input_value() == mid, "Dashboard opened a different match")
    require(page.locator("#dashboard-match optgroup option").count() == 20, "Dashboard cannot navigate the full catalogue")
    require(page.locator("#sort").input_value() == "avg_sae", "Match did not open sorted by average SAE")
    controls = ["dashboard-match", "dashboard-support", "basis", "phase", "team", "group", "position", "min",
                "leader", "plot", "dual", "phases", "defensive-profile"]
    require(all(page.locator("#" + id).count() == 1 for id in controls), "A canonical dashboard control is missing")
    if playback_only:
        require(page.locator("#leader tr.selected").get_attribute("data-id") == player,
                "Playback-only player selection was lost")
        require(all(r == "—" for r in page.locator("#leader tr[data-id] td:not(:first-child)").all_text_contents()),
                "Dashboard published a placeholder as a number")
        require("No paired qualified measurements" in page.locator("#dual").text_content(), "Unavailable chart state differs")
        page.locator("#defensive-profile-link").click()
        require(page.locator("#defensive-cards [data-metric]").count() == 5, "Unavailable diagnostic cards were removed")
        require(page.locator("#defensive-cards strong").all_text_contents() == ["—"] * 10,
                "Unavailable profile metrics were replaced with numbers")
        page.screenshot(path=captures / f"{mid}-analytics.png", animations="disabled")
        page.locator("#back-viewer").click()
        tests.viewer_ready(page)
        require(page.evaluate("presslensQualifiedSnapshot().selected") == [player], "Return navigation lost the selected player")
    else:
        leader = page.locator("#leader tr[data-id]")
        require(leader.count() > 0, "Qualified dashboard population is missing")
        if meta["population"] != "all":
            package = read(site / "data/dashboard_r21b.json.gz")
            basis = page.locator("#basis").input_value()
            selected = leader.first.get_attribute("data-id")
            row = next(r for r in package["native"] if r["match"] == mid and r["player_id"] == selected and
                       r["framework"] == basis and r["phase"] == "All phases")
            displayed = leader.first.locator("td").all_text_contents()
            require(all(abs(float(seen) - row[field] / row["exposure"]) <= .005000001
                        for seen, field in zip(displayed[1:4], ("app", "epp", "sae"))),
                    "The historical dashboard displayed different APP, EPP, or SAE")
            page.evaluate("scrollTo(0,0)")
            page.screenshot(path=captures / f"{mid}-analytics.png", animations="disabled")
    page.locator("#presslens-home").click()
    page.wait_for_url(base)
    require(not failures, f"Browser errors on {mid}: {failures}")
    page.close()
    print(mid, "shared viewer, playback, grouped actions and shared dashboard passed", flush=True)
    return dict(match=mid, frames=meta["frames"], framework_support=measurements, grouped_action=grouped,
                playback_only=playback_only, console_errors=failures)


def reference_parity(browser, base, tests, captures):
    results = []
    for row in (76, 32000, 52000):
        views = []
        for version, route in (("archived", f"reference/viewer/PressLens_R21B_Viewer.html#frame={row}&players=50951"),
                               ("shared", f"viewer/match.html?match=1899585&row={row}&players=50951")):
            page = browser.new_page(viewport=tests.VIEWPORT)
            failures = tests.watch(page)
            page.goto(base + route)
            page.wait_for_function("typeof window.presslensQualifiedSnapshot === 'function'", timeout=45000)
            page.evaluate("document.fonts.ready")
            state = page.evaluate("""() => {
              const s=presslensQualifiedSnapshot();
              return {period:s.period,frame:s.frame,channel:s.channel,selected:s.selected,
                      instantaneous:s.data?.instant,danger:s.danger?.instant,m:s.data?.mechanisms,d:s.danger?.mechanisms,
                      score:[document.querySelector('#score-home-value').textContent,document.querySelector('#score-away-value').textContent]};
            }""")
            file = captures / f"{REFERENCE}-{row}-{version}-pitch.png"
            page.locator("#pitch").screenshot(path=file, animations="disabled")
            views.append((state, file))
            require(not failures, f"Reference viewer errors: {failures}")
            page.close()
        require(views[0][0] == views[1][0], "Archived and shared reference scientific states differ")
        with Image.open(views[0][1]) as archive, Image.open(views[1][1]) as current:
            require(archive.size == current.size and ImageChops.difference(archive.convert("RGB"),
                    current.convert("RGB")).getbbox() is None, "Archived and shared pitch displays differ")
        results.append(dict(frame=views[0][0]["frame"], period=views[0][0]["period"], pitch_pixel_identical=True))
    return results


def population_parity(browser, base, tests, site):
    page = browser.new_page(viewport=tests.VIEWPORT)
    failures = tests.watch(page)
    page.goto(base + "analytics.html")
    tests.dashboard_ready(page)
    control = page.locator("#dashboard-match")
    require(control.input_value() == "all" and page.locator("#leader tr[data-id]").count() == 216,
            "The default development ranking changed")
    data = read(site / "data/dashboard_r21b.json.gz")
    results = {}
    for population in ("evaluation", "repeat"):
        control.select_option(population)
        support = page.locator("#dashboard-support")
        require(support.input_value() == "matched" and support.locator('option[value="native"]').evaluate("el => el.disabled"),
                "Pooled historical scope permits unmatched intervals")
        qualified = [r for r in data["matched"] if data["matches"][r["match"]]["population"] == population
                     and r["phase"] == "All phases" and r["framework"] == "danger"]
        roster = set(page.locator("#leader tr[data-id]").evaluate_all("els => els.map(e=>e.dataset.id)"))
        require(roster == {r["player_id"] for r in qualified}, "Analytical populations have leaked across scope")
        pid = next(iter(sorted(roster)))
        tests.select_player(page, pid)
        rows = [r for r in qualified if r["player_id"] == pid]
        value = sum(r["sae"] for r in rows) / sum(r["exposure"] for r in rows)
        require(abs(float(page.locator("#leader tr.selected td").nth(3).inner_text()) - value) <= .005000001,
                "Cross-match ranking did not use certified exposure weighting")
        results[population] = dict(retained_players=len(roster), verified_avg_sae=value, verified_player=pid)
    require(not failures, f"Population selection browser errors: {failures}")
    page.close()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("--match", action="append")
    parser.add_argument("--populations", action="store_true")
    args = parser.parse_args()
    root = args.release.resolve()
    site, evidence = root / "site", root / "evidence/unified"
    captures = evidence / "screenshots"
    captures.mkdir(exist_ok=True)
    sys.path.insert(0, str(root / "dashboard_source"))
    import verify_browser as tests

    spec = importlib.util.spec_from_file_location("unified_server", root / "serve_presslens.py")
    server = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(server)
    class Quiet(server.PressLensHandler):
        def log_message(self, *_):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(site)))
    Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_port}/"
    meta, index = (read(site / "data" / name) for name in ("matches.json", "index.json"))
    baseline = read(evidence / "source_verification.json")
    require(set(meta) == set(map(str, baseline["catalogue"])), "Verified catalogue differs")
    try:
        with tests.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(tests.CHROME) if tests.CHROME.exists() else None,
                args=["--disable-background-networking", "--disable-crash-reporter", "--disable-gpu", "--disk-cache-size=1048576"])
            if args.populations:
                write_json(evidence / "population_browser.json", population_parity(browser, base, tests, site))
                print("Matched historical ranking and population isolation passed", flush=True)
                browser.close()
                return
            verified = [viewer(browser, base, mid, meta[mid], index["matches"][mid], tests, site, captures)
                        for mid in args.match or meta]
            result = dict(matches=verified, chromium=browser.version)
            if not args.match:
                dashboards = read(site / "data/dashboard_r21b.json.gz")
                result["anchor_parity"] = reference_parity(browser, base, tests, captures)
                tests.visual(browser, base, evidence)
                images = read(evidence / "visual.json")["screenshots"]
                require(all(check["differing_channels"] == 0 for state in images.values() for key, check in state.items()
                            if key != "full"), "A canonical dashboard comparison differs")
                result["dashboard_panel_parity"] = 14
                result["development_sort"] = tests.verify_match_default_sort(browser, base, dashboards)
                result["development_filters"] = tests.functional(browser, base, dashboards)
                result["playback_return"] = tests.verify_playback_return(browser, base)
                result["mobile_home"] = tests.verify_mobile_home(browser, base)
                result["population_rankings"] = population_parity(browser, base, tests, site)
            result["runtime_hashes"] = {file: digest(site / file) for file in (
                "index.html", "analytics.html", "dashboard.mjs", "defensive-profile.mjs",
                "viewer/match.html", "viewer/adapter.mjs", "registry.mjs", "data/index.json", "data/matches.json")}
            write_json(evidence / ("browser_smoke.json" if args.match else "browser.json"), result)
            browser.close()
    finally:
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    main()
