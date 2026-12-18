import assert from 'node:assert/strict';
import {timelineGoals} from '../final_application/site/viewer/goal-timeline.mjs';
const rows=[{frame:100},{frame:110},{frame:120}];
const nav={byPeriod:new Map([[1,[0,1,2]]]),elapsed:[0,1,2],exact:(p,f)=>{const i=rows.findIndex(r=>r.frame===f);return i<0?null:i;},clock:i=>nav.elapsed[i],lower:t=>Math.floor(t)};
const goals=[{period:1,frame:110,team:0,key:'a',scorer:'Synthetic A'},{period:1,frame:115,team:1,key:'b',type:'penalty_goal'},{period:1,frame:115,team:1,key:'b',type:'penalty_goal'},{period:1,frame:120,team:1,type:'missed_penalty'}];
const out=timelineGoals({goals,score_reconciled:true},[],nav,rows,['Home','Away']);
assert.equal(out.length,2);assert.equal(out[0].t,1);assert.equal(out[1].t,1.5);assert.equal(out[0].team,0);assert.equal(out[1].team,1);assert.match(out[1].heading,/Penalty goal/);assert.match(out[1].detail,/1–1/);assert.deepEqual(timelineGoals(null,[],nav,rows,['Home','Away']),[]);console.log('Synthetic goal timeline checks passed');
