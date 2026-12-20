// Run the actual dashboard script against isolated sheet responses and a minimal DOM.
const fs=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
// Keep same-day pregame fixtures away from midnight; contract fixtures use real time.
const clock=process.env.NBA_CONTRACT_FIXTURE?globalThis.Date.now():globalThis.Date.parse('2026-11-09T17:00:00Z');
class Date extends globalThis.Date {
  constructor(...args){super(...(args.length?args:[clock]));}
  static now(){return clock;}
}
const html=fs.readFileSync('index.html','utf8');
const code=html.match(/<script>([\s\S]*?)<\/script>/)[1].replace(/loadAllData\(\);\s*setInterval[\s\S]*$/,'');
const app={innerHTML:''};
let fixtures={};
let requests=[];let transientFailures=0;
const context=vm.createContext({
  URL,
  console:{log(){},warn(){},error(){}}, Date, AbortSignal,
  localStorage:{getItem(){return null},setItem(){}},
  document:{getElementById:id=>id==='app'?app:null,querySelectorAll:()=>[],body:{classList:{toggle(){}}}},
  fetch:async url=>{
    const parsed=new URL(url);const sheet=parsed.searchParams.get('sheet');requests.push({sheet,query:parsed.searchParams.get('tq')});
    if(transientFailures>0){transientFailures--;throw new Error('Transient network failure')}
    if((fixtures.__failSheets||[]).includes(sheet))throw new Error('Fixture network failure');
    return {ok:true,text:async()=>JSON.stringify(fixtures[sheet]||[])};
  },
  Papa:{parse:(text,options)=>{
    const data=JSON.parse(text);
    // Match PapaParse's ISO timestamp coercion when dynamic typing is enabled.
    for(const row of data)for(const [field,value] of Object.entries(row)){
      const typed=typeof options.dynamicTyping==='function'?options.dynamicTyping(field):options.dynamicTyping;
      if(typed&&typeof value==='string'&&/^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(value))row[field]=new Date(value);
    }
    options.complete({data,errors:[],meta:{fields:[]}});
  }},
});
vm.runInContext(code+'\nglobalThis.api={evaluateFeed,loadAllData,searchDashPlayer,getPlayerLogs,renderHitRateCell,getStreaks,render,teamBadge,matchupBadges,getLockInfo,refreshGameLocks,getState:()=>st,easternTodayISO,seasonForDate,normalizePlayerName,getConvergenceBoard,aiAgreesWithBet,buildCandidatePool,entryFindProp,playerAvailability,getBestBets,scoreCandidate,currentPerformanceRows,performanceTabName,entryLatestPicks};',context);
const api=context.api;
// Exact-date schedule pairs, not player rows or inferred home/away order.
vm.runInContext(`
st.feedStatus={usable:true,slateDate:'2026-11-19'};
st.tonight=[
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:' ny ',TONIGHT_OPP:'LAL',COMMENCE_TIME:'2026-11-20T00:30:00Z'},
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:'LAL',TONIGHT_OPP:'NYK',COMMENCE_TIME:new Date('2026-11-20T00:30:00Z')},
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:'BRK',TONIGHT_OPP:'BOS',COMMENCE_TIME:'2026-11-19T23:00:00Z'},
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:'BOS',TONIGHT_OPP:'BKN'},
 {SLATE_DATE:'2026-11-18',TEAM_ABBREVIATION:'PHI',TONIGHT_OPP:'DET'},
 {TEAM_ABBREVIATION:'PHI',TONIGHT_OPP:'DET'},
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:'BAD',TONIGHT_OPP:'DET'},
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:'DET',TONIGHT_OPP:'DET'},
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:'GS',TONIGHT_OPP:'PHO',COMMENCE_TIME:'bad'},
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:'CHI',TONIGHT_OPP:'MIL',COMMENCE_TIME:'2026-11-21T01:00:00Z'},
 {SLATE_DATE:'2026-11-19',TEAM_ABBREVIATION:'DAL',TONIGHT_OPP:'DEN',COMMENCE_TIME:'2026-11-19T20:00:00'}
];`,context);
assert.equal(vm.runInContext('getResearchSchedule().map(g=>g.id).join(",")',context),'BKN|BOS,LAL|NYK,CHI|MIL,DAL|DEN,GSW|PHX');
assert.equal(vm.runInContext('getResearchSchedule()[1].startMs',context),Date.parse('2026-11-20T00:30:00Z'));
const schedule=vm.runInContext('renderResearchSchedule()',context);
assert.match(schedule,/2026-11-19/);assert.match(schedule,/7:30 PM EST/);
assert.match(schedule,/assets\/team-logos\/BKN.svg/);
assert.equal((schedule.match(/class="schedule-game"/g)||[]).length,5);
assert.equal((schedule.match(/Time unavailable/g)||[]).length,3);
assert.doesNotMatch(schedule,/@|Away|Home/);
assert.match(schedule,/tabindex="0"/);
assert.match(html,/\.schedule-scroll\{[^}]*overflow-x:auto/);
assert.match(html,/\.player-market\{width:calc\(100% - 62px\);min-width:0;[^}]*flex-wrap:wrap;[^}]*margin-left:62px/,'mobile market width must account for its portrait indent');
vm.runInContext("st.tonight.push({...st.tonight[0],COMMENCE_TIME:'2026-11-20T01:30:00Z'})",context);
assert.equal(vm.runInContext("getResearchSchedule().find(g=>g.id==='LAL|NYK').startMs",context),null);
vm.runInContext('st.tonight=st.tonight.slice(1,2)',context);
assert.equal(vm.runInContext('getResearchSchedule()[0].startMs',context),Date.parse('2026-11-20T00:30:00Z'),'Date-only input retains its verified time');
vm.runInContext("st.tonight[0].COMMENCE_TIME=new Date('invalid')",context);
assert.equal(vm.runInContext('getResearchSchedule()[0].startMs',context),null);
vm.runInContext('st.feedStatus.usable=false',context);
assert.equal(vm.runInContext('getResearchSchedule().length',context),0);
assert.match(vm.runInContext('renderResearchSchedule()',context),/Schedule unavailable/);
vm.runInContext("st.feedStatus={usable:false,status:'NO_GAMES'};st.tonight=[]",context);
assert.match(vm.runInContext('renderResearchSchedule()',context),/No NBA games scheduled/);
vm.runInContext("st.tonight=[{TEAM_ABBREVIATION:'PHI',TONIGHT_OPP:'BOS',COMMENCE_TIME:'2026-11-20T00:30:00Z'}]",context);
assert.match(vm.runInContext("matchupTime('BOS','PHI')",context),/7:30 PM EST/);
assert.match(vm.runInContext("teamMatchup('PHI','BOS')",context),/7:30 PM EST/);
assert.match(vm.runInContext("matchupBadges('PHI vs BOS')",context),/7:30 PM EST/);
assert.equal(vm.runInContext("matchupTime('NYK','BOS')",context),'Time unavailable');
vm.runInContext("st.tonight.push({TEAM_ABBREVIATION:'PHI',TONIGHT_OPP:'BOS',COMMENCE_TIME:'2026-11-20T01:30:00Z'})",context);
assert.equal(vm.runInContext("matchupTime('PHI','BOS')",context),'Time unavailable');
vm.runInContext("st.tonight=[]",context);
const chartFixtures=Array.from({length:12},(_,i)=>({GAME_OPP:i%2?'BOS':'NYK',MATCHUP:i%2?'PHI @ BOS':'PHI vs. NYK',id:i}));
context.chartFixtures=chartFixtures;
assert.equal(vm.runInContext("researchChartLogs(chartFixtures,'5','ALL','ALL').length",context),5);
assert.equal(vm.runInContext("researchChartLogs(chartFixtures,'SEASON','ALL','ALL').length",context),12);
assert.equal(vm.runInContext("researchChartLogs(chartFixtures,'10','BOS','AWAY').length",context),6);
assert.equal(vm.runInContext("researchChartLogs(chartFixtures,'10','BOS','HOME').length",context),0);
assert.equal(vm.runInContext("researchChartLogs(chartFixtures,'5','ALL','ALL')[0].id",context),4);
const identity=vm.runInContext("renderPlayerSummary('<Player>',{},'RA','0','UNKNOWN')",context);
assert.match(identity,/&lt;Player&gt;/);assert.match(identity,/Tipoff unavailable/);assert.match(identity,/Not confirmed/);
assert.match(identity,/>0<\/strong>/);
assert.doesNotMatch(vm.runInContext("renderPlayerSummary('Player',{HEADSHOT_URL:'javascript:bad'},'PTS','','UNKNOWN')",context),/<img/);
const banner=vm.runInContext("renderSlateBanner({usable:true,status:'DEGRADED',aging:true,slateDate:'2026-11-13',text:'Details <safe>'})",context);
assert.match(banner,/Limited data.*Stale prices/);
assert.match(banner,/Details &lt;safe&gt;/);
assert.match(banner,/<details/);
assert.doesNotMatch(banner,/<details[^>]* open/);
assert.match(vm.runInContext("renderSlateBanner({usable:false,status:'FAILED'})",context),/Engine failed/);
assert.equal(vm.runInContext("analysisSplitValue({},'PTS',k=>'H2H_'+k)",context),null);
assert.equal(vm.runInContext("analysisSplitValue({H2H_PTS:0},'PTS',k=>'H2H_'+k)",context),0);
assert.equal(vm.runInContext("analysisSplitValue({H2H_REB:5},'RA',k=>'H2H_'+k)",context),null);
assert.equal(vm.runInContext("analysisSplitValue({H2H_REB:5,H2H_AST:3},'RA',k=>'H2H_'+k)",context),8);
assert.equal(vm.runInContext("analysisSplitValue({H2H_PTS:''},'PTS',k=>'H2H_'+k)",context),null);
assert.match(vm.runInContext("analysisSplitBars([{l:'Home',v:null,c:'blue'}])",context),/Unavailable/);
assert.match(vm.runInContext("analysisSplitBars([{l:'Away',v:0,c:'red'}])",context),/>0\.0</);
const today=api.easternTodayISO();
const stamp=new Date().toISOString();
const base={SLATE_DATE:today,SEASON:api.seasonForDate(today),LAST_UPDATED:'2026-10-19 11:00:00 AM EDT',UPDATED_AT_UTC:stamp};
const player={...base,PLAYER_NAME:'Example Player',STATUS:'AVAILABLE',TEAM_ABBREVIATION:'LAL',CURRENT_TEAM:'LAL',TONIGHT_OPP:'NYK'};
function seed(status='READY'){
  fixtures={
    NBA_Status:[{...base,STATUS:status}],
    Tonights_Opponent:[{...player}],
    Dashboard_Player_Stats:[{...player,GAME_DATE:today,PTS:20,MIN:30},{...player,SEASON:'2025-26',GAME_DATE:'2026-04-20',PTS:99}],
    DK_Player_Props:[{...player,METRIC:'PTS',DK_LINE:20.5,OVER_ODDS:-110,QUOTE_TIME:new Date().toISOString()}],
    Daily_Picks:[{DATE:'2026-04-20',player:player.PLAYER_NAME,prop_type:'PTS',line:20.5,lean:'OVER'}],
  };
}
(async()=>{
  if(process.env.NBA_RESEARCH_PREVIEW){
    seed();
    fixtures.Tonights_Opponent[0].COMMENCE_TIME=today+'T19:30:00-05:00';
    fixtures.Tonights_Opponent.push({...base,PLAYER_NAME:'Schedule Example',TEAM_ABBREVIATION:'BOS',TONIGHT_OPP:'PHI',COMMENCE_TIME:today+'T18:00:00-05:00'});
    fixtures.Dashboard_Player_Stats=Array.from({length:12},(_,i)=>({...player,
      GAME_DATE:new Date(clock-(i+1)*86400000).toISOString().slice(0,10),
      GAME_OPP:i%2?'BOS':'NYK',MATCHUP:i%2?'LAL @ BOS':'LAL vs. NYK',PTS:18+i%7*2,MIN:30,Seas_PTS:24}));
    await api.loadAllData();
    Object.assign(api.getState(),{activeTab:'dashboard',player:player.PLAYER_NAME,metric:'PTS',line:'20.5',chartRange:'SEASON'});
    api.render();
    assert.equal(api.getPlayerLogs(player.PLAYER_NAME).length,12);
    assert.ok(app.innerHTML.indexOf('class="research-schedule"')<app.innerHTML.indexOf('class="player-summary"'));
    const body=app.innerHTML.replace(/src="assets\/team-logos\/([A-Z]+)\.svg"/g,(_,team)=>`src="data:image/svg+xml;base64,${fs.readFileSync(`assets/team-logos/${team}.svg`).toString('base64')}"`);
    fs.writeFileSync('/tmp/nba-research-preview.html',`<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NBA research fixture</title>${html.match(/<style>[\s\S]*?<\/style>/)[0]}</head><body><div id="app">${body}</div></body></html>`);
  }
  // Recent-game denominators reflect the loaded sample, not the window ceiling.
  for(const count of [1,3,9,12]){
    seed();
    fixtures.Dashboard_Player_Stats=Array.from({length:count},(_,i)=>({...player,
      GAME_DATE:new Date(clock-i*86400000).toISOString().slice(0,10),PTS:30,MIN:30}));
    await api.loadAllData();
    api.getState().player=player.PLAYER_NAME;api.getState().metric='PTS';api.getState().line='20.5';
    api.render();
    for(const window of [5,10]){
      const n=Math.min(window,count);
      assert.ok(app.innerHTML.includes(`<span class="hit-key">L${window}</span><span class="hit-val">${n}/${n}</span>`));
    }
  }
  assert.match(html,/\.mini-bars-container\{[^}]*min-height:90px/);
  assert.doesNotMatch(html.match(/\.mini-bar-wrap\{[^}]*\}/)[0],/height:100%/);
  if(process.env.NBA_CONTRACT_FIXTURE){
    const contract=JSON.parse(fs.readFileSync(process.env.NBA_CONTRACT_FIXTURE,'utf8'));
    fixtures=contract.ready;await api.loadAllData();assert.equal(api.getState().error,null);
    assert.equal(api.getState().tonight.length,1);assert.equal(api.getState().playerStats.length,1);
    fixtures=contract.offDay;await api.loadAllData();assert.equal(api.getState().error,null);assert.equal(api.getState().tonight.length,0);
    assert.match(app.innerHTML,/No NBA games scheduled/);
    if(contract.future){
      fixtures=contract.future;await api.loadAllData();assert.equal(api.getState().error,null);
      assert.equal(api.getState().aiPicks.length,1);assert.equal(api.entryLatestPicks().length,1);
      assert.equal(api.getState().aiPicks[0].DATE,contract.future.NBA_Status[0].SLATE_DATE);
    }
  }
  assert.match(api.teamBadge('BOS'),/assets\/team-logos\/BOS.svg/);assert.match(api.teamBadge('BRK'),/BKN.svg/);
  assert.equal(api.teamBadge('<bad>'),'&lt;BAD&gt;');assert.match(api.matchupBadges('BOS @ DET'),/DET.svg/);
  seed('DEGRADED');fixtures.NBA_Status[0].WARNINGS='AI picks unavailable: Gemini prepaid credits depleted';
  await api.loadAllData();api.getState().activeTab='picks';api.getState().picksView='ai';api.render();
  assert.match(app.innerHTML,/Gemini project has no prepaid credits/);
  seed();fixtures.Tonights_Opponent[0].ANALYSIS_SEASON='2025-26';fixtures.Tonights_Opponent[0].BASELINE_TYPE='PRIOR_SEASON';fixtures.Tonights_Opponent[0].CURRENT_GAMES=1;
  fixtures.Dashboard_Player_Stats=[0,1,2,3,4,5].map(i=>({...player,SEASON:'2025-26',GAME_DATE:`2026-04-${20-i}`,PTS:25}));
  await api.loadAllData();assert.match(api.renderHitRateCell(player.PLAYER_NAME,'PTS',20.5),/100%/);
  assert.match(api.renderHitRateCell(player.PLAYER_NAME,'PTS',20.5),/2025-26 · 6 games · prior/);
  api.getState().activeTab='dashboard';api.render();assert.match(app.innerHTML,/1 current-season game/);
  seed();await api.loadAllData();assert.match(api.renderHitRateCell(player.PLAYER_NAME,'PTS',20.5),/1\/5 games/);
  const legacy={SEASON:'2025-26',PERFORMANCE_POLICY:'nba-market-provenance-v1',ROI_METHOD:'EQUAL_UNIT_RECORDED_ODDS'};
  const current={...legacy,SEASON:base.SEASON};
  assert.equal(api.currentPerformanceRows([legacy,current]).length,1);
  assert.equal(api.currentPerformanceRows([{...current,PERFORMANCE_POLICY:'legacy'}]).length,0);
  assert.equal(api.scoreCandidate({ai_tier:'SMASH',prop_type:'AST'}).leg_score,api.scoreCandidate({ai_tier:'LEAN',prop_type:'REB'}).leg_score);
  assert.equal(api.normalizePlayerName('Nikola Jokić'),'nikola jokic');
  assert.equal(api.evaluateFeed([]).usable,false);
  assert.equal(api.evaluateFeed([{...base,STATUS:'READY',SLATE_DATE:'2026-01-01'}]).usable,false);
  assert.equal(api.evaluateFeed([{...base,STATUS:'READY',UPDATED_AT_UTC:new Date(Date.now()-5*3600000).toISOString()}]).usable,true);
  seed();transientFailures=1;requests=[];await api.loadAllData();
  assert.equal(api.getState().error,null,'one transient request failure is retried');
  assert.equal(requests[0].sheet,'NBA_Status','status loads before bulk feeds');
  assert.ok(requests.some(r=>r.sheet.startsWith('Pick_Performance_')&&r.query==='select * limit 0'));
  assert.equal(requests.filter(r=>r.sheet.startsWith('Pick_Performance_')&&!r.query).length,0,'missing optional tabs never download fallback history');
  assert.equal(api.getState().error,null);
  assert.equal(api.getState().tonight.length,1);
  assert.equal(api.getState().playerStats.length,1);
  assert.equal(api.getState().aiPicks.length,0,'old picks must never masquerade as current');
  assert.match(app.innerHTML,/Last engine update/);
  seed();
  fixtures.NBA_Status[0].RUN_ID='research-run';
  fixtures.NBA_Status[0].UPDATED_AT_UTC=new Date(Date.now()-5*3600000).toISOString();
  fixtures.Tonights_Opponent[0].ANALYSIS_SEASON='2025-26';
  fixtures.Tonights_Opponent[0].COMMENCE_TIME=new Date(Date.now()+3600000).toISOString();
  fixtures.Daily_Picks=[{DATE:today,RUN_ID:'research-run',player:player.PLAYER_NAME,prop_type:'PTS',line:20.5,lean:'OVER'},
    {DATE:today,RUN_ID:'older-run',player:player.PLAYER_NAME,prop_type:'REB',line:5.5,lean:'OVER'}];
  for(const rows of [fixtures.Tonights_Opponent,fixtures.Dashboard_Player_Stats,fixtures.DK_Player_Props])for(const row of rows)row.RUN_ID='research-run';
  await api.loadAllData();
  assert.equal(api.getState().tonight.length,1);assert.equal(api.getState().props.length,1);
  assert.equal(api.getState().aiPicks.length,1);assert.ok(api.buildCandidatePool('LAL|NYK').candidates.length);
  assert.equal(api.getState().feedStatus.aging,true);
  assert.match(app.innerHTML,/Saved prices and injury statuses may have changed/);assert.match(app.innerHTML,/<option value="Example Player">/);
  assert.equal(api.searchDashPlayer('example',true),true);assert.equal(api.getState().player,'Example Player');
  assert.equal(api.getPlayerLogs('Example Player')[0].PTS,99,'prior-season history survives stale feed gating');
  assert.equal(api.searchDashPlayer('no such player',true),false);assert.equal(api.getState().player,'Example Player');
  api.getState().researchPlayers.push({PLAYER_NAME:'Example Other'});
  assert.equal(api.searchDashPlayer('example',true),false,'ambiguous searches must not select arbitrary players');
  assert.equal(api.searchDashPlayer('example player'),true);
  fixtures.Dashboard_Player_Stats=[0,1,2,3].map(i=>({...fixtures.Dashboard_Player_Stats[1],PTS:30,Seas_PTS:25,GAME_DATE:`2026-04-${20-i}`}));
  await api.loadAllData();
  assert.ok(api.getStreaks().length,'stale markets must not erase historical streaks');
  assert.equal(api.getStreaks()[0].dkLine,20.5,'saved market prices stay visible with the age warning');
  assert.equal(api.getStreaks()[0].opp,'NYK');assert.equal(api.getStreaks()[0].analysisSeason,'2025-26');
  api.getState().activeTab='picks';api.getState().picksView='streaks';api.render();
  assert.match(app.innerHTML,/Active Streaks/);assert.match(app.innerHTML,/Last game 2026-04-20/);
  assert.match(app.innerHTML,/rerun the engine/);assert.equal(api.getState().props.length,1);

  seed();
  const tomorrow=new Date(Date.parse(today+'T12:00:00Z')+86400000).toISOString().slice(0,10);
  for(const name of ['NBA_Status','Tonights_Opponent','Dashboard_Player_Stats','DK_Player_Props'])for(const row of fixtures[name])row.SLATE_DATE=tomorrow;
  fixtures.Tonights_Opponent[0].COMMENCE_TIME=tomorrow+'T23:59:59-04:00';
  fixtures.Daily_Picks=[{DATE:tomorrow,player:player.PLAYER_NAME,prop_type:'PTS',line:20.5,lean:'OVER'}];
  await api.loadAllData();assert.equal(api.getState().error,null);assert.equal(api.getState().tonight.length,1);
  assert.equal(api.getState().aiPicks.length,1);assert.equal(api.entryLatestPicks().length,1);
  assert.ok(api.buildCandidatePool('LAL|NYK').candidates.length);assert.match(app.innerHTML,new RegExp(tomorrow));
  assert.equal(api.getState().pickGuard,null,'future slate picks are not stale merely because they are tomorrow');
  seed();await api.loadAllData();
  fixtures.Daily_Picks=[{DATE:today,player:player.PLAYER_NAME,prop_type:'PTS',line:20.5,lean:'OVER'},
    {DATE:today,player:player.PLAYER_NAME,prop_type:'REB',line:4.5,lean:'OVER'}];
  await api.loadAllData();assert.equal(api.getState().aiPicks.length,2,'different markets must survive deduplication');
  fixtures.NBA_Status=[];await api.loadAllData();
  assert.equal(api.getState().tonight.length,0);assert.equal(api.getState().props.length,0);
  assert.ok(api.getState().researchPlayers.length,'historical players remain searchable without a live slate');assert.equal(api.getState().error,null);
  seed('NO_GAMES');await api.loadAllData();assert.match(app.innerHTML,/No NBA games scheduled/);
  assert.equal(api.getState().tonight.length,0);
  seed('NO_GAMES');fixtures.NBA_Status[0].RUN_ID='off-day-run';fixtures.Dashboard_Player_Stats[0].RUN_ID='old-run';
  await api.loadAllData();assert.equal(api.getState().error,null);assert.match(app.innerHTML,/No NBA games scheduled/);
  fixtures.Tonights_Opponent=[];await api.loadAllData();assert.equal(api.getState().error,null);
  fixtures.__failSheets=['Dashboard_Player_Stats','Home_Away_Splits','Teammate_Correlations'];
  await api.loadAllData();assert.equal(api.getState().error,null);assert.match(app.innerHTML,/No NBA games scheduled/);
  seed();fixtures.__failSheets=['Dashboard_Player_Stats'];await api.loadAllData();
  assert.match(api.getState().error,/Required slate feed/);assert.equal(api.getState().tonight.length,0);
  assert.doesNotMatch(app.innerHTML,/Check Google Sheet sharing settings/);
  assert.equal(api.evaluateFeed([{...base,STATUS:'READY',UPDATED_AT_UTC:''}]).usable,false,'locale timestamp cannot establish freshness');
  seed('FAILED');await api.loadAllData();assert.match(app.innerHTML,/engine run failed/);assert.equal(api.getState().props.length,0);
  seed('WARMUP');await api.loadAllData();assert.match(app.innerHTML,/history is still building/);
  seed('UPDATING');await api.loadAllData();assert.equal(api.getState().props.length,0);
  seed();fixtures.NBA_Status[0].RUN_ID='new-run';await api.loadAllData();
  assert.notEqual(api.getState().error,null,'mixed snapshots must fail closed');
  seed();
  const future=new Date(Date.now()+3600000).toISOString();
  fixtures.Tonights_Opponent[0].COMMENCE_TIME=future;
  fixtures.Daily_Picks=[{DATE:today,player:player.PLAYER_NAME,prop_type:'PTS',line:24.5,lean:'OVER',confidence:'SMASH'}];
  fixtures.DK_Player_Props[0].DK_LINE=25.5;fixtures.DK_Player_Props[0].OVER_ODDS=150;
  await api.loadAllData();
  assert.equal(api.entryFindProp(player.PLAYER_NAME,'PTS',24.5),null);
  assert.equal(api.buildCandidatePool('LAL|NYK').candidates.some(row=>row.source==='AI'),false,'AI price cannot come from another line');
  assert.ok(api.buildCandidatePool('LAL|NYK').candidates.length);
  for(const status of ['OUT','UNKNOWN']){
    fixtures.Tonights_Opponent[0].STATUS=status;await api.loadAllData();
    assert.equal(api.buildCandidatePool('LAL|NYK').candidates.length,0,status+' must be excluded');
  }
  fixtures.Tonights_Opponent[0].STATUS='AVAILABLE';fixtures.Tonights_Opponent[0].MINUTES_RESTRICTED=true;
  await api.loadAllData();assert.equal(api.getState().aiPicks.length,1);assert.equal(api.buildCandidatePool('LAL|NYK').candidates.length,0);
  assert.equal(api.playerAvailability(player.PLAYER_NAME),'MINUTES RESTRICTED');assert.equal(api.getBestBets().length,0);
  fixtures.Tonights_Opponent[0].MINUTES_RESTRICTED=false;fixtures.Tonights_Opponent[0].COMMENCE_TIME=new Date(Date.now()-3600000).toISOString();
  await api.loadAllData();assert.equal(api.buildCandidatePool('LAL|NYK').candidates.length,0,'started games must be excluded');
  assert.equal(api.getState().aiPicks.length,1,'published picks remain visible after tipoff');assert.equal(api.getLockInfo(player.PLAYER_NAME).started,true);
  api.getState().activeTab='picks';api.getState().picksView='ai';api.render();assert.match(app.innerHTML,/LOCKED/);
  fixtures.Tonights_Opponent[0].COMMENCE_TIME=future;fixtures.DK_Player_Props[0].OVER_ODDS=50;
  await api.loadAllData();assert.equal(api.buildCandidatePool('LAL|NYK').candidates.length,0,'invalid odds must be excluded');
  // Engine lists must work without a matching research market and must not borrow its price.
  seed('DEGRADED');
  const runId='verified-run';
  fixtures.NBA_Status[0].RUN_ID=runId;
  const roster=['One','Two','Three','Four'].map((name,i)=>({...player,PLAYER_NAME:name,
    RUN_ID:runId,COMMENCE_TIME:future,CURRENT_TEAM:i<2?'LAL':'NYK',TEAM_ABBREVIATION:i<2?'LAL':'NYK',
    TONIGHT_OPP:i<2?'NYK':'LAL'}));
  fixtures.Tonights_Opponent=roster;
  fixtures.Dashboard_Player_Stats.forEach(r=>r.RUN_ID=runId);
  fixtures.DK_Player_Props=[{...roster[0],METRIC:'PTS',DK_LINE:30.5,OVER_ODDS:155,QUOTE_TIME:stamp},
    {...roster[3],METRIC:'PTS',DK_LINE:22.5,OVER_ODDS:105,QUOTE_TIME:stamp}];
  const published=roster.map((r,i)=>({DATE:today,RUN_ID:runId,player:r.PLAYER_NAME,team:r.CURRENT_TEAM,
    opponent:r.TONIGHT_OPP,prop_type:'PTS',lean:'OVER',line:20.5,rank:i+1,BOOK:'fanduel',ODDS:-112,
    EVENT_ID:'game',PUBLICATION_ID:'pick-'+i,RECOMMENDATION_STATUS:'ELIGIBLE',MARKET_VALIDATED:true,
    COMMENCE_TIME:future,QUOTE_TIME:stamp,MODEL_EV_PCT:8}));
  fixtures.Daily_Picks=[published[2],published[0],published[1],published[0],
    {...published[3],RUN_ID:'previous-run'},{...published[3],RECOMMENDATION_STATUS:'RESEARCH_ONLY'}];
  await api.loadAllData();
  const state=api.getState(),slips=()=>vm.runInContext('getSmartSlips()',context);
  assert.equal(state.error,null);
  assert.equal(api.getBestBets().map(b=>b.rank).join(','),'1,2,3');
  assert.equal(slips().slips3.length,1);
  assert.equal(slips().slips4.length,0);
  for(const leg of slips().slips3[0].legs){
    assert.equal(leg.line,20.5);assert.equal(leg.odds,-112);assert.equal(leg.book,'fanduel');
    assert.equal(leg.lean,'OVER');
  }
  Object.assign(state,{activeTab:'picks',picksView:'bets',slipLegs:'3'});
  api.render();assert.match(app.innerHTML,/FD -112/);assert.doesNotMatch(app.innerHTML,/Players of the Day|Lowers: research only/);
  assert.match(app.innerHTML,/Featured · Top 3/);
  state.aiPicks.push(published[3]);
  state.tonight[0].TRADE_STATUS='OBSERVATION_ONLY';
  assert.equal(api.getBestBets().map(b=>b.rank).join(','),'2,3,4');
  api.render();
  const [featured,more]=app.innerHTML.split('More engine picks');
  assert.doesNotMatch(featured,/>#4</);
  assert.match(more,/>#4</);
  state.aiPicks.pop();
  assert.equal(slips().slips3.length,0);
  delete state.tonight[0].TRADE_STATUS;
  state.picksView='slips';api.render();assert.match(app.innerHTML,/Rank sum: 6/);
  const first=state.aiPicks[0];
  for(const change of [{ODDS:50},{line:''},{BOOK:''},{lean:'UNDER'},{opponent:'BOS'},
      {RECOMMENDATION_STATUS:'RESEARCH_ONLY'},{MARKET_VALIDATED:false},{RUN_ID:'stale'},
      {DATE:'2026-01-01'},{QUOTE_TIME:new Date(Date.now()-5*3600000).toISOString()},
      {COMMENCE_TIME:new Date(Date.now()-1000).toISOString()}]){
    state.aiPicks[0]={...first,...change};
    assert.equal(api.getBestBets().length,2,JSON.stringify(change));
    assert.equal(slips().slips3.length,0);
  }
  state.aiPicks[0]=first;
  state.tonight[0].STATUS='OUT';
  assert.equal(slips().slips3.length,0);
  state.tonight[0].STATUS='AVAILABLE';
  state.tonight[0].OVER_RECOMMENDATION_STATUS='RESEARCH_ONLY';
  assert.equal(api.getBestBets().length,2);
  assert.equal(slips().slips3.length,0);
  state.tonight[0].OVER_RECOMMENDATION_STATUS='ELIGIBLE';
  Object.assign(state.tonight[0],{WORKLOAD_POLICY:'workload-stability-v2',WORKLOAD_STATUS:'STABLE',
    WORKLOAD_DATE:today,WORKLOAD_CHECKED_AT:stamp,WORKLOAD_VALID_UNTIL:future});
  state.aiPicks[0]={...first,lean:'UNDER'};
  assert.equal(slips().slips3[0].legs[0].lean,'UNDER');
  Object.assign(state.tonight[0],{WORKLOAD_POLICY:'nba-rotation-v3',WORKLOAD_HISTORY_N:8,
    WORKLOAD_BASELINE_SINCE:'2026-10-20'});
  assert.equal(slips().slips3[0].legs[0].lean,'UNDER');
  state.tonight[0].WORKLOAD_POLICY='nba-rotation-v4';
  assert.equal(slips().slips3[0].legs[0].lean,'UNDER');
  Object.assign(state.tonight[0],{TRADE_STATUS:'ESTABLISHED',NEW_TEAM_GAMES:20});
  assert.equal(slips().slips3.length,0);
  state.tonight[0].WORKLOAD_POLICY='nba-rotation-v6';
  assert.equal(slips().slips3[0].legs[0].lean,'UNDER');
  state.tonight[0].WORKLOAD_STATUS='UNKNOWN';
  assert.equal(slips().slips3.length,0);
  state.aiPicks[0]={...first,lean:'OVER'};
  assert.equal(slips().slips3[0].legs[0].lean,'OVER');
  state.tonight[0].NEW_TEAM_GAMES=19;
  assert.equal(slips().slips3.length,0);
  state.aiPicks[0]={...first,lean:'UNDER'};
  state.tonight[0].WORKLOAD_STATUS='STABLE';
  state.tonight[0].TRADE_STATUS='RESEARCH_ONLY';
  assert.equal(slips().slips3.length,0);
  state.tonight[0].TRADE_STATUS='CLEARED';
  state.tonight[0].NEW_TEAM_GAMES=8;
  assert.equal(slips().slips3[0].legs[0].lean,'UNDER');
  state.tonight[0].WORKLOAD_HISTORY_N=7;
  assert.equal(slips().slips3.length,0);
  state.tonight[0].WORKLOAD_HISTORY_N=8;
  state.tonight[0].WORKLOAD_VALID_UNTIL=new Date(Date.now()-1).toISOString();
  assert.equal(slips().slips3.length,0);
  state.aiPicks=[];
  assert.equal(api.getBestBets().length,0);
  api.render();assert.match(app.innerHTML,/No extra markets were added/);
  state.picksView='bets';api.render();assert.match(app.innerHTML,/No open engine picks/);
  seed();fixtures.Daily_Picks=[{DATE:today,RUN_NUMBER:1,player:player.PLAYER_NAME,prop_type:'REB',line:4.5,lean:'OVER'},
    {DATE:today,RUN_NUMBER:2,player:player.PLAYER_NAME,prop_type:'PTS',line:20.5,lean:'OVER'}];
  await api.loadAllData();
  vm.runInContext(`getMarketResearch=()=>[{name:'Example Player',metric:'REB',dkLine:4.5,lean:'OVER',edge:.1},{name:'Example Player',metric:'PTS',dkLine:20.5,lean:'OVER',edge:.1}];getStreaks=()=>[{player:'Example Player',stat:'PTS',streak:5},{player:'Example Player',stat:'REB',streak:5}];getDueBoard=()=>[];getHeaters=()=>[];resetDerived();`,context);
  const board=api.getConvergenceBoard();assert.equal(board.length,1);assert.equal(board[0].sourceCount,3);
  assert.equal(api.aiAgreesWithBet({player:'Example Player',prop_type:'PTS',lean:'OVER',line:21.5},{name:'Example Player',metric:'PTS',lean:'OVER',dkLine:20.5}),false);
  assert.equal(fs.readFileSync('index.html','utf8'),html,'HTML and compatibility source must stay in sync');
  assert.match(vm.runInContext("renderOverallCard([], 'all_time')",context),/direct receipts are never backfilled/);
  assert.match(vm.runInContext("renderOverallCard([{TIME_WINDOW:'all_time',DIMENSION_TYPE:'publication_cohort',DIMENSION_VALUE:'RECONSTRUCTED_PREGAME_FEED',N_PICKS_DECISIVE:2,HIT_RATE:0.5,ROI_PER_PICK:-5}], 'all_time')",context),/Reconstructed pregame feed/);
  assert.match(vm.runInContext("renderOverallCard([{TIME_WINDOW:'all_time',DIMENSION_TYPE:'publication_cohort',DIMENSION_VALUE:'VERIFIED_PREGAME_FEED',N_PICKS_DECISIVE:2,HIT_RATE:0.5,ROI_PER_PICK:-5}], 'all_time')",context),/Verified pregame feed.*2 decisive.*-5.0%/);
  console.log('Dashboard regression checks passed: current/stale/missing/updating/off-day/warmup feeds, season isolation, pick dates, deduplication, and empty-state rendering.');
})().catch(e=>{console.error(e);process.exitCode=1});
