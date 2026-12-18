"""Build a self-contained exploratory player analytics dashboard from certified primary edge totals."""
from pathlib import Path
import csv,json,sys
ROOT=Path(__file__).resolve().parent
rows=list(csv.DictReader((ROOT/'data/primary_player_phase.csv').open()))
for r in rows:
 for k in ('actual_pp_seconds','expected_pp_seconds','sae_pp_seconds','exposure_seconds','avg_app','avg_epp','avg_sae'):r[k]=float(r[k])
template=(ROOT/'dashboard_template.html').read_text()
assert template.count('__DATA__')==1
(ROOT/'PressLens_R21B_Player_Analytics.html').write_text(template.replace('__POSITIONS__',(ROOT/'data/positions.json').read_text()).replace('__DATA__',json.dumps(rows,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')))
