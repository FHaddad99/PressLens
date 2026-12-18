"""Verify the rollout evidence and seal the private integrated release manifest."""

import argparse
import gzip
import json
from pathlib import Path
import shutil

from build_dashboard import (DASHBOARD, DASHBOARD_SHA, HERE, MATCHES, VIEWERS, adapt, digest,
                             manifest, manifest_release, read_json, require)
from build_defensive_profile import FILENAME


def finish(root):
    site = root / "site"
    evidence = root / "evidence/dashboard"
    source = read_json(evidence / "source.json")
    science = read_json(evidence / "scientific.json")
    defensive = read_json(evidence / "defensive_profile.json")
    browser = read_json(evidence / "browser.json")
    visual = read_json(evidence / "visual.json")
    rollback_manifest = Path(source["rollback"]) / "MANIFEST.sha256"
    require(digest(rollback_manifest) == source["rollback_sha256_manifest"], "Rollback release manifest changed")
    original = site / DASHBOARD
    require(digest(original) == DASHBOARD_SHA, "Original dashboard digest differs")
    require((site / "analytics.html").read_text() == adapt(original.read_text()), "The staged dashboard source is stale")
    require({file: digest(site / file) for file in VIEWERS} == source["viewer_originals"],
            "Existing canonical viewer files differ from rollback")
    for rel, expected in manifest(rollback_manifest.read_bytes()).items():
        if rel.startswith("site/data/"):
            require(digest(root / rel) == expected, f"Qualified source data changed: {rel}")
    require(browser["match_viewer_home"] == list(MATCHES), "Browser Home census differs")
    require(all(browser["match_default_sort"][entry] == list(MATCHES) for entry in ("opened", "switched")),
            "Average SAE default sort census differs")
    require(browser["defensive_profile"]["matches"] == list(MATCHES) and set(defensive["matches"]) == set(MATCHES),
            "Comparative Defensive Profile match census differs")
    require(digest(site / FILENAME) == defensive["sha256"] and
            defensive["context_archive_sha256"] == science["context_archive_sha256"],
            "Derived profile or authenticated context digest differs")
    require(browser["playback_return"]["resumed_playing"], "Viewer state round trip was not confirmed")
    require(all(digest(site / name) == expected for name, expected in browser["runtime_sha256"].items()),
            "The browser-tested runtime files changed")
    require(set(science["matches"]) == set(MATCHES), "Scientific census differs")
    files = ("summary", "leaderboard", "scatter", "profile", "benchmark", "phases", "dual")
    for comparisons in visual["screenshots"].values():
        require(all(comparisons[name]["differing_channels"] == 0 for name in files),
                "A canonical dashboard panel differs from its original screenshot")
    require(all(not row["console_or_http_errors"] for row in visual["profile"].values()), "Browser errors in the visual run")
    for difference in (evidence / "screenshots").glob("*-difference-*.png"):
        parts = difference.stem.split("-difference-")
        if visual["screenshots"][parts[0]][parts[1]]["differing_channels"] == 0:
            difference.unlink()
    with gzip.open(site / "data/dashboard_r21b.json.gz", "rt", encoding="utf-8") as f:
        data = json.load(f)
    require(len(data["native"]) == science["native_rows"] and len(data["matched"]) == science["matched_rows"],
            "Packaged dashboard cohort differs from reconciliation")
    require(sum(s["matched"] for s in data["sequences"]) == science["matched_sequences"],
            "Packaged tactical replay support differs from reconciliation")
    matches = list(science["matches"].values())
    max_instant = max(m["explanation_instantaneous_error_pp"] for m in matches)
    max_native = max(m["integrated_error"][k] for m in matches for k in ("native_mechanical", "native_danger"))
    max_matched = max(m["integrated_error"][k] for m in matches for k in ("matched_mechanical", "matched_danger"))
    max_published = max(m["integrated_error"]["published_totals"] for m in matches)
    max_anchor = max(m["integrated_error"]["canonical_dashboard"] for m in matches)
    max_replay = max(m["sequence_integrated_error"] for m in matches)
    pairs = sum(m["shared_edges"] for m in matches)
    sequence_count = sum(m["sequences"] for m in matches)
    max_profile = max(m["expected_pp_seconds_error"] for m in defensive["matches"].values())
    lines = [
        "# PressLens R21B dashboard acceptance", "",
        f"The original R21B Player Analytics prototype is preserved at the reference route. The authenticated source is "
        f"`{source['original_path']}` ({source['bytes']:,} bytes) with SHA-256 `{source['sha256']}`.", "",
        "## Browser verification", "",
        f"Chromium {browser['chromium']} ran against the actual local HTTP application. Verified the existing match "
        "selector, all 13 canonical viewer loads, playback, and top-left keyboard Home links. Also verified dashboard Home, "
        "framework and support changes, phase/team/role/exposure filters, sorting, reset, chart keyboard selection, "
        "multi-appearance player aggregation, numeric zero at display precision, missing coverage, action replay, "
        "computational evidence links, stable player and frame restoration, and browser forward navigation.", "",
        "Each of the 13 match leaderboards defaults to descending Average SAE both on direct entry and when switching matches. "
        "Choosing another ranking metric remains available within the current match.", "",
        "Verified the Comparative Defensive Profile across all 13 matches, both frameworks, matched phase filters, pooled "
        "appearances, a peer percentile, metric details, and the mobile layout. Interception reachability is unavailable "
        "where the archive has no verified trajectory denominator.", "",
        "The original-match comparison had seven pixel-identical component captures in each of two states. The captures "
        "covered the summary, leaderboard, both scatterplots, selected player profile, positional benchmark and phase chart. "
        "The full-page differences include the Home, scope, replay and Comparative Defensive Profile controls and the footer.", "",
        "## Scientific reconciliation", "",
        f"- {science['distinct_players']:,} player identities and {science['appearances']:,} player-match appearances. "
        f"{science['repeat_players']:,} players appeared in more than one match.",
        f"- {science['native_rows']:,} native rows and {science['matched_rows']:,} matched rows. "
        f"The paired population contains {pairs:,} certified edges.",
        f"- Maximum native and matched integrated differences were {max_native:.3g} and {max_matched:.3g} PP·s. "
        f"Maximum differences against the separately published totals and the original dashboard were {max_published:.3g} "
        f"and {max_anchor:.3g} in PP·s or certified seconds.",
        f"- {sequence_count:,} archived tactical replays reconciled within {max_replay:.3g} PP·s. "
        f"The maximum instantaneous discrepancy in {science['explanation_samples']:,} archived computational examples was {max_instant:.3g} PP.", "",
        f"- Comparative profile exposure reconciled exactly for every dashboard row. The largest expected PP difference was "
        f"{max_profile:.3g} PP·s.", "",
        "The archive supplies sample-specific explanations, and some players or phases have no qualified evidence. "
        "The R4.4C.2 release withholds tactical sequences for 2011166. Browser verification used Chromium.", "",
        "## Launch", "",
        "`./launch_presslens.sh` opens the existing match selector at `http://127.0.0.1:8766/`. "
        "The prior private acceptance release remains the rollback checkpoint.", "",
    ]
    (root / "DASHBOARD_VERIFICATION.md").write_text("\n".join(lines), encoding="utf-8")
    code = root / "dashboard_source"
    for file in HERE.iterdir():
        if file.is_file() and file.suffix in {".md", ".py", ".mjs", ".js", ".css", ".sh"}:
            shutil.copyfile(file, code / file.name)
    for name in ("README.md", "DASHBOARD_SOURCE.md", "serve_presslens.py"):
        shutil.copyfile(HERE / name, root / name)
    manifest_release(root)
    print(root / "DASHBOARD_VERIFICATION.md")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("release", type=Path)
    finish(p.parse_args().release)
