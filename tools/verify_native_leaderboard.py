"""Read-only browser audit of native all-phase leaderboard values."""
import argparse, hashlib, json, math, sys, traceback, importlib.util
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def compare(expected, rows):
    failures=[]; cells=0; maximum=0.; placeholders=0
    ids=set(expected['mechanical'])|set(expected['danger'])
    if len(rows)!=len({r['id'] for r in rows}): failures.append('Duplicate displayed player IDs')
    if {r['id'] for r in rows}!=ids: failures.append({'missing':sorted(ids-{r['id'] for r in rows}),'extra':sorted({r['id'] for r in rows}-ids)})
    for r in rows:
        if len(r['cells'])!=11: failures.append({'id':r['id'],'column_count':len(r['cells'])}); continue
        for b,start in [('mechanical',1),('danger',6)]:
            p=expected[b].get(r['id']); vals=r['cells'][start:start+5]
            if p is None:
                placeholders+=len(vals)
                if vals!=['—']*5: failures.append({'id':r['id'],'framework':b,'unavailable_display':vals})
                continue
            for field,text in zip(('avg_app','avg_epp','avg_sae'),vals):
                cells+=1
                try: error=abs(float(text.replace('−','-'))-p[field]); assert math.isfinite(error)
                except (ValueError,AssertionError): error=None
                if error is not None: maximum=max(maximum,error)
                if error is None or error>.005000001: failures.append({'id':r['id'],'framework':b,'field':field,'expected':p[field],'displayed':text,'error':error})
    return dict(status='PASS' if not failures else 'FAIL',cells=cells,max_error_pp=maximum,placeholder_cells=placeholders,failures=failures)

def main():
    p=argparse.ArgumentParser(description=__doc__); h=Path.home(); p.add_argument('--release',type=Path,required=True); p.add_argument('--expected',type=Path,required=True); p.add_argument('--output',type=Path,required=True); a=p.parse_args(); root=a.release.resolve(); site=root/'site'
    refs=json.loads(a.expected.read_text()); grouped={}
    for cohort in refs:
        rows=cohort['players']; assert len(rows)==len({r['player_id'] for r in rows}); grouped.setdefault(cohort['match'],{})[cohort['framework']]={r['player_id']:r for r in rows}
    assert sha(a.expected)=='0bc34d1868e943894d855158da56bac595387aa241cb4332699244fb1599d68b', 'Reference identity mismatch'
    assert len(grouped)==5 and sum(len(v) for g in grouped.values() for v in g.values())==306
    pins={'site/guide.js':'d895f780700f20a88dc819dc3cf1f7a8db8560873d01123889353b90dd27e254','site/analytics.html':'37b3e51803abd294914288c501a9c2860ef7e97df83de3f4e4a11b1cd6d0a1b5','site/viewer/match.html':'c721ac9a620b3d29f3ca7c62147328469a02ad1580610c68f825c11e9d3301fb'}
    r=dict(status='INCOMPLETE',reference_sha256=sha(a.expected),checks={},source_pins={k:sha(root/k) for k in pins},limitations=['Returning-user browser initialization uses the application documented storage key; welcome behavior qualified separately.', 'Native all-phase leaderboard display only; not raw-source regeneration or complete browser suite.'])
    try:
        assert r['source_pins']==pins,'Application source mismatch'
        sys.path.insert(0,str(root/'dashboard_source')); from verify_browser import CHROME, sync_playwright, dashboard_ready, watch, VIEWPORT
        spec=importlib.util.spec_from_file_location('live_server',root/'serve_presslens.py'); server=importlib.util.module_from_spec(spec); spec.loader.exec_module(server)
        class Quiet(server.PressLensHandler):
            def log_message(self,*_): pass
        http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(site))); Thread(target=http.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=str(CHROME) if CHROME.exists() else None,args=['--disable-background-networking','--disable-gpu'])
                for mid,expected in grouped.items():
                    page=browser.new_page(viewport=VIEWPORT); errors=watch(page)
                    page.add_init_script("localStorage.setItem('presslens-welcome-complete', 'yes');")
                    page.set_default_timeout(10000)
                    try:
                        page.goto(f'http://127.0.0.1:{http.server_port}/analytics.html?match={mid}'); dashboard_ready(page)
                        assert page.evaluate("localStorage.getItem('presslens-welcome-complete')") == 'yes'
                        assert not page.locator('#pl-guide-dialog[open]').count(), 'Unexpected open guide'
                        page.locator('#dashboard-support').select_option('native'); page.locator('#reset').click()
                        filters={k:page.locator('#'+k).input_value() for k in ('dashboard-match','dashboard-support','phase','team','group','position','min')}
                        assert filters=={'dashboard-match':mid,'dashboard-support':'native','phase':'All phases','team':'all','group':'all','position':'all','min':'0'},filters
                        rows=page.locator('#leader tr[data-id]').evaluate_all("els=>els.map(e=>({id:e.dataset.id,cells:[...e.querySelectorAll('td')].map(t=>t.innerText.trim())}))")
                        result=compare(expected,rows); result.update(filters=filters,console_errors=errors,displayed_rows=rows)
                        if errors: result['status']='FAIL'
                        r['checks'][mid]=result
                    except Exception: r['checks'][mid]={'status':'FAIL','error':traceback.format_exc()}
                    finally: page.close()
                    print(mid,r['checks'][mid]['status'],flush=True)
                browser.close()
        finally: http.shutdown(); http.server_close()
        r['source_unchanged']=all(sha(root/k)==v for k,v in pins.items()); r['cells']=sum(c.get('cells',0) for c in r['checks'].values()); r['status']='PASS_NATIVE_DUAL_LEADERBOARD' if r['source_unchanged'] and r['cells']==918 and all(c['status']=='PASS' for c in r['checks'].values()) else 'FAIL_OR_INCOMPLETE'
    except Exception: r['error']=traceback.format_exc()
    a.output.write_text(json.dumps(r,indent=2)); print('Receipt:',a.output); return 0 if r['status'].startswith('PASS') else 1
if __name__=='__main__': sys.exit(main())
