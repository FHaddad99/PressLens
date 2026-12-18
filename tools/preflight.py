"""Report missing dependencies before source or optional browser checks."""
import argparse, importlib, importlib.metadata, json, shutil, subprocess, sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--browser',action='store_true'); a=p.parse_args()
    result={}; missing=[]
    for name in ['numpy','pandas','scipy','scikit-learn']+(['Pillow','playwright'] if a.browser else []):
        try:
            importlib.import_module({'Pillow':'PIL','scikit-learn':'sklearn'}.get(name,name)); result[name]=importlib.metadata.version(name)
        except Exception as exc: missing.append(name+': '+str(exc))
    for name in ['node','git','bash','c++']:
        path=shutil.which(name); result[name]=path
        if not path: missing.append(name)
    if a.browser and 'playwright' in result:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                chrome=Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
                browser=pw.chromium.launch(executable_path=str(chrome) if chrome.exists() else None); result['chromium']=browser.version; browser.close()
        except Exception as exc: missing.append('Chromium launch: '+str(exc))
    print(json.dumps({'python':sys.version,'dependencies':result,'missing':missing},indent=2)); return int(bool(missing))
if __name__=='__main__': sys.exit(main())
