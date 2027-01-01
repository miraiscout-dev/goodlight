// Расчёт по логам poidh v3: eth_paid, eth_earned, nfts_held на блоке отсечки. Все суммы — BigInt wei.
import fs from 'node:fs';
import { decodeEventLog, formatEther, getAddress } from 'viem';
const CH = {
  mainnet: { id:1, core:'0xe731dfadbff20542e10d09d26fc71445c70d4232', nft:'0x9c5f45d5e1382e4058d334d93c6c01442012a4d9', cutoff:26757269, abi:'sf_core_1.json', nabi:'sf_nft_1.json' },
  arbitrum:{ id:42161, core:'0x5555fa783936c260f77385b4e153b9725fef1719', nft:'0x27e117cc9a8da363442e7bd0618939e3eeeacf6a', cutoff:538643417, abi:'sf_core_42161.json', nabi:'sf_nft_8453.json' },
  base:    { id:8453, core:'0x5555fa783936c260f77385b4e153b9725fef1719', nft:'0x27e117cc9a8da363442e7bd0618939e3eeeacf6a', cutoff:78072121, abi:'sf_core_8453.json', nabi:'sf_nft_8453.json' },
};
const ZERO='0x0000000000000000000000000000000000000000';
const chains=Object.keys(CH);
const wallets=new Map(); // addr -> {paid:{}, earned:{}, nfts:{}}
const W=a=>{a=a.toLowerCase(); if(!wallets.has(a)) wallets.set(a,{paid:{},earned:{},nfts:{}}); return wallets.get(a);};
const summary={}; const checks=[]; const perBounty={};
for (const ch of chains){
  const c=CH[ch]; const abi=JSON.parse(fs.readFileSync(c.abi)).abi; const nabi=JSON.parse(fs.readFileSync(c.nabi)).abi;
  const raw=JSON.parse(fs.readFileSync('data/logs_'+ch+'.json')); 
  const S={ bounties_created:0, solo_created:0, open_created:0, bounties_completed:0, bounties_cancelled:0, bounties_active_at_cutoff:0, claims_created:0, gross_eth_paid_wei:0n, gross_eth_earned_wei:0n, fee_wei:0n, payout_wei:0n, nfts_minted:0, nfts_burned:0, nfts_in_protocol_escrow:0, nfts_held_by_users:0, unique_wallets_nonzero:0, wallets_paid:0, wallets_earned:0, wallets_holding_nfts:0, unknown_events:0, last_event_block:0 };
  const B=new Map(); const owner=new Map(); const evCount={};
  for (const l of raw.logs){
    const bn=Number(BigInt(l.blockNumber)); if(bn>c.cutoff) throw new Error('log after cutoff'); S.last_event_block=Math.max(S.last_event_block,bn);
    const addr=l.address.toLowerCase();
    let ev; try{ ev=decodeEventLog({abi: addr===c.core?abi:nabi, data:l.data, topics:l.topics}); }catch(e){ S.unknown_events++; continue; }
    evCount[ev.eventName]=(evCount[ev.eventName]||0)+1; const a=ev.args;
    if(addr===c.nft){
      if(ev.eventName==='Transfer'){ const id=a.tokenId.toString(); if(a.from.toLowerCase()===ZERO) S.nfts_minted++; else if(owner.get(id)!==a.from.toLowerCase()) throw new Error(ch+' transfer from non-owner '+id);
        if(a.to.toLowerCase()===ZERO){ S.nfts_burned++; owner.delete(id);} else owner.set(id,a.to.toLowerCase()); }
      continue;
    }
    switch(ev.eventName){
      case 'BountyCreated': { const id=a.id.toString(); if(B.has(id)) throw new Error('dup bounty'); S.bounties_created++; a.isOpenBounty?S.open_created++:S.solo_created++;
        B.set(id,{id, issuer:a.issuer.toLowerCase(), open:a.isOpenBounty, ledger:new Map([[a.issuer.toLowerCase(), a.amount]]), amount:a.amount, status:'active', created_block:bn, tx:l.transactionHash}); break; }
      case 'BountyJoined': { const b=B.get(a.bountyId.toString()); const p=a.participant.toLowerCase(); b.ledger.set(p,(b.ledger.get(p)||0n)+a.amount); b.amount+=a.amount; if(b.amount!==a.latestBountyBalance) throw new Error(ch+' join balance mismatch '+b.id); break; }
      case 'WithdrawFromOpenBounty': { const b=B.get(a.bountyId.toString()); const p=a.participant.toLowerCase(); if((b.ledger.get(p)||0n)!==a.amount) throw new Error(ch+' withdraw != ledger '+b.id); b.ledger.delete(p); b.amount-=a.amount; if(b.amount!==a.latestBountyAmount) throw new Error(ch+' withdraw balance mismatch '+b.id); break; }
      case 'BountyCancelled': { const b=B.get(a.bountyId.toString()); const iss=b.issuer; const cur=b.ledger.get(iss)||0n; if(cur!==a.issuerRefund) throw new Error(ch+' cancel refund mismatch '+b.id+' '+cur+' '+a.issuerRefund); b.ledger.delete(iss); b.amount-=a.issuerRefund; b.status='cancelled'; b.cancel_block=bn; S.bounties_cancelled++; break; }
      case 'RefundClaimed': { const b=B.get(a.bountyId.toString()); const p=a.participant.toLowerCase(); if((b.ledger.get(p)||0n)!==a.amount) throw new Error(ch+' refund mismatch '+b.id); b.ledger.delete(p); b.amount-=a.amount; break; }
      case 'ClaimCreated': S.claims_created++; break;
      case 'ClaimAccepted': { const b=B.get(a.bountyId.toString()); if(b.status!=='active') throw new Error(ch+' accept non-active '+b.id);
        const sum=[...b.ledger.values()].reduce((x,y)=>x+y,0n);
        checks.push({chain:ch, check:'bounty '+b.id+' contributions == gross', ok: sum===a.bountyAmount && b.amount===a.bountyAmount});
        if(a.fee+a.payout!==a.bountyAmount) throw new Error('fee+payout');
        b.status='completed'; b.gross=a.bountyAmount; b.winner=a.claimIssuer.toLowerCase(); b.claimId=a.claimId.toString(); b.accept_block=bn; b.accept_tx=l.transactionHash; b.contributors=[...b.ledger].filter(([,v])=>v>0n);
        for (const [p,v] of b.contributors){ const w=W(p); w.paid[ch]=(w.paid[ch]||0n)+v; }
        const w=W(b.winner); w.earned[ch]=(w.earned[ch]||0n)+a.bountyAmount;
        S.bounties_completed++; S.gross_eth_paid_wei+=sum; S.gross_eth_earned_wei+=a.bountyAmount; S.fee_wei+=a.fee; S.payout_wei+=a.payout; break; }
    }
  }
  S.bounties_active_at_cutoff=[...B.values()].filter(b=>b.status==='active').length;
  S.event_counts=evCount;
  for (const [id,o] of owner){ if(o===c.core||o===c.nft){ S.nfts_in_protocol_escrow++; } else { S.nfts_held_by_users++; const w=W(o); w.nfts[ch]=(w.nfts[ch]||0)+1; } }
  checks.push({chain:ch, check:'paid == earned (wei)', ok:S.gross_eth_paid_wei===S.gross_eth_earned_wei});
  checks.push({chain:ch, check:'minted == users + escrow + burned', ok:S.nfts_minted===S.nfts_held_by_users+S.nfts_in_protocol_escrow+S.nfts_burned});
  checks.push({chain:ch, check:'claims created == NFTs minted', ok:S.claims_created===S.nfts_minted});
  checks.push({chain:ch, check:'no undecodable logs', ok:S.unknown_events===0});
  summary[ch]=S; perBounty[ch]=[...B.values()];
  fs.writeFileSync('data/owners_'+ch+'.json', JSON.stringify(Object.fromEntries(owner)));
}
// сводка по всем цепям
const T={}; for (const k of Object.keys(summary.base)){ if(typeof summary.base[k]==='bigint') T[k]=chains.reduce((s,ch)=>s+summary[ch][k],0n); else if(typeof summary.base[k]==='number' && k!=='last_event_block') T[k]=chains.reduce((s,ch)=>s+summary[ch][k],0); }
for (const ch of chains){ const S=summary[ch]; let n=0,p=0,e=0,h=0; for(const w of wallets.values()){ const a=(w.paid[ch]||0n)>0n, b=(w.earned[ch]||0n)>0n, c2=(w.nfts[ch]||0)>0; if(a||b||c2)n++; if(a)p++; if(b)e++; if(c2)h++; } S.unique_wallets_nonzero=n; S.wallets_paid=p; S.wallets_earned=e; S.wallets_holding_nfts=h; }
T.unique_wallets_nonzero=wallets.size; T.wallets_paid=[...wallets.values()].filter(w=>chains.some(c=>(w.paid[c]||0n)>0n)).length; T.wallets_earned=[...wallets.values()].filter(w=>chains.some(c=>(w.earned[c]||0n)>0n)).length; T.wallets_holding_nfts=[...wallets.values()].filter(w=>chains.some(c=>(w.nfts[c]||0)>0)).length;
summary.all=T;
// CSV
const fe=v=>v===0n?'0':formatEther(v);
const rows=[...wallets].map(([a,w])=>{ const P=chains.map(c=>w.paid[c]||0n), E=chains.map(c=>w.earned[c]||0n), N=chains.map(c=>w.nfts[c]||0);
  return {a, P, E, N, pt:P.reduce((x,y)=>x+y,0n), et:E.reduce((x,y)=>x+y,0n), nt:N.reduce((x,y)=>x+y,0)}; });
rows.sort((x,y)=> (y.pt+y.et>x.pt+x.et?1:y.pt+y.et<x.pt+x.et?-1:0) || y.nt-x.nt || (x.a<y.a?-1:1));
const header='wallet_address,eth_paid_mainnet,eth_paid_arbitrum,eth_paid_base,eth_paid_total,eth_earned_mainnet,eth_earned_arbitrum,eth_earned_base,eth_earned_total,nfts_held_mainnet,nfts_held_arbitrum,nfts_held_base,nfts_held_total';
const csv=[header,...rows.map(r=>[r.a,...r.P.map(fe),fe(r.pt),...r.E.map(fe),fe(r.et),...r.N,r.nt].join(','))].join('\n')+'\n';
fs.mkdirSync('output',{recursive:true});
fs.writeFileSync('output/poidh_v3_wallets_2026_snapshot.csv', csv);
// сверки по CSV (в wei)
const sumCol=(f)=>rows.reduce((s,r)=>s+f(r),0n);
checks.push({chain:'all', check:'CSV sum paid == CSV sum earned (wei)', ok: sumCol(r=>r.pt)===sumCol(r=>r.et)});
chains.forEach((ch,i)=>{ checks.push({chain:ch, check:'CSV paid column == gross completed (wei)', ok: sumCol(r=>r.P[i])===summary[ch].gross_eth_paid_wei}); checks.push({chain:ch, check:'CSV earned column == gross completed (wei)', ok: sumCol(r=>r.E[i])===summary[ch].gross_eth_earned_wei}); checks.push({chain:ch, check:'CSV nft column == users held', ok: rows.reduce((s,r)=>s+r.N[i],0)===summary[ch].nfts_held_by_users}); });
checks.push({chain:'all', check:'no protocol address in CSV', ok: !rows.some(r=>chains.some(ch=>r.a===CH[ch].core||r.a===CH[ch].nft))});
checks.push({chain:'all', check:'addresses unique (lowercase)', ok: new Set(rows.map(r=>r.a)).size===rows.length});
const ser=o=>JSON.parse(JSON.stringify(o,(k,v)=>typeof v==='bigint'?v.toString():v));
fs.writeFileSync('output/summary.json', JSON.stringify(ser({summary, checks}),null,2));
const bl=[]; for(const ch of chains) for(const b of perBounty[ch]) if(b.status==='completed') for(const [p,v] of b.contributors) bl.push([ch,b.id,b.open?'open':'solo',b.winner,b.claimId,b.gross.toString(),p,v.toString(),b.accept_block,b.accept_tx].join(','));
fs.writeFileSync('output/completed_bounty_contributions.csv','chain,bounty_id,type,winner,claim_id,gross_wei,contributor,contribution_wei,accept_block,accept_tx\n'+bl.join('\n')+'\n');
fs.writeFileSync('data/bounties.json', JSON.stringify(ser(Object.fromEntries(chains.map(ch=>[ch,perBounty[ch].map(b=>({...b,ledger:Object.fromEntries(b.ledger)}))])))));
console.log(JSON.stringify(ser(summary),null,1)); console.log('rows',rows.length,'failed checks',checks.filter(c=>!c.ok).length, JSON.stringify(checks.filter(c=>!c.ok).slice(0,10)), 'total checks', checks.length);
