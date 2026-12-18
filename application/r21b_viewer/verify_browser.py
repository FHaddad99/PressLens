"""Exercise the private viewer and numerical results through an actual HTTP server."""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import threading

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from build import CANONICAL, CANONICAL_SHA, FRAMEWORKS, read_json, release_manifest, sha, write_json


VIEWPORT = {"width": 1600, "height": 1000}
INSTANT_TOL = 1e-10
INTEGRATED_TOL = 1e-8
CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, reference, **kwargs):
        self.reference = reference
        super().__init__(*args, **kwargs)

    def translate_path(self, path):
        if path.split("?", 1)[0] == f"/reference/{CANONICAL}":
            return str(self.reference)
        return super().translate_path(path)

    def do_GET(self):
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, *args):
        pass


def errors(page):
    problems = []
    page.on("pageerror", lambda exc: problems.append(str(exc)))
    page.on("console", lambda event: problems.append(event.text) if event.type == "error" else None)
    page.on("requestfailed", lambda req: problems.append(f"{req.url}: {req.failure}"))
    page.on("response", lambda res: problems.append(f"{res.status} {res.url}") if res.status >= 400 else None)
    return problems


def ready(page):
    page.wait_for_function("typeof presslensQualifiedSnapshot === 'function' && document.querySelector('.action-group')",
                           timeout=90000)


def seek(page, period, frame):
    page.evaluate("""frame => {
      document.getElementById('frame-jump').value = frame;
      document.getElementById('frame-go').click();
    }""", frame)
    actual = page.evaluate("() => [presslensQualifiedSnapshot().period, presslensQualifiedSnapshot().frame]")
    assert actual == [period, frame], ([period, frame], actual)


def screenshot(page, path):
    page.evaluate("document.fonts.ready")
    page.screenshot(path=path, full_page=True, animations="disabled", timeout=60000)


def click_action(page):
    action = page.locator(".action-group").first
    action.locator("summary").click()
    assert action.get_attribute("open") is not None
    action.get_by_role("button", name="Action only", exact=True).evaluate("""e => {
      e.click();
      const play = document.getElementById('play');
      if (play.textContent.includes('Pause')) play.click();
    }""")
    assert page.locator('#mode-action').get_attribute("aria-pressed") == "true"
    return action


def playback(page):
    before = page.evaluate("presslensQualifiedSnapshot().frame")
    page.locator("#play").click()
    page.wait_for_function("({before}) => presslensQualifiedSnapshot().frame > before", arg={"before": before})
    page.locator("#play").click()
    assert "Play" in page.locator("#play").inner_text()
    page.locator("body").evaluate("e => { e.tabIndex = -1; e.focus(); }")
    before = page.evaluate("presslensQualifiedSnapshot().frame")
    page.keyboard.press("Space")
    page.wait_for_function("({before}) => presslensQualifiedSnapshot().frame > before", arg={"before": before})
    page.keyboard.press("Space")
    assert "Play" in page.locator("#play").inner_text()


def visual_regression(browser, base, release):
    files = release / "evidence" / "screenshots"
    files.mkdir(exist_ok=True)
    log = {}
    for route, label in [(f"reference/{CANONICAL}", "immutable"), (f"viewer/{CANONICAL}", "release")]:
        page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
        problems = errors(page)
        page.goto(base + route, wait_until="domcontentloaded", timeout=90000)
        ready(page)
        assert page.locator("#score-home-name").inner_text() == "Auckland FC"
        screenshot(page, files / f"1899585_{label}_initial.png")
        seek(page, 1, 45)
        player = page.evaluate("presslensQualifiedSnapshot().data.players[0]")
        page.locator(f'#sae-body tr[data-player-id="{player}"]').click()
        page.locator("#r13d-basis").select_option("danger")
        screenshot(page, files / f"1899585_{label}_expected.png")
        page.get_by_role("button", name="Actual profile", exact=True).click()
        page.locator("#rank-window").select_option("instant")
        screenshot(page, files / f"1899585_{label}_actual.png")
        page.keyboard.press("Escape")
        click_action(page)
        screenshot(page, files / f"1899585_{label}_action.png")
        page.locator("#mode-full").evaluate("e => e.click()")
        playback(page)
        seek(page, 1, 45)
        page.locator(f'#sae-body tr[data-player-id="{player}"]').click()
        page.locator("#pl-analytics-nav").click()
        page.wait_for_url(re.compile(r"/PressLens_R21B_Player_Analytics\.html#"))
        page.locator("#back-viewer").click()
        ready(page)
        assert page.evaluate("() => [presslensQualifiedSnapshot().frame,presslensQualifiedSnapshot().selected]") == [45, [str(player)]]
        assert not problems, problems
        page.close()
    for state in ("initial", "expected", "actual", "action"):
        with Image.open(files / f"1899585_immutable_{state}.png") as a, Image.open(files / f"1899585_release_{state}.png") as b:
            assert a.size == b.size
            diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
            hist = diff.histogram()
            changed = sum(n for i, n in enumerate(hist) if i % 256)
            log[state] = {"size": list(a.size), "differing_rgb_channels": changed, "max_per_channel": max(
                (i % 256 for i, n in enumerate(hist) if n), default=0)}
            if changed:
                diff.save(files / f"1899585_diff_{state}.png")
    write_json(release / "evidence" / "1899585_visual.json", log)
    assert all(state["differing_rgb_channels"] == 0 for state in log.values()), log
    return log


def error_max(actual, expected, values):
    assert len(actual) == len(expected), (actual, expected)
    differences = [abs(a - b) for a, b in zip(actual, expected)]
    if len(actual) >= 2:
        differences.append(abs((actual[0] - actual[1]) - (expected[0] - expected[1])))
    values.extend(differences)


def numerical(page, release, audit):
    instantaneous, integrated, rolling = [], [], []
    instant_count = 0
    site = release / "site"
    mid = audit["match"]
    reg_index = read_json(site / "data" / "index.json")["matches"][mid]
    for basis in FRAMEWORKS:
        expected_map = {}
        for channel in reg_index["channels"].values():
            info = channel[basis]
            if info["status"] == "available":
                expected_map.update(read_json(site / "data" / info["file"]))
        # Compare every PP and support flag in the browser without transferring the registry through CDP.
        inputs = [entry[basis]["file"] for entry in reg_index["channels"].values() if entry[basis]["status"] == "available"]
        summary = page.evaluate("""async ([basis, inputs]) => {
          const active = unifiedRegistry(basis === 'mechanical' ? Q.channels : DW);
          let count = 0, frames = 0, max = 0;
          for (const file of inputs) {
            const res = await fetch('../data/'+file);
            const source = await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).json();
            for (const [key, expected] of Object.entries(source)) {
              const actual = active[key];
              if (!actual || JSON.stringify([actual.players,actual.team,actual.channel,actual.edge]) !==
                  JSON.stringify([expected.players,expected.team,expected.channel,expected.edge])) {
                throw Error('Eligibility or identity mismatch at '+key);
              }
              for (let i=0;i<expected.instant.length;i++) {
                const [eA,eE]=expected.instant[i], [aA,aE]=actual.instant[i];
                max=Math.max(max,Math.abs(aA-eA),Math.abs(aE-eE),Math.abs((aA-aE)-(eA-eE)));
                count+=3;
              }
              frames++;
            }
          }
          if (frames !== Object.keys(active).length) throw Error('Primary population mismatch');
          return {count,frames,max};
        }""", [basis, inputs])
        assert summary["frames"] == len(expected_map)
        instant_count += summary["count"]
        instantaneous.append(summary["max"])
        for key, sample in audit["science"][basis]["samples"].items():
            p, f = map(int, key.split("|"))
            measured = page.evaluate("""([p,f,basis]) => {
              const tail=PLNAV.exact(p,f), start=PLNAV.lower(PLNAV.elapsed[tail]-2), a=basis==='mechanical'?uqp:udqp;
              return {total:a[tail], rolls:Object.fromEntries(D.ids.map(id=>[id,lrMean(a,id,start,tail,false)]))};
            }""", [p, f, basis])
            assert measured["total"].keys() == sample["cumulative"].keys()
            for pid, vals in sample["cumulative"].items():
                error_max(measured["total"][pid], vals, integrated)
            for pid, actual in measured["rolls"].items():
                pp, ee, edges = 0., 0., 0
                for end in range(f - 19, f + 1):
                    row = expected_map.get(f"{p}|{end}")
                    if not row or not row["edge"] or int(pid) not in row["players"]:
                        continue
                    previous = expected_map[f"{p}|{end-1}"]
                    a, e = row["instant"][row["players"].index(int(pid))]
                    aa, er = previous["instant"][previous["players"].index(int(pid))]
                    pp += .05 * (a + aa)
                    ee += .05 * (e + er)
                    edges += 1
                if edges:
                    t = .1 * edges
                    error_max([actual["actual"], actual["expected"]], [pp / t, ee / t], rolling)
                    assert abs(actual["time"] - t) <= INTEGRATED_TOL
                else:
                    assert actual is None, (basis, key, pid, actual)
    result = dict(instantaneous_max_pp=max(instantaneous, default=0), integrated_max_pp_seconds=max(integrated, default=0),
                  rolling_max_pp=max(rolling, default=0), instantaneous_checks=instant_count,
                  integrated_checks=len(integrated), rolling_checks=len(rolling))
    assert result["instantaneous_max_pp"] <= INSTANT_TOL and result["rolling_max_pp"] <= INSTANT_TOL, result
    assert result["integrated_max_pp_seconds"] <= INTEGRATED_TOL, result
    return result


def verify_match(browser, base, release, mid):
    audit = read_json(release / "evidence" / f"{mid}_qualification.json")
    data = release / "site" / "data"
    data_index = read_json(data / "matches.json")[mid]
    context = read_json(data / f"{mid}_viewer.json.gz")
    page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
    problems = errors(page)
    page.goto(base + f"viewer/match.html?match={mid}", wait_until="domcontentloaded", timeout=90000)
    ready(page)
    page.wait_for_function("document.documentElement.dataset.match !== undefined")
    print(mid, "canonical page initialized", flush=True)
    assert page.locator("#score-home-name").inner_text() == data_index["home"]
    assert page.locator("#score-away-name").inner_text() == data_index["away"]
    assert page.evaluate("() => [D.rows.length,D.ids]") == [audit["frames"], list(map(int, data_index["ids"]))]
    assert f"{audit['frames']:,}" in page.locator("#pl-match-provenance").inner_text()
    playback(page)
    click_action(page)
    page.locator("#play").click()
    page.wait_for_function("document.querySelector('#play').textContent.includes('Play')", timeout=20000)
    page.locator("#mode-full").evaluate("e => e.click()")
    for item in context["scores"]:
        seek(page, item["period"], item["frame"])
        assert [int(page.locator(f"#score-{team}-value").inner_text()) for team in ("home", "away")] == [item["home"], item["away"]]
    for p, left, right in audit["period_boundaries"]:
        for frame in (left, right):
            seek(page, p, frame)
            clock = page.evaluate("i => PLFULL.clocks[i]", f"{p}|{frame}")
            assert page.locator("#score-time").inner_text() == f"{int(clock) // 60:02}:{int(clock) % 60:02}"
    first_change = context["roster"]["changes"][1] if audit["lineup_changes"] else None
    if first_change and first_change["incoming"]:
        player = first_change["incoming"][0]
        seek(page, first_change["period"], first_change["frame"])
        cell = page.locator(f'#sae-body tr[data-player-id="{player}"] > td').first
        assert cell.get_attribute("data-roster-status") == "active"
    outcome = numerical(page, release, audit)
    print(mid, "scientific registry and integration verified", flush=True)
    evidence = read_json(data / f"explain_{mid}.json")
    example = evidence[0]
    p, f, player = example["period"], example["frame"], example["players"][0]
    seek(page, p, f)
    assert "No qualified danger-weighted measurement" not in page.locator("#dw-support").text_content()
    page.locator(f'#sae-body tr[data-player-id="{player}"]').click()
    assert str(player) in page.evaluate("presslensQualifiedSnapshot().selected")
    assert page.locator("#history").evaluate("c => c.width && c.height")
    assert page.locator("#history-danger").evaluate("c => c.width && c.height")
    assert page.locator("#rank-window").input_value() == "roll2"
    page.locator("#pp-team").select_option("selected")
    page.locator("#rank-window").select_option("instant")
    page.get_by_role("button", name="Actual profile", exact=True).click()
    route = page.get_by_text("Match-specific route computation", exact=True)
    route.click()
    assert route.locator("..").locator("tbody tr").count() == len(example["origins"])
    page.get_by_role("button", name="Expected profile", exact=True).click()
    page.locator("#r13d-basis").select_option("danger")
    terms = page.get_by_text("Match-specific model terms", exact=True)
    terms.click()
    assert terms.locator("..").locator("tbody tr").count() == len(example["feature_names"])
    print(mid, "sample computational explanations verified", flush=True)
    if mid == "1953632":
        screenshots = release / "evidence" / "screenshots"
        screenshots.mkdir(exist_ok=True)
        screenshot(page, screenshots / "1953632_expected.png")
        page.get_by_role("button", name="Actual profile", exact=True).click()
        screenshot(page, screenshots / "1953632_actual.png")
    page.locator("#pl-analytics-nav").click()
    page.wait_for_url(re.compile(r"/analytics\.html\?"))
    page.wait_for_function("document.querySelector('#match').value === " + repr(mid))
    assert page.locator("#framework").input_value() == "danger"
    page.locator("#back").click()
    page.wait_for_url(re.compile(r"/viewer/match\.html\?"))
    ready(page)
    assert page.evaluate("() => [presslensQualifiedSnapshot().period,presslensQualifiedSnapshot().frame,presslensQualifiedSnapshot().selected]") == [p, f, [str(player)]]
    assert not problems, problems
    page.close()
    outcome.update(match=mid, browser=browser.version, viewport=VIEWPORT, console_errors=problems,
                   frames=audit["frames"], tracked_identities=audit["tracked_identities"],
                   checks=["HTTP initialization", "team/roster identity", "period and clock", "score progression",
                           "substitution status", "play/pause", "Space", "grouped action replay", "dual charts",
                           "selection", "instantaneous and cumulative tables", "rolling two seconds",
                           "archived computation and model terms", "dashboard round trip"])
    write_json(release / "evidence" / f"{mid}_browser.json", outcome)
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("matches", nargs="*")
    parser.add_argument("--original", action="store_true")
    args = parser.parse_args()
    assert sha(args.reference) == CANONICAL_SHA
    site = args.release / "site"
    assert sha(site / "viewer" / CANONICAL) == CANONICAL_SHA
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(site), reference=args.reference)) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=str(CHROME) if CHROME.is_file() else None,
                                             args=["--disable-background-networking", "--disable-crash-reporter",
                                                   "--disable-gpu", "--disk-cache-size=1048576"])
                if args.original:
                    print("1899585", visual_regression(browser, base, args.release), flush=True)
                for mid in args.matches:
                    print(mid, verify_match(browser, base, args.release, mid), flush=True)
                browser.close()
        finally:
            server.shutdown()
    release_manifest(args.release)


if __name__ == "__main__":
    main()
