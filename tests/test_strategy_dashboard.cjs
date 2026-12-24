const assert=require('node:assert/strict');
const vm=require('node:vm');
const source=require('node:fs').readFileSync(require('node:path').join(__dirname,'../index.html'),'utf8');
const ctx={st:{}};
vm.createContext(ctx);
vm.runInContext(source.match(/^const esc=.*$/m)[0],ctx);
vm.runInContext(source.slice(source.indexOf('function strategyWindow('),source.indexOf('function renderStatsView(')),ctx);
const legs=Array.from({length:7},(_,i)=>({player:'<script>',market:'PTS',line:1,side:'OVER',odds:100,
  book:'test',result:i<2?'YES':'NO',net:i<2?1:-1}));
const row={STRATEGY_POLICY:'nba-first-board-budget-v1',MODE:'OBSERVATION_ONLY',GAME_DATE:'2026-12-15',
  LEGS:JSON.stringify(legs),PRICING:'SEPARATE',EVIDENCE:'VERIFIED',STATUS_3:'SETTLED',
  PARLAY_2:'3',SINGLES_2:'1',PARLAY_3:'-1',SINGLES_3:String(1/3)};
const render=rows=>ctx.renderStrategyTracker(rows,'last_7d','2026-12-21');
const html=render([row,{...row,GAME_DATE:'2026-12-14'},{...row,GAME_DATE:'2026-12-22'}]);
for(const s of ['+$300.00','+$100.00','-$100.00','+$33.33','1 complete board','Ranks 3-7','&lt;script&gt;'])
  assert.ok(html.includes(s),s);
assert.ok(!html.includes('<script>'));
for(const bad of [[],[row,row],[{...row,LEGS:'broken'}],[{...row,PARLAY_2:''}],[{...row,MODE:'LIVE'}]])
  assert.match(render(bad),/Waiting for a valid/);
assert.match(render([{...row,STATUS_3:'PENDING'}]),/1 pending/);
ctx.st.strategySeparate=true;
ctx.st.strategyBudget=25;
assert.match(render([row,{...row,GAME_DATE:'2026-12-17',PRICING:'SAME_GAME'}]),/\+\$75.00/);
assert.match(render([{...row,PRICING:'MIXED_BOOKS'}]),/No settled/);
assert.match(source,/fetchSheet\("Strategy_Daily"\)/);
assert.match(source,/renderStrategyTracker\(st.strategyDaily/);
const lockRow={GAME_DATE:'2026-12-21',LOCK_POLICY:'nba-morning-lock-v1',MODE:'OBSERVATION_ONLY',
  STAGE:'LAST',GROUP:'RAW',GUARD_REASON:'<script>',MORNING_AT:'2026-12-21T10:07:00-05:00'};
for(const k of ['LOCK','REFRESH','GUARD']){
  const win=k!=='REFRESH';
  Object.assign(lockRow,{[k+'_STATUS']:'SETTLED',[k+'_LEGS']:JSON.stringify(legs.slice(win?0:2,win?2:4)),
    [k+'_SINGLES']:win?1:-1,[k+'_PARLAY']:win?3:-1,[k+'_PRICING']:'SEPARATE'});
}
const lock=rows=>ctx.renderMorningLock(rows,'last_7d','2026-12-21');
const h=lock([lockRow,{...lockRow,STAGE:'INTERIM'},{...lockRow,GAME_DATE:'2026-12-01'}]);
assert.match(h,/-\$50.00 refresh vs. lock/);
assert.match(h,/1 matched day of 1/);
assert.ok(!h.includes('<script>'));
assert.match(lock([lockRow,lockRow]),/Waiting/);
for(const invalid of [{LOCK_SINGLES:''},{LOCK_LEGS:'[]'},{REFRESH_STATUS:'PENDING'},{STAGE:'CAPTURE_GAP'}])
  assert.match(lock([{...lockRow,...invalid}]),/No matched/);
ctx.st.lockSlips=true;
ctx.st.lockGuarded=true;
assert.match(lock([lockRow]),/Waiting/);
assert.match(lock([{...lockRow,GROUP:'SLIPS',GUARD_STATUS:'SHORT'}]),/No matched/);
assert.match(lock([{...lockRow,GROUP:'SLIPS',LOCK_PRICING:'SAME_GAME'}]),/0 matched days with separate games/);
