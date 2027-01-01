# Картинка заявки: сводка и сверки (matplotlib)
import json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
d=json.load(open('output/summary.json')); S=d['summary']; checks=d['checks']
W=10**18
ch=['mainnet','arbitrum','base','all']; lab=['Ethereum','Arbitrum','Base','All chains']
fig=plt.figure(figsize=(16,9),dpi=110,facecolor='#0f1117')
fig.text(0.03,0.93,'poidh v3 — wallet-level snapshot, end of 2026 (cutoff ts 1798804799)',color='white',fontsize=22,weight='bold')
fig.text(0.03,0.885,'Cutoff blocks: Ethereum 26,757,269 · Arbitrum 538,643,417 · Base 78,072,121 (inclusive). Source: on-chain logs + eth_call state checks.',color='#9aa4b2',fontsize=12.5)
rows=[('Bounties created','bounties_created',None),('Bounties completed','bounties_completed',None),('Bounties cancelled','bounties_cancelled',None),('Active (unfinished) at cutoff','bounties_active_at_cutoff',None),
 ('Gross ETH paid (6 dp)','gross_eth_paid_wei','eth'),('Gross ETH earned (6 dp)','gross_eth_earned_wei','eth'),('NFTs minted','nfts_minted',None),('NFTs held by user wallets','nfts_held_by_users',None),('NFTs in protocol escrow','nfts_in_protocol_escrow',None),('NFTs burned','nfts_burned',None),('Unique wallets, non-zero activity','unique_wallets_nonzero',None)]
def f(v,t):
  if t=='eth':
    return f"{int(v)/W:.6f}" 
  return f"{int(v):,}"
ax=fig.add_axes([0.03,0.2,0.62,0.64]); ax.axis('off')
cell=[[r[0]]+[f(S[c][r[1]],r[2]) for c in ch] for r in rows]
t=ax.table(cellText=cell,colLabels=['Metric']+lab,loc='upper left',cellLoc='right',colLoc='right',colWidths=[0.27,0.15,0.17,0.2,0.21])
t.auto_set_font_size(False); t.set_fontsize(11); t.scale(1,1.75)
for (r,c),x in t.get_celld().items():
  x.set_edgecolor('#2a2f3a'); x.set_text_props(color='white'); x.set_facecolor('#171a22' if r%2 else '#1d212b')
  if r==0: x.set_facecolor('#2b3350'); x.set_text_props(color='white',weight='bold')
  if c==0: x._loc='left'
ax2=fig.add_axes([0.71,0.5,0.27,0.33],facecolor='#171a22')
vals=[int(S[c]['gross_eth_paid_wei'])/W for c in ch[:3]]
b=ax2.bar(lab[:3],vals,color=['#627eea','#28a0f0','#0052ff'])
for x,v in zip(b,vals): ax2.text(x.get_x()+x.get_width()/2,v,f'{v:.4f}',ha='center',va='bottom',color='white',fontsize=11)
ax2.set_title('Gross ETH, completed bounties',color='white',fontsize=12); ax2.tick_params(colors='#c9d1d9'); [s.set_color('#2a2f3a') for s in ax2.spines.values()]
ok=sum(1 for c in checks if c['ok']); n=len(checks)
fig.text(0.68,0.40,f'Reconciliation in wei: {ok}/{n} checks passed',color='#3fb950' if ok==n else '#f85149',fontsize=13,weight='bold')
lines=['• paid == earned per chain and across all chains','• every completed bounty: contributions == gross amount','• minted == user-held + escrow + burned (0 burned)','• ownerOf() of all 7,750 tokens == log replay','• bountyCounter / claimCounter / escrow balanceOf match','• every bounty state (issuer, claimer, participants) matches']
for i,l in enumerate(lines): fig.text(0.68,0.36-i*0.035,l,color='#c9d1d9',fontsize=10.5)
fig.text(0.03,0.16,'Exact gross paid = earned (wei): '+' · '.join(l+' '+S[c]['gross_eth_paid_wei'] for l,c in zip(['ETH','ARB','BASE','ALL'],ch)),color='white',fontsize=11)
fig.text(0.03,0.06,'CSV: one row per wallet (549 wallets), 13 columns, full-precision ETH, protocol-held NFTs excluded and reported separately.',color='#9aa4b2',fontsize=12)
fig.text(0.03,0.025,'Code & data: github.com/miraiscout-dev/goodlight/tree/poidh-v3-snapshot-2026',color='#58a6ff',fontsize=12)
fig.savefig('output/summary.png',facecolor=fig.get_facecolor())
