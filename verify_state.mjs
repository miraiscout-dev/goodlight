// Независимая проверка расчёта по состоянию контрактов (eth_call).
// mainnet/base — архивный eth_call на блоке отсечки; arbitrum — публичные RPC не дают архив, поэтому
// берётся текущее состояние + проверяется, что после отсечки затронутые объекты не менялись (по логам после отсечки).
import fs from 'node:fs';
import { encodeFunctionData, decodeFunctionResult, decodeEventLog } from 'viem';
const CH = {
  mainnet: { rpcs:['https://mainnet.gateway.tenderly.co','https://eth.drpc.org','https://cloudflare-eth.com'], core:'0xe731dfadbff20542e10d09d26fc71445c70d4232', nft:'0x9c5f45d5e1382e4058d334d93c6c01442012a4d9', cutoff:26757269, abi:'sf_core_1.json', nabi:'sf_nft_1.json', archive:true },
  arbitrum:{ rpcs:['https://arb1.arbitrum.io/rpc'], core:'0x5555fa783936c260f77385b4e153b9725fef1719', nft:'0x27e117cc9a8da363442e7bd0618939e3eeeacf6a', cutoff:538643417, abi:'sf_core_42161.json', nabi:'sf_nft_8453.json', archive:false },
  base:    { rpcs:['https://base.gateway.tenderly.co','https://base-rpc.publicnode.com','https://base.drpc.org'], core:'0x5555fa783936c260f77385b4e153b9725fef1719', nft:'0x27e117cc9a8da363442e7bd0618939e3eeeacf6a', cutoff:78072121, abi:'sf_core_8453.json', nabi:'sf_nft_8453.json', archive:true },
};
const MC='0xcA11bde05977b3631167028862bE2a173976CA11';
const mcAbi=[{type:'function',name:'aggregate3',stateMutability:'payable',inputs:[{name:'calls',type:'tuple[]',components:[{name:'target',type:'address'},{name:'allowFailure',type:'bool'},{name:'callData',type:'bytes'}]}],outputs:[{name:'returnData',type:'tuple[]',components:[{name:'success',type:'bool'},{name:'returnData',type:'bytes'}]}]}];
const bounties=JSON.parse(fs.readFileSync('data/bounties.json'));
const report={};
for (const ch of Object.keys(CH)){
  const c=CH[ch]; const abi=JSON.parse(fs.readFileSync(c.abi)).abi; const nabi=JSON.parse(fs.readFileSync(c.nabi)).abi; let rr=0;
  const rpc=async(m,p)=>{ for(let a=0;a<6;a++){ const u=c.rpcs[(rr++)%c.rpcs.length]; try{ const r=await fetch(u,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:1,method:m,params:p}),signal:AbortSignal.timeout(60000)}); const j=await r.json(); if(j.error) throw new Error(JSON.stringify(j.error)); return j.result;}catch(e){ if(a==5) throw e; await new Promise(r=>setTimeout(r,1000*(a+1))); } } };
  const latest=Number(BigInt(await rpc('eth_blockNumber',[])));
  const tag= c.archive ? '0x'+c.cutoff.toString(16) : '0x'+latest.toString(16);
  const multicall=async(calls)=>{ const out=[]; for(let i=0;i<calls.length;i+=300){ const chunk=calls.slice(i,i+300); const data=encodeFunctionData({abi:mcAbi,functionName:'aggregate3',args:[chunk.map(x=>({target:x.to,allowFailure:true,callData:encodeFunctionData({abi:x.abi,functionName:x.fn,args:x.args})}))]}); const res=await rpc('eth_call',[{to:MC,data},tag]); const dec=decodeFunctionResult({abi:mcAbi,functionName:'aggregate3',data:res}); dec.forEach((r,k)=>{ const x=chunk[k]; out.push(r.success?decodeFunctionResult({abi:x.abi,functionName:x.fn,data:r.returnData}):null); }); } return out; };
  const R={stateBlock: c.archive?c.cutoff:latest, mode: c.archive?'archive state at cutoff':'latest state + post-cutoff log diff', mismatches:[]};
  // логи после отсечки (для arbitrum — чтобы знать, что могло измениться)
  let touchedB=new Set(), touchedT=new Set(), newB=0, newC=0;
  if(!c.archive){ for(let f=c.cutoff+1; f<=latest; f+=10000000){ const t=Math.min(latest,f+9999999); const logs=await rpc('eth_getLogs',[{address:[c.core,c.nft],fromBlock:'0x'+f.toString(16),toBlock:'0x'+t.toString(16)}]); for(const l of logs){ let ev; try{ ev=decodeEventLog({abi:l.address.toLowerCase()===c.core?abi:nabi,data:l.data,topics:l.topics}); }catch{continue;} const a=ev.args; if(a.bountyId!==undefined) touchedB.add(a.bountyId.toString()); if(ev.eventName==='BountyCreated'){touchedB.add(a.id.toString()); newB++;} if(ev.eventName==='ClaimCreated') newC++; if(a.tokenId!==undefined) touchedT.add(a.tokenId.toString()); } } R.post_cutoff={newBounties:newB,newClaims:newC,touchedBounties:touchedB.size,touchedTokens:touchedT.size}; }
  const [bc, cc, bal] = await multicall([{to:c.core,abi,fn:'bountyCounter',args:[]},{to:c.core,abi,fn:'claimCounter',args:[]},{to:c.nft,abi:nabi,fn:'balanceOf',args:[c.core]}]);
  const bl=bounties[ch];
  R.bountyCounter=Number(bc)-newB; R.bountiesFromLogs=bl.length; if(R.bountyCounter!==bl.length) R.mismatches.push('bountyCounter');
  R.claimCounterAtCutoff=Number(cc)-newC;
  // состояние каждого баунти
  const ids=bl.map(b=>b.id);
  const bs=await multicall(ids.map(id=>({to:c.core,abi,fn:'bounties',args:[BigInt(id)]})));
  const ps=await multicall(ids.map(id=>({to:c.core,abi,fn:'getParticipants',args:[BigInt(id)]})));
  let checkedB=0;
  bl.forEach((b,k)=>{ if(touchedB.has(b.id)) return; checkedB++; const s=bs[k]; const [bid,issuer,,,amount,claimer,,claimId]=s; const p=ps[k];
    const err=m=>R.mismatches.push(ch+' bounty '+b.id+' '+m);
    if(issuer.toLowerCase()!==b.issuer) err('issuer');
    if(b.status==='completed'){ if(claimer.toLowerCase()!==b.winner) err('claimer'); if(claimId.toString()!==b.claimId) err('claimId'); if(amount!==0n) err('amount!=0');
      if(b.open){ const m=new Map(); p[0].forEach((a,i)=>{ if(p[1][i]>0n) m.set(a.toLowerCase(),(m.get(a.toLowerCase())||0n)+p[1][i]); }); const mine=new Map(b.contributors.map(([a,v])=>[a,BigInt(v)])); if(m.size!==mine.size||[...m].some(([a,v])=>mine.get(a)!==v)) err('participants'); }
      else if(p[0].length!==0) err('solo has participants'); }
    else if(b.status==='cancelled'){ if(claimer.toLowerCase()!==b.issuer) err('cancel claimer'); }
    else { if(claimer.toLowerCase()!=='0x0000000000000000000000000000000000000000') err('active claimer'); const sum=Object.values(b.ledger).reduce((x,y)=>x+BigInt(y),0n); if(sum!==amount) err('active amount'); }
  });
  R.bountiesCheckedAgainstState=checkedB;
  // владение NFT
  const owners=JSON.parse(fs.readFileSync('data/owners_'+ch+'.json')); const tids=Object.keys(owners).filter(t=>!touchedT.has(t));
  const os=await multicall(tids.map(t=>({to:c.nft,abi:nabi,fn:'ownerOf',args:[BigInt(t)]})));
  let okT=0; os.forEach((o,k)=>{ if(o && o.toLowerCase()===owners[tids[k]]) okT++; else R.mismatches.push(ch+' token '+tids[k]+' owner '+o); });
  R.tokensCheckedOwnerOf=tids.length; R.tokensOwnerMatch=okT;
  const escrowLogs=Object.values(owners).filter(o=>o===c.core).length;
  R.nftBalanceOfCoreAtState=Number(bal); R.escrowFromLogs=escrowLogs; if(c.archive && Number(bal)!==escrowLogs) R.mismatches.push('escrow balance');
  // токены вне диапазона сминченных не существуют: ownerOf(claimCounter) должен падать
  const [beyond]=await multicall([{to:c.nft,abi:nabi,fn:'ownerOf',args:[BigInt(cc)]}]); R.tokenBeyondCounterExists=beyond!==null;
  report[ch]=R; console.log(ch, JSON.stringify({...R, mismatches:R.mismatches.slice(0,10), mismatchCount:R.mismatches.length}));
}
fs.writeFileSync('output/state_verification.json', JSON.stringify(report,null,2));
