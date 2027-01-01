// Сбор всех логов poidh v3 (core + NFT) от деплоя до блока отсечки включительно.
import fs from 'node:fs';
const CH = {
  mainnet: { rpcs:['https://mainnet.gateway.tenderly.co','https://gateway.tenderly.co/public/mainnet'], step:10000, core:'0xe731dfadbff20542e10d09d26fc71445c70d4232', nft:'0x9c5f45d5e1382e4058d334d93c6c01442012a4d9', from:25088349, to:26757269 },
  arbitrum: { rpcs:['https://arb1.arbitrum.io/rpc'], step:10000000, core:'0x5555fa783936c260f77385b4e153b9725fef1719', nft:'0x27e117cc9a8da363442e7bd0618939e3eeeacf6a', from:423059298, to:538643417 },
  base: { rpcs:['https://base.gateway.tenderly.co','https://gateway.tenderly.co/public/base'], step:10000, core:'0x5555fa783936c260f77385b4e153b9725fef1719', nft:'0x27e117cc9a8da363442e7bd0618939e3eeeacf6a', from:41026079, to:78072121 },
};
const chain = process.argv[2]; const c = CH[chain];
const fromOverride = process.argv[3] ? Number(process.argv[3]) : c.from; // NFT могли задеплоить раньше core — задаётся вручную
let rr=0;
async function rpc(m,p){ for(let a=0;a<8;a++){ const u=c.rpcs[(rr++)%c.rpcs.length]; try{ const r=await fetch(u,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:1,method:m,params:p}),signal:AbortSignal.timeout(60000)}); const t=await r.text(); let j; try{j=JSON.parse(t)}catch{ throw new Error('http '+r.status)} if(j.error){ const msg=JSON.stringify(j.error); if(/range|too many|limit exceeded|more than|10000 results/i.test(msg) && !/rate|request limit/i.test(msg)) { const e=new Error(msg); e.split=true; throw e;} throw new Error(msg);} return j.result; }catch(e){ if(e.split) throw e; await new Promise(r=>setTimeout(r,500*(a+1))); if(a==7) throw e; } } }
async function getLogs(f,t){ try{ return await rpc('eth_getLogs',[{address:[c.core,c.nft],fromBlock:'0x'+f.toString(16),toBlock:'0x'+t.toString(16)}]); }catch(e){ if(e.split && t>f){ const m=Math.floor((f+t)/2); return [...await getLogs(f,m), ...await getLogs(m+1,t)]; } throw e; } }
const ranges=[]; for(let f=fromOverride; f<=c.to; f+=c.step) ranges.push([f, Math.min(c.to, f+c.step-1)]);
const out=[]; let i=0, done=0; const CONC = chain==='arbitrum'?2:6;
async function worker(){ while(i<ranges.length){ const [f,t]=ranges[i++]; const logs=await getLogs(f,t); out.push(...logs); done++; if(done%200==0) console.error(chain,done,'/',ranges.length,out.length); } }
await Promise.all(Array.from({length:CONC},worker));
// контроль покрытия: все диапазоны обработаны
if(done!==ranges.length) throw new Error('incomplete');
out.sort((a,b)=>Number(BigInt(a.blockNumber)-BigInt(b.blockNumber))||Number(BigInt(a.logIndex)-BigInt(b.logIndex)));
const seen=new Set(); const uniq=out.filter(l=>{const k=l.transactionHash+':'+l.logIndex; if(seen.has(k))return false; seen.add(k); return true;});
fs.writeFileSync('data/logs_'+chain+'.json', JSON.stringify({chain, from:fromOverride, to:c.to, ranges:ranges.length, logs:uniq}));
console.log(chain,'ranges',ranges.length,'logs',uniq.length, 'maxBlock', uniq.length?BigInt(uniq.at(-1).blockNumber).toString():'-');
