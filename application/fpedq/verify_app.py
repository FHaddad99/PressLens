"""Run the expanded private application through the canonical loopback browser probes."""

import argparse
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Thread

from integrate import EVALUATION, REPEAT, read
from prepare import digest, write_json


def history(browser, base, site, mid, expected, helpers, screenshots):
    page = browser.new_page(viewport=helpers.VIEWPORT)
    faults = helpers.watch(page)
    page.goto(base)
    page.locator(f'a[href="viewer/match.html?match={mid}"]').click()
    helpers.viewer_ready(page)
    assert "Historical only" in page.locator("#fpedq-coverage").text_content()
    assert page.evaluate("D.rows.length") == expected["source_frames"]
    assert page.locator(".action-group").count() > 0
    assert page.evaluate("Object.entries(Q.channels).filter(([,r]) => Object.keys(r).length).map(([k])=>k)") == ["historical"]
    assert page.evaluate("Object.entries(DW).filter(([,r]) => Object.keys(r).length).map(([k])=>k)") == ["historical"]
    assert page.evaluate("D.ids") == list(map(int, read(site / "data/matches.json")[str(mid)]["ids"]))
    before = page.evaluate("presslensQualifiedSnapshot().frame")
    page.locator("#play").click()
    page.wait_for_function("start => presslensQualifiedSnapshot().frame > start", arg=before)
    page.locator("#play").click()

    def seek(period, frame):
        page.evaluate("""([period, frame]) => {
          const slider = document.querySelector('#seek');
          slider.value = String(PLNAV.exact(period, frame));
          slider.dispatchEvent(new Event('input', {bubbles:true}));
        }""", [period, frame])
        assert page.evaluate("() => [presslensQualifiedSnapshot().period,presslensQualifiedSnapshot().frame]") == [period, frame]

    empty = page.evaluate("() => D.rows.find(r => r.xy.some(p => p[0] !== null) && !Q.primary[r.period+'|'+r.frame])")
    seek(empty["period"], empty["frame"])
    assert page.evaluate("() => {const r=presslensQualifiedSnapshot();return r.data===null && r.danger===null}")
    latest = page.evaluate("() => D.rows[visibleIndices.at(-1)]")
    seek(latest["period"], latest["frame"])
    assert [int(page.locator(f"#score-{key}-value").text_content()) for key in ("home", "away")] == expected["final_score"]

    sample = read(site / f"data/explain_{mid}.json")[0]
    pid = sample["players"][0]
    page.goto(base + f'viewer/match.html?match={mid}&period={sample["period"]}&frame={sample["frame"]}&players={pid}')
    helpers.viewer_ready(page)
    assert page.evaluate("presslensQualifiedSnapshot().frame") == sample["frame"]
    assert page.evaluate("presslensQualifiedSnapshot().selected") == [str(pid)]
    for basis, reg in (("mechanical", "Q.channels"), ("danger", "DW")):
        score = page.evaluate(f"k => {reg}.historical[k].instant[0]", f'{sample["period"]}|{sample["frame"]}')
        assert max(abs(a-b) for a, b in zip(score, sample["historical"][basis][0])) <= 1e-10
    page.locator('[data-evidence="historical"] summary').first.evaluate("el => el.click()")
    assert "Collective EPP" in page.locator('[data-evidence="historical"]').first.inner_text()
    screenshots.mkdir(exist_ok=True)
    page.screenshot(path=screenshots / f"{mid}-viewer.png", animations="disabled")
    page.locator("#pl-analytics-nav").click()
    helpers.dashboard_ready(page)
    assert page.locator("#dashboard-match").input_value() == str(mid)
    assert "Historical suppression only" in page.locator("#dashboard-context").text_content()
    assert page.locator("#sort").input_value() == "avg_sae"
    assert "Selected player" not in page.locator("#player-title").text_content()
    rows = page.locator("#leader tr[data-id]")
    assert rows.count() > 0
    assert page.locator("#dashboard-match option").count() == (2 if mid in REPEAT else 5)
    assert page.locator("#back-viewer").get_attribute("href").startswith(f"viewer/match.html?match={mid}")
    selected = rows.first.get_attribute("data-id")
    helpers.select_player(page, selected)
    page.locator("#defensive-profile-link").click()
    kind = "repeat" if mid in REPEAT else "evaluation"
    population = read(site / f"data/dashboard_historical_{kind}.json.gz")
    player = next(r for r in population["native"] if r["match"] == str(mid) and r["player_id"] == selected and
                  r["framework"] == page.locator("#basis").input_value() and r["phase"] == "All phases")
    kpi = page.locator('[data-kpi="sae"] strong')
    assert abs(float(kpi.text_content().split()[0]) - player["sae"] / player["exposure"]) <= .005000001
    assert page.locator('#defensive-cards [data-metric="reachability"] strong').first.text_content() == "—"
    page.get_by_role("button", name="Expected profile").click()
    assert page.locator('#defensive-cards [data-metric="expected"] strong').first.text_content() != "—"
    page.locator("#phase").select_option("Mid-block")
    assert page.locator("#dashboard-context").text_content()
    page.locator("#phase").select_option("All phases")
    page.screenshot(path=screenshots / f"{mid}-analytics.png", animations="disabled")
    # Explanation links carry both the exact frame key and player ID into the canonical viewer.
    explanation_player = str(sample["players"][0])
    helpers.select_player(page, explanation_player)
    explanation = page.locator(f'#dashboard-evidence a[data-explanation="{mid}"]').first
    href = explanation.get_attribute("href")
    page.goto(base + href)
    helpers.viewer_ready(page)
    assert page.evaluate("presslensQualifiedSnapshot().selected") == [explanation_player]
    assert str(page.evaluate("presslensQualifiedSnapshot().frame")) == href.split("frame=")[1].split("&")[0]
    page.get_by_role("link", name="Home", exact=True).click()
    page.wait_for_url(base)
    assert not faults, faults
    page.close()
    print(mid, "historical viewer, analytics, exact explanation links and Home passed", flush=True)
    return dict(match=mid, qualified_samples=True, both_frameworks=True, unavailable_frame=True,
                native_analytics=True, scores=expected["final_score"], console_or_http_errors=faults)


def pool(browser, base, site, helpers):
    page = browser.new_page(viewport=helpers.VIEWPORT)
    faults = helpers.watch(page)
    page.goto(base + "analytics.html?population=evaluation")
    helpers.dashboard_ready(page)
    assert page.locator("#dashboard-match").input_value() == "all"
    assert page.locator("#dashboard-support").input_value() == "matched"
    assert page.locator('#dashboard-support option[value="native"]').evaluate("option => option.disabled")
    assert set(page.locator("#dashboard-match option").evaluate_all("es => es.map(e => e.value)")) == {
        "all", *map(str, EVALUATION)}
    evidence = read(site / "data/dashboard_historical_evaluation.json.gz")
    from collections import Counter
    candidates = [r for r in evidence["matched"] if r["framework"] == "danger" and r["phase"] == "All phases"]
    counts = Counter(r["player_id"] for r in candidates)
    pid = next(k for k, n in counts.items() if n > 1)
    helpers.select_player(page, pid)
    page.locator("#defensive-profile-link").click()
    matches = [r for r in candidates if r["player_id"] == pid]
    expected = sum(r["sae"] for r in matches) / sum(r["exposure"] for r in matches)
    actual = float(page.locator('[data-kpi="sae"] strong').text_content().split()[0])
    assert abs(actual - expected) <= .005000001
    page.goto(base + "analytics.html")
    helpers.dashboard_ready(page)
    assert page.locator("#dashboard-support").input_value() == "native"
    assert page.locator("#dashboard-match option").count() == 14
    assert not faults, faults
    page.close()
    return dict(stable_player_id=pid, appearances=len(matches), matched_average_sae=expected, default_development=True)


def development_home(browser, base, site, helpers):
    meta = read(site / "data/matches.json")
    page = browser.new_page(viewport=helpers.VIEWPORT)
    faults = helpers.watch(page)
    checked = []
    page.goto(base)
    assert page.locator('a[href^="viewer/"]').count() == 18
    for mid in helpers.MATCHES:
        route = "viewer/PressLens_R21B_Viewer.html" if mid == helpers.MATCHES[0] else f"viewer/match.html?match={mid}"
        page.locator(f'a[href="{route}"]').click()
        helpers.viewer_ready(page)
        assert page.evaluate("D.rows.length") == meta[mid]["frames"]
        assert page.locator(".action-group").count() > 0
        first = page.evaluate("presslensQualifiedSnapshot().frame")
        page.locator("#play").click()
        page.wait_for_function("f => presslensQualifiedSnapshot().frame > f", arg=first)
        page.locator("#play").click()
        page.get_by_role("link", name="Home", exact=True).click()
        page.wait_for_url(base)
        checked.append(mid)
        print(mid, "development viewer and Home passed", flush=True)
    assert not faults, faults
    page.close()
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("--historical-only", action="store_true")
    args = parser.parse_args()
    root = args.release.resolve()
    site, report = root / "site", root / "evidence/fpedq"
    sys.path.insert(0, str(root / "dashboard_source"))
    import verify_browser as tests

    data = read(site / "data/dashboard_r21b.json.gz")
    integration = read(report / "integration.json")
    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(tests.Quiet, directory=str(site)))
    Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_port}/"
    try:
        with tests.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(tests.CHROME) if tests.CHROME.exists() else None,
                args=["--disable-background-networking", "--disable-crash-reporter", "--disable-gpu", "--disk-cache-size=1048576"])
            result = {"chromium": browser.version, "historical": []}
            for mid in sorted(EVALUATION + REPEAT):
                result["historical"].append(history(browser, base, site, mid, integration[str(mid)], tests, report / "screenshots"))
            result["pool"] = pool(browser, base, site, tests)
            if not args.historical_only:
                result["development_viewers"] = development_home(browser, base, site, tests)
                result["default_sort"] = tests.verify_match_default_sort(browser, base, data)
                result["development_filters"] = tests.functional(browser, base, data)
                result["navigation"] = tests.round_trips(browser, base, data)
                result["playback_return"] = tests.verify_playback_return(browser, base)
                result["mobile_home"] = tests.verify_mobile_home(browser, base)
                tests.visual(browser, base, report)
                visual = read(report / "visual.json")
                assert all(c["differing_channels"] == 0 for x in visual["screenshots"].values()
                           for k, c in x.items() if k != "full")
                result["canonical_panel_comparisons"] = 14
            result["runtime_sha256"] = {file: digest(site / file) for file in (
                "index.html", "analytics.html", "dashboard.mjs", "defensive-profile.mjs", "viewer/match.html",
                "viewer/adapter.mjs", "data/index.json", "data/matches.json")}
            write_json(report / ("browser_historical.json" if args.historical_only else "browser.json"), result)
            browser.close()
    finally:
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    main()
