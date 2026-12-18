# PressLens R21B private viewer

Run `./launch_presslens.sh` from this release directory. The launch script serves the application on the loopback interface and opens the match list in your browser. Keep the terminal open during the session. Set `PRESSLENS_PORT` to change the port.

The original 1899585 application is served directly from the approved read-only HTML. The additional-match page derives from that source using one shared adapter. APP, EPP and incoming integration edges come from the authenticated R4.4C.2 retrospective registries.

The `evidence` directory contains match qualification records. The release manifest can be checked with `shasum -a 256 -c MANIFEST.sha256` from the release directory.

## Reproduce the private build

Use the copy of `adapter_source` in the release or `tools/r21b_viewer` in the code repository. Building requires Python with NumPy. Browser qualification also requires Pillow, Playwright and Chromium. Use the installed R4.4C.2 site, the pinned original HTML, and the provider match directories. The legacy assets and Phase 6 transport manifest enable recovered diagnostic geometry. Build in a new directory outside Git.

```sh
python3 build.py \
  --archive /path/to/PressLens_R4_4C2_Computational_Explanations.zip \
  --source-site /path/to/installed/site \
  --reference /path/to/PressLens_R21B_Viewer.html \
  --provider /path/to/provider/matches \
  --legacy-assets /path/to/phase6/app/assets \
  --legacy-transport /path/to/PressLens_Phase6_Installer/transport_manifest.json \
  --target /path/to/private-release 1953632

python3 verify_browser.py --original /path/to/private-release /path/to/PressLens_R21B_Viewer.html 1953632
```

Additional IDs can be supplied in bounded batches. Passing checkpoints are reused when the adapter and output digests match. Run `python3 finalize.py /path/to/private-release` after all matches have qualified.
