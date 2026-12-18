"""Run the approved route and UX regressions plus reachability-specific checks."""
import argparse
from functools import partial
import gzip
from http.server import ThreadingHTTPServer
import importlib.util
import io
import json
from pathlib import Path
import sys
from threading import Thread


def read(path):
    payload = path.read_bytes()
    return json.loads(gzip.decompress(payload) if path.suffix == ".gz" else payload)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    bundle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bundle)
    return bundle


def close(a, b):
    return abs(float(a.removesuffix("%")) - b) < .0050001


def pitch_parity(browser, approved, candidate, helpers, seeded):
    from PIL import Image, ImageChops

    report = []
    for frame in (76, 32000, 52000):
        states, screenshots = [], []
        for base in (approved, candidate):
            page = seeded(browser.new_page(viewport=helpers.VIEWPORT))
            errors = helpers.watch(page)
            page.goto(base + f"viewer/match.html?match=1899585&row={frame}&players=50951")
            helpers.viewer_ready(page)
            states.append(page.evaluate("presslensQualifiedSnapshot()"))
            raw = page.locator("#pitch").screenshot(animations="disabled")
            screenshots.append(Image.open(io.BytesIO(raw)).convert("RGB"))
            assert not errors, errors
            page.close()
        assert states[0] == states[1], f"Approved scientific snapshot differs: {frame}"
        assert screenshots[0].size == screenshots[1].size and not ImageChops.difference(*screenshots).getbbox(), (
            f"Approved pitch pixel comparison differs: {frame}")
        report.append({"frame": states[0]["frame"], "period": states[0]["period"], "pitch_pixel_identical": True})
    return report


def check_measurements(browser, base, root, helpers, seeded, captures, exhaustive):
    data = root / "site/data"
    index = read(data / "rir_index.json")
    qualification = read(root / "evidence/r65c/qualification.json")
    analytics = read(data / index["player"]["file"])
    primary = read(data / "index.json")["matches"]
    report = {"viewer": {}, "analytics": {}, "unavailable": {}, "mobile": {}}
    sample_ids = ("1899585", "1953632", "1874553", "1996435")
    page = seeded(browser.new_page(viewport=helpers.VIEWPORT))
    errors = helpers.watch(page)
    ids = list(index["matches"]) if exhaustive else sample_ids
    for mid in ids:
        info = index["matches"][mid]
        if not info.get("file"):
            continue
        viewer = read(data / info["file"])["channels"]
        report["viewer"][mid] = {}
        for channel, frames in viewer.items():
            if channel == "moving_ball":
                continue
            source = read(data / primary[mid]["channels"][channel]["mechanical"]["file"])
            example = qualification[mid][channel]["examples"]["positive_app_zero_rir"]
            key = f"{example['period']}|{example['frame']}"
            pid = example["player_id"]
            order = source[key]["players"].index(pid)
            assert frames[key][0][order] == 0
            page.goto(base + example["viewer"])
            helpers.viewer_ready(page)
            card = page.locator('#r11-context-body [data-metric="reachability"]')
            card.wait_for()
            assert card.locator("summary strong").first.text_content() == "0.00%"
            card.locator("summary").click()
            assert "all four frozen physical assumptions" in card.inner_text()
            assert "Eligible constructed trajectories" in card.inner_text()
            chosen_key = next((k for k in frames if source[k]["edge"] and
                               f"{k.split('|')[0]}|{int(k.split('|')[1]) - 1}" in frames), None)
            assert chosen_key
            prior_key = f"{chosen_key.split('|')[0]}|{int(chosen_key.split('|')[1])-1}"
            check = page.evaluate("""([k, previous, pid]) => {
              const result = PLFULL.rir.current(k, pid, 'mechanical');
              return [result.channel, result.point?.value, PLFULL.rir.recent(k, pid, 'mechanical', .1),
                      PLFULL.rir.current(previous, pid, 'mechanical').point?.value];
            }""", [chosen_key, prior_key, source[chosen_key]["players"][0]])
            assert check[0] == channel and check[2]["seconds"] == .1
            assert abs(check[2]["value"] - (check[1] + check[3]) / 2) < 1e-9
            danger_info = primary[mid]["channels"][channel]["danger"]
            dg = read(data / danger_info["file"]) if danger_info["status"] == "available" else {}
            point = page.evaluate("([k,pid]) => PLFULL.rir.current(k,pid,'danger').point", [key, pid])
            assert (point is not None) == (key in dg)
            report["viewer"][mid][channel] = {"zero_value": True, "window_mean": True, "danger_availability": True}
            if mid in ("1899585", "1874553"):
                high = qualification[mid][channel]["examples"]["high_individual_rir"]
                page.goto(base + high["viewer"])
                helpers.viewer_ready(page)
                assert close(card.locator("summary strong").first.text_content(), high["rir_pct"])
                report["viewer"][mid][channel]["positive_value"] = True
                if mid == "1899585" and channel == "historical":
                    card.locator("summary").click()
                    card.scroll_into_view_if_needed()
                    page.screenshot(path=captures / "rir_viewer_desktop.png", animations="disabled")
        pairs = analytics["matches"][mid]
        if not pairs:
            continue
        page.goto(base + "analytics.html?match=" + mid)
        helpers.dashboard_ready(page)
        assert page.locator("#sort").input_value() == "avg_sae"
        pid = page.locator("#leader tr[data-id]").first.get_attribute("data-id")
        page.locator("#leader tr[data-id]").first.click()
        page.locator("#defensive-profile-link").click()
        card = page.locator('#defensive-cards [data-metric="reachability"]')
        card.wait_for()
        support = page.locator("#dashboard-support").input_value()
        basis = page.locator("#defensive-framework").input_value()
        total, ticks = pairs[f"{support}|{basis}|All phases|{pid}"]
        assert card.get_attribute("data-ticks") == str(ticks)
        assert close(card.locator("strong").first.text_content(), 100 * total / ticks)
        card.locator("summary").click()
        assert "all four frozen physical assumptions" in card.inner_text()
        report["analytics"][mid] = {"seconds": ticks / 10, "verified_player": pid,
                                     "value": card.locator("strong").first.text_content()}
        if mid == "1899585":
            page.screenshot(path=captures / "rir_analytics_desktop.png", animations="disabled")
            if exhaustive:
                for framework in ("danger", "mechanical"):
                    page.locator("#basis").select_option(framework)
                    key = f"{support}|{framework}|All phases|{pid}"
                    if key in pairs:
                        total, ticks = pairs[key]
                        card.wait_for()
                        assert close(card.locator("strong").first.text_content(), 100 * total / ticks)
                assert page.locator("#defensive-cards [data-metric]").count() == 6
    for mid in ("1925299", "1927964"):
        page.goto(base + f"viewer/match.html?match={mid}")
        helpers.viewer_ready(page)
        page.evaluate("() => togglePlayerSelection(String(D.ids[D.rows[i].present.findIndex(Boolean)]))")
        card = page.locator('#r11-context-body [data-metric="reachability"]')
        assert card.locator("summary strong").first.text_content() == "—"
        assert "unavailable" in card.locator("summary").text_content().lower()
        page.locator("#pl-analytics-nav").click()
        helpers.dashboard_ready(page)
        page.locator("#defensive-profile-link").click()
        card = page.locator('#defensive-cards [data-metric="reachability"]')
        assert card.get_attribute("data-ticks") == "0"
        assert card.locator("strong").first.text_content() == "—"
        report["unavailable"][mid] = True
    rejected = [(mid, ch, r["key"]) for mid, channels in qualification.items() for ch, values in channels.items()
                for r in values.get("rejected", ())]
    if rejected:
        mid, ch, key = rejected[0]
        info = primary[mid]["channels"][ch]["mechanical"]
        pid = read(data / info["file"])[key]["players"][0]
        p, f = key.split("|")
        page.goto(base + f"viewer/match.html?match={mid}&period={p}&frame={f}&players={pid}")
        helpers.viewer_ready(page)
        card = page.locator('#r11-context-body [data-metric="reachability"]')
        assert card.locator("summary strong").first.text_content() == "—"
        assert page.locator('#r11-context-body [data-kpi="actual"] b').text_content() != "—"
        report["rejected_frame"] = [mid, ch, key]
    page.goto(base + "viewer/match.html?match=1899585&period=1&frame=250")
    helpers.viewer_ready(page)
    comparator = page.evaluate("""() => Object.keys(Q.channels.moving_ball).some(key =>
        PLFULL.rir.current(key,Q.channels.moving_ball[key].players[0],'mechanical').comparator?.routes > 0)""")
    assert comparator
    report["moving_ball_comparator"] = True
    assert not errors, errors
    page.close()

    original = qualification["1899585"]["historical"]["examples"]["high_individual_rir"]
    phone = seeded(browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True))
    for page_type, route, card_id in (
        ("viewer", original["viewer"], '#r11-context-body [data-metric="reachability"]'),
        ("analytics", "analytics.html?match=1899585", '#defensive-cards [data-metric="reachability"]'),
    ):
        phone.goto(base + route)
        if page_type == "viewer":
            helpers.viewer_ready(phone)
        else:
            helpers.dashboard_ready(phone)
            phone.locator("#leader tr[data-id]").first.click()
            phone.locator("#defensive-profile-link").click()
        card = phone.locator(card_id)
        card.wait_for()
        card.locator("summary").scroll_into_view_if_needed()
        assert card.evaluate("""el => {
          const r=el.getBoundingClientRect(); return r.left>=0 && r.right<=innerWidth;
        }""")
        phone.screenshot(path=captures / f"rir_{page_type}_mobile.png", animations="disabled")
        report["mobile"][page_type] = True
    phone.close()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--regression-only", action="store_true")
    parser.add_argument("--reachability-only", action="store_true")
    parser.add_argument("--approved", type=Path, default=Path.home() / "Documents/PressLens_Final_Release_Candidate")
    args = parser.parse_args()
    root = args.candidate.resolve()
    evidence = root / "evidence/r65c"
    captures = evidence / "screenshots"
    captures.mkdir(exist_ok=True)
    for path in (root / "dashboard_source", root / "unified_source/fpedq"):
        sys.path.insert(0, str(path))
    import verify_browser as helpers
    import verify_unified as unified

    ux_path = root / "unified_source/fpedq/experience"
    sys.path.insert(0, str(ux_path))
    try:
        ux = load("approved_experience_checks", ux_path / "verify.py")
    finally:
        sys.path.remove(str(ux_path))
    server = load("private_server", root / "serve_presslens.py")

    class Quiet(server.PressLensHandler):
        def log_message(self, *_):
            pass

    site = root / "site"
    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(site)))
    Thread(target=http.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{http.server_port}/"
    approved = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(args.approved / "site")))
    Thread(target=approved.serve_forever, daemon=True).start()
    approved_base = f"http://127.0.0.1:{approved.server_port}/"
    report = {}
    try:
        with helpers.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(helpers.CHROME), args=[
                "--disable-background-networking", "--disable-crash-reporter", "--disable-gpu",
                "--disk-cache-size=1048576",
            ])
            report["chromium"] = browser.version
            if not args.regression_only:
                report["reachability"] = check_measurements(browser, base, root, helpers, ux.seeded, captures, not args.smoke)
            if not args.smoke and not args.reachability_only:
                report["guide"] = ux.guide(browser, base, helpers, captures)
                report["popovers"] = ux.popovers(browser, base, helpers, captures)
                returning = ux.ReturningBrowser(browser)
                matches = read(site / "data/matches.json")
                index = read(site / "data/index.json")["matches"]
                report["all_match_routes"] = [unified.viewer(returning, base, mid, meta, index[mid], helpers, site, captures)
                                               for mid, meta in matches.items()]
                report["historical_populations"] = unified.population_parity(returning, base, helpers, site)
                report["dashboard_filters"] = helpers.functional(returning, base, unified.read(site / "data/dashboard_r21b.json.gz"))
                report["mobile_home"] = helpers.verify_mobile_home(returning, base)
                legacy = {}
                for name, url in (("approved", approved_base), ("candidate", base)):
                    try:
                        legacy[name] = unified.reference_parity(returning, url, helpers, captures)
                    except ValueError as exc:
                        if str(exc) != "Archived and shared pitch displays differ":
                            raise
                        legacy[name] = str(exc)
                assert legacy["approved"] == legacy["candidate"], legacy
                report["archived_pitch_comparison"] = legacy
                report["approved_pitch_parity"] = pitch_parity(browser, approved_base, base, helpers, ux.seeded)
            browser.close()
    finally:
        http.shutdown()
        http.server_close()
        approved.shutdown()
        approved.server_close()
    output = "browser_smoke.json" if args.smoke else "reachability_browser.json" if args.reachability_only else "browser.json"
    (evidence / output).write_text(json.dumps(report, indent=2) + "\n")
    print("Browser verification passed", flush=True)


if __name__ == "__main__":
    main()
