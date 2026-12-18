"""Source transformations for simultaneous framework displays. Fail on unexpected anchors."""
import re

def once(s,a,b):
 if s.count(a)!=1: raise ValueError('Dual layout anchor differs: '+a[:120])
 return s.replace(a,b,1)

def dashboard_module(s):
 s=once(s,"function benchmark(d, key) {","function benchmark(d, key, basis = $('basis').value) {")
 s=once(s,"pooled($('basis').value, $('phase').value, key === 'group'", "pooled(basis, $('phase').value, key === 'group'")
 s=once(s,"function contextual(active, selected) {", "function contextual(active, selected, basis = $('basis').value) {")
 s=once(s,"const basis = $('basis').value, phase = $('phase').value, scope = matchControl.value;", "const phase = $('phase').value, scope = matchControl.value;")
 s=once(s,"s.framework === basis &&", "(basis === 'both' || s.framework === basis) &&")
 s=once(s,"add(item, 'a', `${s.phase} · P${s.period}","add(item, 'a', `${s.framework === 'danger' ? 'Danger-weighted' : 'Mechanical'} · ${s.phase} · P${s.period}")
 s=once(s,"end: s.end, framework: basis", "end: s.end, framework: s.framework")
 s=once(s,"framework: basis, evidence: 'actual'", "framework: basis === 'both' ? undefined : basis, evidence: 'actual'")
 s=once(s,"const defensive = createDefensiveProfile($, (id, basis, cohort) => {", "const resolveDefensive = (id, basis, cohort) => {")
 s=once(s,"return {scope, player, peers};\n  });", """return {scope, player, peers};
  };
  const defensive = createDefensiveProfile($, resolveDefensive);
  const dangerDefensive = createDefensiveProfile(id => $(id + '-dw'), resolveDefensive);
  for (const suffix of ['', '-dw']) {
    const other = suffix ? '' : '-dw';
    $('defensive-cohort'+suffix).addEventListener('change', e => {
      const peer = $('defensive-cohort'+other);
      if(peer.value !== e.target.value){peer.value=e.target.value;peer.dispatchEvent(new Event('change'));}
    });
    for(const button of $('defensive-view'+suffix).querySelectorAll('button'))button.addEventListener('click',()=>{const peer=[...$('defensive-view'+other).querySelectorAll('button')].find(b=>b.value===button.value);if(peer&&peer.getAttribute('aria-pressed')!=='true')peer.click();});
  }
""")
 s=once(s,"defensiveProfile: active => defensive(active, $('basis').value, supportControl.value),", "defensiveProfile: active => {defensive(active, 'mechanical', supportControl.value);dangerDefensive(active, 'danger', supportControl.value);},")
 s=once(s,"selectedRows: () => activePool($('basis').value, $('phase').value).rows", "selectedRows: (basis = $('basis').value) => activePool(basis, $('phase').value).rows")
 return s

def player_html(s):
 # Keep basis control as sort-framework only; both displays always mounted.
 s=once(s,'<label>Framework<select id="basis">','<label hidden style="display:none" aria-hidden="true">Rank by framework<select id="basis" tabindex="-1">')
 # The approved home/dashboard polish already renamed this heading in some releases.
 # Preserve the actual polished heading and its contextual help button.
 pattern=r'<h2>Suppression (?:volume|intensity) vs\.? outperformance(?:<button\b[^>]*>.*?</button>)?</h2>'
 matches=list(re.finditer(pattern,s,re.I|re.S))
 if len(matches)!=1: raise ValueError('Expected exactly one suppression outperformance heading')
 heading=matches[0][0]
 s=once(s,heading,re.sub(r'Suppression (?:volume|intensity) vs\.? outperformance','Suppression Intensity vs. Outperformance',heading,flags=re.I)+'<h3>Mechanical</h3>')
 s=once(s,'<div class="legend" id="dashboard-legend">','<h3 style="color:#ffdb78">Danger-weighted</h3><svg class="plot" id="plot-dw" viewBox="0 0 620 400" role="img" aria-label="Danger-weighted intensity versus outperformance"></svg><div class="legend" id="dashboard-legend">')
 start=s.index('<thead>',s.index('<h2>Player leaderboard')); end=s.index('</thead>',start)+8
 s=s[:start]+'''<thead><tr><th rowspan="2">Player</th><th colspan="5">Mechanical</th><th colspan="5" style="color:#ffdb78">Danger-weighted</th></tr><tr>'''+''.join(f'<th data-framework="{b}" data-sort="{k}">{label}</th>' for b in ('mechanical','danger') for k,label in [('avg_app','Avg APP'),('avg_epp','Avg EPP'),('avg_sae','Avg SAE'),('sae_pp_seconds','Total SAE'),('exposure_seconds','Exposure (s)')])+ '</tr></thead>'+s[end:]
 # Replace the existing single-framework render and profile functions; keep scatter and original routing.
 start=s.index('function profile(d)'); end=s.index('const S=',start)
 s=s[:start]+'''function profile(d){
 const p=$('phase').value;
 if(!d){$('player-title').textContent='Selected player';$('profile').textContent='No qualified player in this selection.';$('phases').textContent='No qualified player.';return;}
 $('player-title').textContent=d.player+' · '+d.team;
 const pair=[['mechanical','Mechanical'],['danger','Danger-weighted']];
 const get=(b,ph)=>{const r=lookup(d.player_id,b,ph);return r&&r.exposure_seconds>0&&r.exposure_seconds>=Math.max(0,Number($('min').value)||0)?r:null};
 $('profile').innerHTML=`<div class="scope">${esc(p)} · ${esc(dashboard.profileScope())}</div><div class="dual-pair">`+pair.map(([b,label])=>{const r=get(b,p);return `<div><h3 class="${b==='danger'?'dw-title':''}">${label}</h3><div class="profiletiles">${tile('Average APP',fmt(r?.avg_app),'PP')}${tile('Average EPP',fmt(r?.avg_epp),'PP')}${tile('Average SAE',signed(r?.avg_sae),'PP',cls(r?.avg_sae))}${tile('Total SAE',signed(r?.sae_pp_seconds),'PP·s',cls(r?.sae_pp_seconds))}${tile('Exposure',fmt(r?.exposure_seconds,1),'certified s')}</div></div>`}).join('')+'</div>';
 const max=Math.max(.01,...phases.slice(1).flatMap(ph=>pair.map(([b])=>Math.abs(get(b,ph)?.avg_sae||0))));
 $('phases').innerHTML='<p class="note">Average SAE (PP) · common bar scale</p>'+phases.slice(1).map(ph=>`<h4>${esc(ph)}</h4>`+pair.map(([b,label])=>{const r=get(b,ph),v=r?.avg_sae,ww=Math.abs(v||0)/max*48;return `<div class="phasebar"><div class="phase ${b==='danger'?'dw-title':''}">${label}<br><small>${r?fmt(r.exposure_seconds,1)+' s':'No exposure'}</small></div><svg viewBox="0 0 100 13" preserveAspectRatio="none" height="13"><line x1="50" y1="0" x2="50" y2="13" stroke="#73909c" stroke-width=".6"/>${r?`<rect x="${v<0?50-ww:50}" y="1" width="${ww}" height="11" rx="1" fill="${v<0?'#ff9e9a':'#8bd8b5'}"/>`:''}</svg><div class="value ${cls(v)}">${signed(v)}</div></div>`}).join('')).join('');
}
'''+s[end:]
 start=s.index('function render(){');end=s.index("$('group').addEventListener",start)
 s=s[:start]+'''function render(){
 const b=$('basis').value,p=$('phase').value;
 const m=dashboard.selectedRows('mechanical').filter(r=>r.exposure_seconds>0),w=dashboard.selectedRows('danger').filter(r=>r.exposure_seconds>0),maps={mechanical:new Map(m.map(r=>[r.player_id,r])),danger:new Map(w.map(r=>[r.player_id,r]))};
 const union=[...new Map([...m,...w].map(r=>[r.player_id,r])).values()];const sort=$('sort').value;
 union.sort((a,c)=>{const x=maps[b].get(a.player_id),y=maps[b].get(c.player_id);return Number(!!y)-Number(!!x)||((y?.[sort]??0)-(x?.[sort]??0))||a.player.localeCompare(c.player)});
 const selectable=union.length?union:dashboard.rosterRows();if(!selectable.some(r=>r.player_id===selected)&&!dashboard.keepIncoming(selected))selected=selectable[0]?.player_id??null;
 /* R6.6V.5: selected player first */
 const pinIndex=selectable.findIndex(r=>r.player_id===selected);if(pinIndex>0){const pinned=selectable.splice(pinIndex,1)[0];selectable.unshift(pinned);}
 $('scope').textContent=`Both frameworks · ${p} · ${dashboard.teamLabel()} · ${dashboard.profileScope()} · minimum ${Math.max(0,Number($('min').value)||0)} certified seconds`;
 $('summary').innerHTML=[['Mechanical',m],['Danger-weighted',w]].map(([label,rows])=>{const best=rows.reduce((a,r)=>!a||r.avg_sae>a.avg_sae?r:a,null),total=rows.reduce((a,r)=>!a||r.sae_pp_seconds>a.sae_pp_seconds?r:a,null);return `<div class="dual-summary"><h3 class="${label==='Mechanical'?'':'dw-title'}">${label}</h3><div class="profiletiles">${tile('Qualified players',rows.length)}${tile('Highest average SAE',signed(best?.avg_sae),best?.player||'Unavailable',cls(best?.avg_sae))}${tile('Highest total SAE',signed(total?.sae_pp_seconds),total?total.player+' · PP·s':'Unavailable',cls(total?.sae_pp_seconds))}</div></div>`}).join('');
 const cells=r=>`<td>${fmt(r?.avg_app)}</td><td>${fmt(r?.avg_epp)}</td><td class="${cls(r?.avg_sae)}">${signed(r?.avg_sae)}</td><td class="${cls(r?.sae_pp_seconds)}">${signed(r?.sae_pp_seconds)}</td><td>${fmt(r?.exposure_seconds,1)}</td>`;
 $('leader').innerHTML=selectable.map(r=>`<tr data-id="${esc(r.player_id)}" class="${r.player_id===selected?'selected':''}" tabindex="0"><td>${esc(r.player)}<br><small>${esc(r.team)} · ${esc(r.position)}</small></td>${cells(maps.mechanical.get(r.player_id))}${cells(maps.danger.get(r.player_id))}</tr>`).join('')||'<tr><td colspan="11">No qualified measurements under these filters.</td></tr>';
 $('leader').querySelectorAll('tr[data-id]').forEach(t=>{const pick=()=>{selected=t.dataset.id;render()};t.onclick=pick;t.onkeydown=e=>{if(e.key==='Enter')pick()}});
 const active=selectable.find(r=>r.player_id===selected)||dashboard.incomingProfile(selected);profile(active);
 $('player-viewer').hidden=!active;$('player-viewer').href=active?dashboard.viewerLink(active):'#';
 $('benchmark').innerHTML=active?'<h3>Positional benchmarking · average SAE</h3><div class="dual-pair">'+[['mechanical','Mechanical'],['danger','Danger-weighted']].map(([basis,label])=>{const r=maps[basis].get(selected);return `<div><h4 class="${basis==='danger'?'dw-title':''}">${label}</h4><div class="profiletiles">${['group','position'].map(key=>{const q=r?dashboard.benchmark(r,key,basis):null;return tile(r?.[key]||key,q?`${q.rank} / ${q.count}`:'—',q?.percentile!=null?fmt(q.percentile,0)+'th percentile':'Unavailable')}).join('')}</div></div>`}).join('')+'</div>':'';
 dashboard.contextual(active,selected,'both');dashboard.defensiveProfile(active);
 const points=rows=>rows.map(r=>({id:r.player_id,name:r.player,team:r.team,teamId:r.teamId,x:r.avg_app,y:r.avg_sae,exp:r.exposure_seconds}));
 scatter($('plot'),points(m),'Average APP (PP)','Average SAE (PP)',false);scatter($('plot-dw'),points(w),'Average APP (PP)','Average SAE (PP)',false);
 const dual=m.map(r=>[r,maps.danger.get(r.player_id)]).filter(([m,w])=>w);scatter($('dual'),dual.map(([m,w])=>({id:m.player_id,name:m.player,team:m.team,teamId:m.teamId,x:m.avg_sae,y:w.avg_sae,exp:Math.min(m.exposure_seconds,w.exposure_seconds)})),'Mechanical average SAE (PP)','Danger-weighted average SAE (PP)',true);
}
'''+s[end:]
 s=once(s,"$('sort').value=h.dataset.sort;render()","$('basis').value=h.dataset.framework;$('sort').value=h.dataset.sort;render()")
 # Clone profile markup before script; second renderer uses scoped IDs. Existing nav link opens both.
 start=s.index('<details id="defensive-profile"');end=s.index('</details>',start)+10
 original=s[start:end];second=re.sub(r'id="(defensive-[^"]+)"',r'id="\1-dw"',original)
 original=once(original,'Comparative Defensive Profile','Comparative Defensive Profile · Mechanical');second=once(second,'Comparative Defensive Profile','Comparative Defensive Profile · Danger-weighted')
 original=original.replace('<details id="defensive-profile"','<details open id="defensive-profile"');second=second.replace('<details id="defensive-profile-dw"','<details open id="defensive-profile-dw"')
 s=s[:start]+'<div class="dual-pair dual-defensive">'+original+second+'</div>'+s[end:]
 s=once(s,'<a id="defensive-profile-link" href="#defensive-profile">Comparative Defensive Profile ↓</a>','<a id="defensive-profile-link" href="#defensive-profile">Comparative Defensive Profile ↓</a><a id="defensive-profile-link-dw" href="#defensive-profile-dw">Danger-weighted profile ↓</a>')
 css='''<style id="dual-layout-style">.dual-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.dual-pair>*{min-width:0}.dw-title,#defensive-profile-dw>summary{color:#ffdb78}#summary{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}#summary .profiletiles{grid-template-columns:repeat(3,minmax(0,1fr))}.dual-defensive #defensive-view-dw{display:grid;grid-template-columns:1fr 1fr;gap:8px}.dual-defensive #defensive-profile-dw>summary{cursor:pointer;font-size:17px;font-weight:700}.dual-defensive #defensive-profile-dw .defensive-body{padding-top:12px}.layout>.panel{min-width:0}.layout .scroll{max-width:100%}.dual-defensive label:has(select[id^="defensive-framework"]){display:none}.dual-defensive #defensive-kpis-dw{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}.dual-defensive #defensive-cards-dw{display:grid;gap:8px}.layout>.panel:first-child{grid-column:1/-1}.dual-pair .profiletiles{grid-template-columns:repeat(2,minmax(0,1fr))}@media(max-width:1000px){.dual-pair,#summary{grid-template-columns:1fr}}@media(max-width:600px){#summary .profiletiles{grid-template-columns:1fr}.dual-pair .profiletiles{grid-template-columns:1fr}} 
/* R6.6V.3: identical comparative profile header geometry and controls */
.dual-defensive{align-items:start;margin-top:14px}
.dual-defensive > :is(#defensive-profile,#defensive-profile-dw){margin-top:0;scroll-margin-top:40px;border-color:#3a595d}
.dual-defensive > details > summary{cursor:pointer;font-size:17px;font-weight:700;line-height:1.45}
.dual-defensive > details > summary > small{display:block;margin:3px 0 0 17px;color:#b4cbc9;font-size:13px;font-weight:600;line-height:1.45}
.dual-defensive > details > .defensive-body{margin-top:12px;padding-top:0;gap:12px}
.dual-defensive :is(#defensive-view,#defensive-view-dw){display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.dual-defensive :is(#defensive-view,#defensive-view-dw) button{min-height:34px}
.dual-defensive :is(#defensive-view,#defensive-view-dw) button[aria-pressed="true"]{background:#3d6257;border-color:#83ae9c;color:white}
.dual-defensive :is(summary,button,select):focus-visible{outline:2px solid #8bd8b5;outline-offset:3px}
.dual-defensive #defensive-profile-dw>summary{color:#ffdb78}

/* R6.6V.4: equal profile body spacing */
.dual-defensive > #defensive-profile > .defensive-body,
.dual-defensive > #defensive-profile-dw > .defensive-body{margin-top:12px;padding-top:0;gap:12px}
</style>'''
 s=once(s,'</head>',css+'</head>');return s
