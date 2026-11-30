const fs=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const code=fs.readFileSync('index.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1].replace(/loadAllData\(\);\s*setInterval[\s\S]*$/,'');
const context=vm.createContext({console,URL,Date,localStorage:{getItem:()=>null}});
vm.runInContext(code,context);
const fixtures=[
  [[0,1,2,3,4,5,6,7,8,9],4.5,-110,-110,1],
  [[1,2,3,4,5,5,5,6,7,8],5,130,-150,.5],
  [[10,11,12,13,14,15,16],9.5,-200,170,.35],
  [[null,'',1,2,3,4,5,6],3.5,-110,-110,1],
  [[1,2,3],2.5,-110,-110,1],
  [[1,2,3,4,5,6],2.5,null,-110,1]
];
const expected=JSON.parse(execFileSync('python3',['-c',
  'import json,sys; from nba_readiness import side_estimates; print(json.dumps([side_estimates(*x) for x in json.load(sys.stdin)]))'],{input:JSON.stringify(fixtures),encoding:'utf8'}));
fixtures.forEach((args,i)=>{
  const actual=vm.runInContext(`marketSideEstimates(...${JSON.stringify(args)})`,context)||{};
  assert.deepEqual(Object.keys(actual),Object.keys(expected[i]));
  for(const side of Object.keys(actual))for(const key of Object.keys(actual[side]))
    assert.ok(Math.abs(actual[side][key]-expected[i][side][key])<1e-10,`${i}/${side}/${key}`);
});
console.log('Ranking parity passed: paired prices, pushes, missing values, reliability and minimum samples.');
