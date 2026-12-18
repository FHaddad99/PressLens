def adapt(s):
    s=s.replace('<p id="heading">','<nav aria-label="PressLens modules" style="margin:0 0 8px;font-size:13px"><strong>Match Viewer</strong> · <a id="pl-analytics-nav" href="../PressLens_R21B_Player_Analytics.html" style="color:#8bd8b5">Player Analytics →</a></nav><p id="heading">',1)
    s=s.replace('<button id="clear-player-filter"','<button id="pl-player-analytics" type="button" hidden>Open player analytics →</button> <button id="clear-player-filter"',1)
    s=s.replace("$('clear-player-filter').hidden=!selectedPlayers.size; }", "$('clear-player-filter').hidden=!selectedPlayers.size;$('pl-player-analytics').hidden=!selectedPlayers.size; }")
    needle="$('card-team').addEventListener('change',()=>draw());window.presslensDraw=draw;draw();requestAnimationFrame(tick);"
    assert s.count(needle)==1
    s=s.replace(needle,"""$('card-team').addEventListener('change',()=>draw());window.presslensDraw=draw;
function plAnalyticsLink(){const p=new URLSearchParams({frame:String(i),players:[...selectedPlayers].join(',')});return '../PressLens_R21B_Player_Analytics.html#'+p;}
$('pl-analytics-nav').addEventListener('click',e=>{e.preventDefault();playing=false;location.href=plAnalyticsLink()});$('pl-player-analytics').onclick=()=>{playing=false;location.href=plAnalyticsLink()};
const plReturn=new URLSearchParams(location.hash.slice(1));if(plReturn.has('frame')&&/^\\d+$/.test(plReturn.get('frame'))){const j=Number(plReturn.get('frame'));if(j>=0&&j<D.rows.length)i=j;}for(const id of (plReturn.get('players')||'').split(',')){if(D.ids.some(x=>String(x)===id))selectedPlayers.add(id);}updateSelectionStatus();draw();requestAnimationFrame(tick);""")
    return s
