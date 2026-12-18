"""Run the dashboard and viewer regressions through the packaged loopback HTTP handler."""

import argparse
from functools import partial
import gzip
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import re
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from build_dashboard import DASHBOARD, DASHBOARD_SHA, MATCHES, VIEWERS, digest, read_json, write_json
from serve_presslens import PressLensHandler


VIEWPORT = {"width": 1600, "height": 1100}
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
PANELS = {"summary": "#summary", "leaderboard": "section:has(#leader)", "scatter": "#plot",
          "profile": "#profile", "benchmark": "#benchmark", "phases": "#phases", "dual": "#dual"}


class Quiet(PressLensHandler):
    def log_message(self, *_):
        pass


def watch(page):
    faults = []
    def record(exc):
        faults.append(str(exc))
        print("Browser error:", getattr(exc, "stack", exc), flush=True)
    page.on("pageerror", record)
    page.on("console", lambda msg: faults.append(msg.text) if msg.type == "error" else None)
    page.on("response", lambda res: faults.append(f"{res.status} {res.url}") if res.status >= 400 else None)
    page.on("requestfailed", lambda req: faults.append(f"{req.url}: {req.failure}"))
    return faults


def dashboard_ready(page, reference=False):
    page.wait_for_function("document.querySelector('#leader tr[data-id]')" if reference
                           else "document.documentElement.dataset.analyticsReady==='true'", timeout=30000)
    page.evaluate("document.fonts.ready")


def viewer_ready(page):
    try:
        page.wait_for_function("document.documentElement.dataset.presslensNavigation==='ready'", timeout=35000)
    except Exception:
        print("Viewer initialization stalled:", page.url, page.locator("#heading").text_content(timeout=2000), flush=True)
        raise


def select_player(page, pid):
    page.locator(f'#leader tr[data-id="{pid}"]').evaluate("el => el.click()")
    assert page.locator("#leader tr.selected").get_attribute("data-id") == str(pid)


def capture(page, directory, state, version):
    page.evaluate("scrollTo(0,0)")
    page.mouse.move(0, 0)
    page.screenshot(path=directory / f"{state}-{version}-full.png", full_page=True, animations="disabled")
    for name, selector in PANELS.items():
        page.locator(selector).screenshot(path=directory / f"{state}-{version}-{name}.png", animations="disabled")


def compare(directory, state, name):
    a = directory / f"{state}-original-{name}.png"
    b = directory / f"{state}-adapted-{name}.png"
    with Image.open(a) as left, Image.open(b) as right:
        result = {"original": list(left.size), "adapted": list(right.size)}
        if left.size != right.size:
            result.update(differing_channels=None, max_per_channel=None)
            return result
        delta = ImageChops.difference(left.convert("RGB"), right.convert("RGB"))
        counts = delta.histogram()
        changed = sum(v for j, v in enumerate(counts) if j % 256)
        result.update(differing_channels=changed,
                      max_per_channel=max((j % 256 for j, v in enumerate(counts) if v), default=0))
        difference = directory / f"{state}-difference-{name}.png"
        if changed and name != "full":
            delta.save(difference)
        elif difference.exists():
            difference.unlink()
        return result


def visual(browser, base, report):
    path = report / "screenshots"
    path.mkdir(exist_ok=True)
    evidence = {}
    for version, route in (("original", "reference/" + DASHBOARD), ("adapted", "analytics.html?match=1899585")):
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
        faults = watch(page)
        page.goto(base + route, wait_until="domcontentloaded")
        dashboard_ready(page, reference=version == "original")
        capture(page, path, "default", version)
        page.locator("#basis").select_option("mechanical")
        page.locator("#phase").select_option("Mid-block")
        page.locator("#team").select_option(label="Auckland FC")
        page.locator("#group").select_option("Full-backs / Wing-backs")
        page.locator("#position").select_option("RB")
        page.locator("#min").fill("10")
        page.locator("#min").dispatch_event("change")
        page.locator('th[data-sort="sae_pp_seconds"]').click()
        select_player(page, "4322")
        capture(page, path, "filtered", version)
        evidence[version] = {"player": page.locator("#player-title").inner_text(),
                             "row_count": page.locator("#leader tr[data-id]").count(), "console_or_http_errors": faults}
        page.close()
    comparisons = {state: {name: compare(path, state, name) for name in ["full", *PANELS]}
                   for state in ("default", "filtered")}
    assert evidence["original"] == evidence["adapted"], evidence
    assert not evidence["adapted"]["console_or_http_errors"], evidence
    result = dict(viewport=VIEWPORT, screenshots=comparisons, profile=evidence)
    write_json(report / "visual.json", result)
    assert all(s[name]["differing_channels"] == 0 for s in comparisons.values() for name in PANELS), comparisons
    print("Dashboard screenshot comparisons saved", flush=True)
    return result


def exact(page, frame):
    page.locator("#frame-jump").fill(str(frame))
    page.locator("#frame-go").click()
    assert page.evaluate("presslensQualifiedSnapshot().frame") == frame


def verify_home_and_viewers(browser, base, metadata):
    results = []
    with browser.new_context(viewport=VIEWPORT) as context:
        page = context.new_page()
        faults = watch(page)
        page.goto(base)
        assert page.locator('a[href^="viewer/"]').count() == 13
        for mid in MATCHES:
            expected_path = "viewer/PressLens_R21B_Viewer.html" if mid == MATCHES[0] else f"viewer/match.html?match={mid}"
            page.locator(f'a[href="{expected_path}"]').click()
            viewer_ready(page)
            original = page.evaluate("""() => ({frames:D.rows.length,players:D.ids,home:D.home,away:D.away,
                                                 controls:['play','seek','history','history-danger','ev-list','sae-body']
                                                   .every(id=>!!document.getElementById(id))})""")
            assert original == dict(frames=metadata[mid]["frames"], players=list(map(int, metadata[mid]["ids"])),
                                    home=metadata[mid]["home"], away=metadata[mid]["away"], controls=True)
            assert page.locator(".action-group").count() > 0
            play = page.locator("#play")
            start = page.evaluate("presslensQualifiedSnapshot().frame")
            play.click()
            page.wait_for_function("start => presslensQualifiedSnapshot().frame > start", arg=start)
            play.click()
            assert "Play" in play.inner_text()
            home = page.get_by_role("link", name="Home", exact=True)
            assert home.get_attribute("href") == base
            box = home.bounding_box()
            assert box["y"] <= 8 and box["x"] <= 12
            page.locator("body").evaluate("body => { body.tabIndex = -1; body.focus(); }")
            page.keyboard.press("Tab")
            assert home.evaluate("e => e.matches(':focus-visible')")
            page.keyboard.press("Enter")
            page.wait_for_url(base)
            results.append(mid)
            print(mid, "canonical viewer and keyboard Home passed", flush=True)
        page.get_by_role("link", name="Player Analytics", exact=True).click()
        dashboard_ready(page)
        assert page.locator("#dashboard-match").input_value() == "all"
        assert page.locator("#basis").input_value() == "danger"
        home = page.get_by_role("link", name="Home", exact=True)
        box = home.bounding_box()
        assert box["x"] <= 12 and box["y"] <= 8
        home.click()
        page.wait_for_url(base)
        assert not faults, faults
    return results


def verify_match_default_sort(browser, base, data):
    page = browser.new_page(viewport=VIEWPORT)
    faults = watch(page)
    opened, switched = [], []

    def assert_average_order(mid):
        assert page.locator("#sort").input_value() == "avg_sae"
        scores = {r["player_id"]: (r["app"] - r["epp"]) / r["exposure"] for r in data["native"]
                  if r["match"] == mid and r["framework"] == "danger" and r["phase"] == "All phases"}
        ids = page.locator("#leader tr[data-id]").evaluate_all("rows => rows.map(row => row.dataset.id)")
        assert len(ids) == len(scores) and set(ids) == set(scores), mid
        assert all(scores[a] >= scores[b] - 1e-10 for a, b in zip(ids, ids[1:])), mid

    for mid in MATCHES:
        page.goto(base + f"analytics.html?match={mid}", wait_until="domcontentloaded")
        dashboard_ready(page)
        assert_average_order(mid)
        opened.append(mid)

    for mid in MATCHES:
        page.locator("#sort").select_option("sae_pp_seconds")
        page.locator("#dashboard-match").select_option(mid)
        assert_average_order(mid)
        switched.append(mid)

    page.locator("#sort").select_option("avg_app")
    page.locator("#dashboard-support").select_option("matched")
    assert page.locator("#sort").input_value() == "avg_app"
    assert not faults, faults
    page.close()
    print("Average SAE default verified on open and switch for all 13 matches", flush=True)
    return {"opened": opened, "switched": switched}


def verify_defensive_profile(browser, base, data, diagnostics, screenshots):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    faults = watch(page)
    actual = ("attacker", "lane", "closing", "reachability", "coverage")
    expected = ("team", "share", "expected")
    fields = diagnostics["fields"]

    def assert_profile(kind, mids, basis, phase, metrics):
        pid = page.locator("#leader tr.selected").get_attribute("data-id")
        rows = [r for r in data[kind] if r["player_id"] == pid and r["framework"] == basis
                and r["phase"] == phase and r["match"] in mids]
        app, epp, exposure = (sum(r[k] for r in rows) for k in ("app", "epp", "exposure"))
        for label, value in (("expected", epp), ("actual", app), ("sae", app-epp)):
            display = page.locator(f'#defensive-kpis [data-kpi="{label}"] strong').text_content()
            assert abs(float(display.split()[0]) - value / exposure) <= .0050000001
        key = "|".join((kind, basis, phase, pid))
        for metric in metrics:
            card = page.locator(f'#defensive-cards [data-metric="{metric}"]')
            values = [diagnostics["matches"][mid][key][fields.index(metric)] for mid in mids
                      if key in diagnostics["matches"][mid]]
            total, ticks = map(sum, zip(*values))
            assert int(card.get_attribute("data-ticks")) == ticks
            measured = card.locator("strong").first.text_content()
            if not ticks:
                assert measured == "—"
                continue
            scale = 100 if metric in {"reachability", "coverage", "share"} else 1
            assert abs(float(measured.split()[0].rstrip("%")) - scale * total / ticks) <= .0050000001
        name = rows[0]["player"]
        assert page.locator("#defensive-player").text_content().startswith(name + " · ")
        return pid

    for mid in MATCHES:
        page.goto(base + f"analytics.html?match={mid}", wait_until="domcontentloaded")
        dashboard_ready(page)
        assert not page.locator("#defensive-profile").evaluate("panel => panel.open")
        page.locator("#defensive-profile-link").click()
        assert_profile("native", [mid], "danger", "All phases", actual)
    page.locator("#defensive-framework").select_option("mechanical")
    page.locator("#dashboard-support").select_option("matched")
    page.locator("#phase").select_option("Mid-block")
    pid = assert_profile("matched", [MATCHES[-1]], "mechanical", "Mid-block", actual)
    cohort = page.locator("#defensive-cohort")
    cohort.select_option("all")
    key_prefix = "matched|mechanical|Mid-block|"
    records = diagnostics["matches"][MATCHES[-1]]
    i = fields.index("coverage")
    total, count = records[key_prefix + pid][i]
    refs = [values[i][0] / values[i][1] for key, values in records.items()
            if key.startswith(key_prefix) and key != key_prefix + pid and values[i][1]]
    differences = [total / count - value for value in refs]
    rank = 100 * sum(.5 if abs(v) < 1e-9 else int(v > 0) for v in differences) / len(refs)
    assert int(page.locator('[data-metric="coverage"] strong').nth(1).text_content()) == int(rank + .5)
    assert "All other eligible defenders" in page.locator("#defensive-status").text_content()

    change = page.locator(f'#leader tr[data-id]:not([data-id="{pid}"])').first.get_attribute("data-id")
    select_player(page, change)
    page.get_by_role("button", name="Expected profile").click()
    assert_profile("matched", [MATCHES[-1]], "mechanical", "Mid-block", expected)
    page.locator('#defensive-cards [data-metric="share"] summary').click()
    assert page.locator('#defensive-cards [data-metric="share"]').evaluate("card => card.open")
    page.get_by_role("button", name="Actual profile").click()
    assert page.locator('[data-metric="reachability"] strong').first.text_content() == "—"
    page.locator("#dashboard-match").select_option("all")
    page.locator("#phase").select_option("All phases")
    page.locator("#basis").select_option("mechanical")
    select_player(page, "4322")
    assert_profile("matched", MATCHES, "mechanical", "All phases", actual)
    panel = page.locator("#defensive-profile")
    assert panel.evaluate("panel => panel.scrollWidth <= panel.clientWidth")
    panel.evaluate("panel => panel.scrollIntoView({block:'start'})")
    home = page.locator("#presslens-home").bounding_box()
    assert panel.bounding_box()["y"] >= home["y"] + home["height"]
    screenshots.mkdir(exist_ok=True)
    page.screenshot(path=screenshots / "comparative-defensive-profile-mobile.png", animations="disabled")
    assert not faults, faults
    page.close()
    print("Comparative Defensive Profile verified across all 13 matches and pooled appearances", flush=True)
    return dict(matches=list(MATCHES), matched_phase=True, pooled=True, mobile=True)


def profile_numbers(page, support, matches, player):
    rows = [r for r in support if r["phase"] == "All phases" and r["player_id"] == player and r["match"] in matches]
    tiles = page.locator("#profile .big").all_text_contents()
    counts = page.locator("#profile .tile small:nth-child(3)").all_text_contents()
    for i, basis in enumerate(("mechanical", "danger")):
        relevant = [r for r in rows if r["framework"] == basis]
        app, epp, exposure = (sum(r[k] for r in relevant) for k in ("app", "epp", "exposure"))
        assert exposure > 0
        assert abs(float(tiles[i]) - (app-epp)/exposure) <= .0050000001
        assert abs(float(tiles[i+2]) - (app-epp)) <= .0050000001
        assert abs(float(counts[i].split()[0]) - exposure) <= .0500000001
    return tiles


def functional(browser, base, data):
    page = browser.new_page(viewport=VIEWPORT)
    faults = watch(page)
    page.goto(base + "analytics.html")
    dashboard_ready(page)
    assert page.locator("#leader tr[data-id]").count() == 216
    select_player(page, "4322")
    assert page.locator("#player-title").inner_text().startswith("H. Sakai")
    assert len(page.locator("#dashboard-evidence ul").first.locator("li").all()) == 5
    native = profile_numbers(page, data["native"], set(MATCHES), "4322")
    page.locator("#dashboard-support").select_option("matched")
    shared = profile_numbers(page, data["matched"], set(MATCHES), "4322")
    assert native != shared and "same archived certified intervals" in page.locator("#dashboard-dual-note").inner_text()
    page.locator("#dashboard-support").select_option("native")
    page.locator("#dashboard-match").select_option("1899585")
    page.locator("#basis").select_option("mechanical")
    page.locator("#phase").select_option("Mid-block")
    page.locator("#team").select_option(label="Auckland FC")
    page.locator("#group").select_option("Full-backs / Wing-backs")
    page.locator("#position").select_option("RB")
    scroll = page.locator("#leader tr[data-id]")
    assert scroll.count() == 1
    select_player(page, "4322")
    assert "Percentile unavailable · singleton" in page.locator("#benchmark").inner_text()
    page.locator("#reset").click()
    page.locator('th[data-sort="sae_pp_seconds"]').click()
    values = [float(v) for v in page.locator("#leader tr[data-id] td:nth-child(5)").all_inner_texts()]
    assert values == sorted(values, reverse=True)
    row_count = page.locator("#leader tr[data-id]").count()
    assert page.locator("#plot circle").count() == row_count
    first_circle = page.locator("#plot circle").first
    assert "Exposure" in first_circle.locator("title").text_content()
    first_circle.focus()
    page.keyboard.press("Enter")
    assert page.locator("#leader tr.selected").count() == 1
    page.locator("#min").fill("999999")
    page.locator("#min").dispatch_event("change")
    assert "No qualified measurements" in page.locator("#leader").inner_text()
    assert page.locator("#plot circle").count() == 0
    page.locator("#reset").click()

    # A qualified near-zero observation remains numeric at display precision.
    zero = next(r for r in data["native"] if abs(r["sae"]/r["exposure"]) < .005 and
                r["phase"] not in ("Unallocated phase", "All phases"))
    page.locator("#dashboard-match").select_option(zero["match"])
    page.locator("#basis").select_option(zero["framework"])
    page.locator("#phase").select_option(zero["phase"])
    select_player(page, zero["player_id"])
    assert page.locator("#leader tr.selected td").nth(3).inner_text() == "0.00"
    base_rows = {(r["match"],r["player_id"],r["framework"],r["phase"]) for r in data["native"]}
    phases = {"High block", "Mid-block", "Low block", "Defensive transition", "Defending direct play",
              "Defending quick break", "Defending set play", "Chaotic"}
    missing = next((r, p) for r in data["native"] if r["phase"] == "All phases"
                   for p in sorted(phases) if (r["match"],r["player_id"],r["framework"],p) not in base_rows)
    raw, phase = missing
    page.locator("#dashboard-match").select_option(raw["match"])
    page.locator("#basis").select_option(raw["framework"])
    page.locator("#phase").select_option("All phases")
    select_player(page, raw["player_id"])
    bar = page.locator(".phasebar").filter(has_text=phase)
    assert "No exposure" in bar.inner_text() and bar.locator(".value").inner_text() == "—"
    covered_appearances = {(r["match"], r["player_id"]) for r in data["native"] if r["phase"] == "All phases"}
    uncovered_match, uncovered_id = next((mid, str(pid)) for mid, meta in data["matches"].items() for pid in meta["ids"]
        if (mid, str(pid)) not in covered_appearances and str(pid) in meta["players"])
    page.goto(base + f"analytics.html?match={uncovered_match}&players={uncovered_id}")
    dashboard_ready(page)
    player = data["matches"][uncovered_match]["players"][uncovered_id]["name"]
    assert page.locator("#player-title").inner_text().startswith(player + " ·")
    assert page.locator("#leader tr.selected").count() == 0
    assert page.locator("#profile .big").all_text_contents() == ["—"] * 4
    assert not faults, faults
    page.close()
    print("Dashboard filters, ranking, pooling and missing coverage passed", flush=True)
    return dict(pooled_player="4322", appearances=5, numeric_zero_at_display_precision=zero,
                unavailable_phase=phase, uncovered_appearance=[uncovered_match, uncovered_id], chart_rows=row_count)


def round_trips(browser, base, data):
    page = browser.new_page(viewport=VIEWPORT)
    faults = watch(page)
    page.goto(base + "viewer/match.html?match=1953632&period=1&frame=36&players=10549")
    viewer_ready(page)
    page.locator("#pl-analytics-nav").click()
    dashboard_ready(page)
    assert parse_qs(urlsplit(page.url).query)["context"]
    assert page.locator("#player-title").inner_text().startswith("T. Sainsbury")
    assert page.locator("#dashboard-match").input_value() == "1953632"
    page.locator("#back-viewer").click()
    viewer_ready(page)
    assert page.evaluate("() => [presslensQualifiedSnapshot().frame,presslensQualifiedSnapshot().selected]") == [36, ["10549"]]
    print("Viewer selection and frame round trip passed", flush=True)
    page.go_forward(wait_until="domcontentloaded")
    dashboard_ready(page)
    assert page.locator("#leader tr.selected").get_attribute("data-id") == "10549"
    page.locator("#dashboard-contextual summary").click()
    explanation = page.locator('a[data-explanation="1953632"]').first
    explanation_query = parse_qs(urlsplit(explanation.get_attribute("href")).query)
    explanation.click()
    viewer_ready(page)
    assert page.evaluate("presslensQualifiedSnapshot().frame") == int(explanation_query["frame"][0])
    assert page.locator("#r11-context-body .r13d-root").get_attribute("data-view") == "actual"
    print("Archived explanation link passed", flush=True)
    page.locator("#presslens-home").click()
    page.wait_for_url(base)
    page.get_by_role("link", name="Player Analytics", exact=True).click()
    dashboard_ready(page)
    page.locator("#dashboard-match").select_option("1953632")
    page.locator("#basis").select_option("mechanical")
    seq = next(s for s in data["sequences"] if s["match"] == "1953632" and s["framework"] == "mechanical")
    select_player(page, seq["player_id"])
    page.locator("#dashboard-contextual summary").click()
    link = page.locator('a[data-replay="1953632"]').first
    replay = parse_qs(urlsplit(link.get_attribute("href")).query)
    link.click()
    viewer_ready(page)
    assert page.evaluate("presslensQualifiedSnapshot().frame") == int(replay["frame"][0])
    page.locator("#speed").select_option("4")
    page.locator("#play").click()
    page.wait_for_function("""end => presslensQualifiedSnapshot().frame === end &&
      document.querySelector('#play').textContent.includes('Play')""", arg=int(replay["end"][0]), timeout=30000)
    print("Tactical replay endpoint passed", flush=True)
    page.locator("#presslens-home").click()
    page.wait_for_url(base)
    page.locator('a[href="viewer/PressLens_R21B_Viewer.html"]').click()
    viewer_ready(page)
    print("Original match opened from the selector", flush=True)
    exact(page, 45)
    player = page.evaluate("presslensQualifiedSnapshot().data.players[0]")
    page.evaluate("id => togglePlayerSelection(String(id))", player)
    page.locator("#pl-player-analytics").click()
    dashboard_ready(page)
    print("Original viewer opened the correct dashboard appearance", flush=True)
    assert page.locator("#dashboard-match").input_value() == "1899585"
    assert page.locator("#leader tr.selected").get_attribute("data-id") == str(player)
    page.locator("#back-viewer").click()
    viewer_ready(page)
    assert page.evaluate("() => [presslensQualifiedSnapshot().frame,presslensQualifiedSnapshot().selected]") == [45, [str(player)]]
    assert not faults, faults
    page.close()
    return dict(additional_match="1953632", additional_player="10549", restored_frame=36, dashboard_forward=True,
                original_player=player, original_frame=45, tactical_replay=replay, explanation=explanation_query)


def verify_playback_return(browser, base):
    page = browser.new_page(viewport=VIEWPORT)
    faults = watch(page)
    page.goto(base + "viewer/match.html?match=1953632&period=1&frame=100&players=10549")
    viewer_ready(page)
    start = page.evaluate("""() => {
      document.querySelector('#play').click();
      const frame=presslensQualifiedSnapshot().frame;
      document.querySelector('#pl-analytics-nav').click();
      return frame;
    }""")
    dashboard_ready(page)
    page.locator("#back-viewer").click()
    viewer_ready(page)
    assert page.locator("#play").inner_text().find("Pause") >= 0
    assert page.evaluate("presslensQualifiedSnapshot().frame") >= start
    page.locator("#play").click()
    action = page.evaluate("""() => {
      const events=JSON.parse(document.querySelector('#provenance-json').textContent).events;
      const groups=[...document.querySelectorAll('.action-group')];
      const event=events.find(e=>e.p===1&&e.e-e.s>=15&&groups.some(g=>g.dataset.rootId===e.id));
      if(!event)throw Error('No long provider action is visible');
      const group=groups.find(g=>g.dataset.rootId===event.id);
      group.querySelector('.ev-action-stack button').click();
      const play=document.querySelector('#play');
      if(play.textContent.includes('Pause'))play.click();
      const frame=presslensQualifiedSnapshot().frame+3;
      const slider=document.querySelector('#seek');
      slider.value=PLNAV.exact(1,frame);
      slider.dispatchEvent(new Event('input',{bubbles:true}));
      return [event.id,presslensQualifiedSnapshot().frame];
    }""")
    assert page.locator("#mode-action").get_attribute("aria-pressed") == "true"
    page.locator("#pl-analytics-nav").click()
    dashboard_ready(page)
    page.locator("#back-viewer").click()
    viewer_ready(page)
    assert page.locator("#mode-action").get_attribute("aria-pressed") == "true"
    assert page.evaluate("presslensQualifiedSnapshot().frame") == action[1]
    assert page.evaluate("presslensQualifiedSnapshot().selected") == ["10549"]
    assert page.locator('.action-group[aria-current="true"]').first.get_attribute("data-root-id") == action[0]
    assert not faults, faults
    page.close()
    return dict(resumed_playing=True, action=action[0], exact_action_frame=action[1])


def verify_mobile_home(browser, base):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    faults = watch(page)
    for route in ("analytics.html", "viewer/match.html?match=1953632"):
        page.goto(base + route, wait_until="domcontentloaded")
        if route.startswith("viewer"):
            viewer_ready(page)
        else:
            dashboard_ready(page)
        box = page.locator("#presslens-home").bounding_box()
        assert box["x"] <= 12 and box["y"] <= 8
        overlaps = page.evaluate("""() => {
          const button=document.querySelector('#presslens-home').getBoundingClientRect();
          const r=document.createRange();r.selectNodeContents(document.querySelector('h1'));
          return [...r.getClientRects()].some(x=>x.left<button.right&&x.right>button.left&&
                                                 x.top<button.bottom&&x.bottom>button.top);
        }""")
        assert not overlaps, route
        page.get_by_role("link", name="Home", exact=True).click()
        page.wait_for_url(base)
    assert not faults, faults
    page.close()
    return {"width": 390, "height": 844}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("release", type=Path)
    p.add_argument("--visual-only", action="store_true")
    p.add_argument("--functional-only", action="store_true")
    args = p.parse_args()
    site = args.release / "site"
    report = args.release / "evidence/dashboard"
    source = read_json(report / "source.json")
    assert digest(site / DASHBOARD) == DASHBOARD_SHA
    assert {rel: digest(site / rel) for rel in VIEWERS} == source["viewer_originals"]
    data = json.loads(gzip.decompress((site / "data/dashboard_r21b.json.gz").read_bytes()))
    diagnostics = json.loads(gzip.decompress((site / "data/dashboard_defensive_profile.json.gz").read_bytes()))
    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(site)))
    Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_port}/"
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(CHROME) if CHROME.exists() else None,
                args=["--disable-background-networking", "--disable-crash-reporter", "--disable-gpu", "--disk-cache-size=1048576"])
            if not args.functional_only:
                visual(browser, base, report)
            if not args.visual_only:
                result = dict(chromium=browser.version, match_viewer_home=verify_home_and_viewers(browser, base, data["matches"]),
                              match_default_sort=verify_match_default_sort(browser, base, data),
                              defensive_profile=verify_defensive_profile(browser, base, data, diagnostics, report / "screenshots"),
                              functional=functional(browser, base, data), navigation=round_trips(browser, base, data),
                              playback_return=verify_playback_return(browser, base), mobile_home=verify_mobile_home(browser, base),
                              runtime_sha256={file: digest(site / file) for file in
                                  ("analytics.html", "dashboard.mjs", "defensive-profile.mjs", "dashboard-navigation.css",
                                   "navigation.js", "data/dashboard_r21b.json.gz", "data/dashboard_defensive_profile.json.gz")})
                write_json(report / "browser.json", result)
                print("Functional and navigation verification complete", flush=True)
            browser.close()
    finally:
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    main()
