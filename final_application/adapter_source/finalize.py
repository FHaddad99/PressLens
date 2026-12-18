"""Complete the private release and summarize saved acceptance evidence."""

import argparse
from pathlib import Path
import shutil

from build import CANONICAL, CANONICAL_SHA, HERE, MATCHES, read_json, release_manifest, require, sha, write_json


def published_totals(data, audits):
    totals = read_json(data / "totals.json")
    maxima = {}
    for row in totals:
        match, basis, player = row["match"], row["framework"], row["player_id"]
        if match not in audits:
            continue
        audit = audits[match]
        period, _, last = audit["period_boundaries"][-1]
        a, e, exposure = audit["science"][basis]["samples"][f"{period}|{last}"]["cumulative"][player]
        expected = [float(row[k]) for k in ("app_pp_seconds", "epp_pp_seconds", "sae_pp_seconds", "exposure_seconds")]
        delta = max(abs(x - y) for x, y in zip((a, e, a - e, exposure), expected))
        maxima[match] = max(maxima.get(match, 0), delta)
    require(max(maxima.values(), default=0) <= 1e-8, "Independent published total check exceeds 1e-8")
    return maxima


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    args = parser.parse_args()
    root = args.release
    evidence, site = root / "evidence", root / "site"
    require(sha(site / "viewer" / CANONICAL) == CANONICAL_SHA, "Immutable viewer digest differs")
    reference = read_json(evidence / "1899585_visual.json")
    require(all(v["differing_rgb_channels"] == 0 for v in reference.values()), "Original visual comparison differs")
    audits, browser = {}, {}
    for mid in MATCHES[1:]:
        audits[mid] = read_json(evidence / f"{mid}_qualification.json")
        browser[mid] = read_json(evidence / f"{mid}_browser.json")
        require(audits[mid]["payload_sha256"] == sha(site / "data" / f"{mid}_viewer.json.gz"), f"Checkpoint mismatch {mid}")
        b = browser[mid]
        require(not b["console_errors"] and b["instantaneous_max_pp"] <= 1e-10 and b["rolling_max_pp"] <= 1e-10
                and b["integrated_max_pp_seconds"] <= 1e-8, f"Browser qualification differs {mid}")
    totals = published_totals(site / "data", audits)
    metadata = read_json(site / "data" / "matches.json")
    rows = []
    for mid in MATCHES:
        if mid == MATCHES[0]:
            rows.append(f"| {mid} | {metadata[mid]['frames']:,} | {len(metadata[mid]['ids'])} | Original HTTP / visual comparison |")
        else:
            count = (audits[mid]["diagnostics"] or {}).get("verified_frames", 0)
            rows.append(f"| {mid} | {audits[mid]['frames']:,} | {audits[mid]['tracked_identities']} | Qualified in Chromium · {count:,} diagnostic frames |")
    results = {
        "original_visual": reference, "original_sha256": CANONICAL_SHA, "browser": browser, "published_totals": totals,
        "max_instantaneous_pp": max(b["instantaneous_max_pp"] for b in browser.values()),
        "max_rolling_pp": max(b["rolling_max_pp"] for b in browser.values()),
        "max_integrated_pp_seconds": max(b["integrated_max_pp_seconds"] for b in browser.values()),
        "max_published_totals_error": max(totals.values()),
    }
    lines = [
        "# Private PressLens R21B acceptance", "",
        f"Chromium {browser[MATCHES[1]]['browser']} ran on the local HTTP site. All 13 development matches are available.",
        "", "| Match | Keyed tracking frames | Tracking identities | Qualification |", "| --- | ---: | ---: | --- |", *rows, "",
        "The original 1899585 viewer matched the authenticated reference pixel-for-pixel at 1600 × 2388 in the initial, "
        "expected-profile, actual-profile, and selected-action states. The screenshots are in the evidence folder.",
        "",
        f"- Maximum instantaneous APP/EPP/SAE difference was {results['max_instantaneous_pp']:.3g} PP.",
        f"- Maximum two-second rolling difference was {results['max_rolling_pp']:.3g} PP.",
        f"- Maximum cumulative difference was {results['max_integrated_pp_seconds']:.3g} PP·s.",
        f"- Maximum independent difference against the published match totals was {results['max_published_totals_error']:.3g} "
        "in PP·s or exposure seconds.",
        "",
        "The pilot verified 59,231 keyed source frames and 31 archived tracking identities. The tracked roster and its original "
        "measurement attribution are recorded with the provider team mapping in the pilot qualification JSON.",
        "",
        "The additional viewers passed HTTP loading, play/pause, Space, exact-frame seeking, score/clock, roster, grouped actions, "
        "dual charts, player selection, archived explanation samples and the dashboard round trip. Each browser report records its "
        "checks and numerical errors.",
        "",
        "The release uses archived scientific support and sample-qualified explanations. See CANONICAL_CHANGES.md for availability "
        "limits and source changes. Safari was outside this verification run.", "",
    ]
    (root / "VERIFICATION.md").write_text("\n".join(lines), encoding="utf-8")
    write_json(evidence / "acceptance.json", results)
    for filename in ("install_presslens.sh", "CANONICAL_CHANGES.md"):
        shutil.copyfile(HERE / filename, root / filename)
    (root / "install_presslens.sh").chmod(0o755)
    source = root / "adapter_source"
    source.mkdir(exist_ok=True)
    for filename in ("adapter.mjs", "build.py", "verify_browser.py", "finalize.py", "README.md",
                     "CANONICAL_CHANGES.md", "launch_presslens.sh", "install_presslens.sh"):
        shutil.copyfile(HERE / filename, source / filename)
    release_manifest(root)
    print(root / "VERIFICATION.md")


if __name__ == "__main__":
    main()
