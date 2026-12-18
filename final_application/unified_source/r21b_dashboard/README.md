# PressLens R21B integrated private application

Run `./launch_presslens.sh` from this folder to start PressLens and open the existing match selector. The default address is `http://127.0.0.1:8766/`. Set `PRESSLENS_PORT` to use another port. Keep the terminal open while using the application.

The match list opens the original viewer for the reference match and the qualified canonical viewer for the other 12 matches. Player Analytics opens the restored R21B dashboard. Home returns to the match selector. Select a match in the dashboard for appearance-level results. All development matches pools eligible appearances by stable player ID, weighted by certified exposure. The Support filter selects native coverage or the shared population of certified mechanical and danger-weighted edges.

Open **Comparative Defensive Profile** from the selected player’s panel to see time-weighted Expected PP, Actual PP, SAE, and the viewer’s diagnostic categories. Phase and support filters apply to the profile. The profile framework selector lets you inspect either framework for the same selected player. Each card reports its own sample duration and peer percentile. Interception reachability is available where the archive includes the tested-trajectory denominator.

Run `./install_presslens.sh` to check all release files against the SHA-256 manifest. Installation and runtime require Python 3 and a browser that supports gzip decompression in JavaScript. The dashboard source and automated tests are in `dashboard_source`. The previous verified release remains usable independently.

To reproduce the integrated release, run `python3 build_dashboard.py --help` in `dashboard_source`. The builder takes the verified viewer release, the original dashboard, the R21B continuation archive, and the R4.4C.2 archive. Use a fresh output directory outside a Git checkout. Run `verify_science.py` and `build_defensive_profile.py` against that output and the authenticated R14S2 context archive, then `verify_browser.py` and `finalize_dashboard.py` against the output. Scientific verification and diagnostic aggregation require NumPy. Browser verification requires Playwright, Chromium, and Pillow.
