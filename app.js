{
const D=JSON.parse(document.getElementById('data').textContent);
const G=JSON.parse(document.getElementById('golddata').textContent);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl=u=>/^https:\/\//.test(u)?u:'#';
const CC=['USD','EUR','GBP','JPY','AUD','CAD','CHF','NZD','CNY','XAU'];
const KW={USD:/\b(US|U\.S|USD|Dollar|Fed|FOMC|payrolls|NFP|Nonfarm|Treasury|UoM)\b/i,EUR:/\b(EUR|Euro|ECB|Eurozone|German|DAX|Lagarde|Nagel|CAC)\b/i,GBP:/\b(GBP|Pound|Sterling|BoE|UK|FTSE)\b/i,JPY:/\b(JPY|Yen|BoJ|Japan)/i,AUD:/\b(AUD|Australian|RBA|Aussie)\b/i,CAD:/\b(CAD|Canad|BoC|loonie)/i,CHF:/\b(CHF|Swiss|SNB)\b/i,NZD:/\b(NZD|RBNZ|Kiwi|New Zealand)\b/i,CNY:/\b(CNY|Yuan|China|Chinese|PBoC)\b/i,XAU:/\b(Gold|XAU|Silver|XAG)\b/i};
const RISK=/\b(safe.haven|risk.off|yields?|inflation|Hormuz|geopolit|central banks?|rate hike|Bitcoin|Week Ahead|main events|Jobs Friday)\b/i;
const classify=n=>{n.c=CC.filter(c=>KW[c].test(n.t));n.rel=!!n.tl||n.c.includes('XAU')||n.c.includes('USD')||RISK.test(n.t);return n};
D.news.forEach(classify);
D.news=D.news.filter(n=>n.rel);
let imp=new Set(['H','M']),past=false;
let now=new Date();
const TZ='Europe/London';const fmtT=d=>d.toLocaleTimeString('en-GB', {hour:'2-digit',minute:'2-digit',timeZone:TZ});
const fmtD=d=>d.toLocaleDateString('en-GB', {weekday:'short',day:'numeric',month:'short',timeZone:TZ});
const ago=p=>{const m=Math.round((now-new Date(p))/6e4);return m<60?m+' min ago':m<1440?Math.round(m/60)+' h ago':Math.round(m/1440)+' d ago'};
const impH=i=>`<span class="imp ${i}" title="${{H:'High',M:'Medium',L:'Low'}[i]} impact"><i></i><i></i><i></i></span>`;
const agoEl=()=>{const m=Math.round((Date.now()-new Date(G.refreshed||G.asof))/6e4);return m<1?'just now':m<60?m+' min ago':m<1440?Math.floor(m/60)+' h '+(m%60)+' min ago':Math.floor(m/1440)+' days ago'};
setInterval(()=>{const e=document.getElementById('agoT');if(e)e.textContent=agoEl()},30000);
document.getElementById('asof').innerHTML='Live price every 30 seconds, news every few minutes<br>Outlook refreshed <span id="agoT">'+agoEl()+'</span><br><strong>'+esc(new Date(G.refreshed||G.asof).toLocaleString('en-GB', {weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:TZ}))+' UK</strong>';

const srcSel=document.getElementById('src');
srcSel.innerHTML='<option value="">All sources</option>'+[...new Set(D.news.map(n=>n.s))].map(s=>`<option>${esc(s)}</option>`).join('');
const tf=document.getElementById('tf');tf.addEventListener('change',()=>renderNews());const q=document.getElementById('q');q.addEventListener('input',()=>renderNews());srcSel.addEventListener('change',()=>renderNews());

function renderNews(){
  const term=q.value.trim().toLowerCase(),s=srcSel.value;
  const L=D.news.filter(n=>(!s||n.s===s)&&(!term||n.t.toLowerCase().includes(term))&&(!tf.value||(n.tl||'N')===tf.value)).sort((a,b)=>(b.c.includes('XAU')-a.c.includes('XAU'))||b.p.localeCompare(a.p));
  document.getElementById('news').innerHTML=L.length?L.map(n=>`<li${n.fresh?' class="new"':''}><a href="${esc(safeUrl(n.u))}" target="_blank" rel="noopener">${esc(n.t)}</a><div class="meta">${esc(n.s)} · ${esc(ago(n.p))}${n.tl?` · <span class="tilt ${n.tl==='B'?'b':'r'}">${n.tl==='B'?'&#9650; Bullish gold':'&#9660; Bearish gold'}</span>`:''}</div></li>`).join(''):'<li class="empty">No headlines match these filters.</li>';
}
function calOk(e){return e.c==='USD'||e.c==='All'||/Rate Decision|Cash Rate|Overnight Rate|Policy Rate|Funds Rate|ECB|BOJ|BoJ/.test(e.e)||(e.c==='CNY'&&/CPI|Trade/.test(e.e))}
function num(v){const m=String(v).replace(/,/g,'').match(/-?\d+(\.\d+)?/);if(!m)return null;let x=parseFloat(m[0]);const u=String(v).slice(-1).toUpperCase();if(u==='K')x*=1e3;if(u==='M')x*=1e6;if(u==='B')x*=1e9;if(u==='T')x*=1e12;return x}
function tone(e){if(!e.a||!e.f)return'';const a=num(e.a),f=num(e.f);if(a===null||f===null||a===f)return'';const inv=/Unemployment|Claims|Jobless/i.test(e.e);return (a>f)!==inv?'good':'bad'}
function renderCal(){
  let rows='',lastD='',lastT='',nextDone=false;
  const L=D.cal.filter(e=>imp.has(e.i)&&calOk(e)&&(past||new Date(e.t)>=startToday()));
  const IMP={H:'High',M:'Medium',L:'Low'};
  for(const e of L){const d=new Date(e.t),k=fmtD(d),tm=fmtT(d),nd=k!==lastD;
    if(nd){rows+=`<tr class="dh"><td colspan="8">${esc(k)}</td></tr>`;lastT=''}
    const isNext=!nextDone&&d>now;if(isNext)nextDone=true;
    rows+=`<tr data-k="${D.cal.indexOf(e)}" tabindex="0" aria-expanded="false" class="${[nd?'ds':'',d<now?'past':'',isNext?'nx':''].join(' ')}"><td class="dt">${nd?esc(k):''}</td><td class="t">${tm!==lastT?esc(tm):''}</td><td><span class="ccy">${esc(e.c)}</span></td><td><span class="ib ${esc(e.i)}" title="${IMP[e.i]} impact" aria-label="${IMP[e.i]} impact"></span></td><td class="evn">${esc(e.e)}${goldRx(e)?`<span class="gr">${esc(goldRx(e))}</span>`:''}</td><td class="n ac ${tone(e)}">${esc(e.a||'')}</td><td class="n fc">${esc(e.f)}</td><td class="n pv">${esc(e.p)}</td></tr>`;
    lastD=k;lastT=tm}
  document.getElementById('cal').innerHTML=rows||'<tr><td colspan="8" class="empty">No events match these filters.</td></tr>';
}
function startToday(){const d=new Date();d.setHours(0,0,0,0);return d}
function renderNext(){
  const L=D.cal.filter(e=>new Date(e.t)>now&&e.i!=='L'&&calOk(e)).slice(0,7);
  document.getElementById('next').innerHTML=L.length?L.map(e=>{const d=new Date(e.t);return `<div class="ev"><div><div class="tm">${esc(fmtT(d))}</div><div class="dy">${esc(fmtD(d))}</div></div><div><div class="nm">${esc(e.e)}</div><div class="meta"><span class="ccy">${esc(e.c)}</span>${impH(e.i)}${e.f?'Forecast '+esc(e.f)+' · ':''}${e.p?'Previous '+esc(e.p):''}</div></div></div>`}).join(''):'<p class="empty">No upcoming events in this snapshot for these currencies.</p>';
}
let lastG=G;
function renderGold(g){lastG=g;
  document.getElementById('gsub').textContent='Written '+new Date(g.asof).toLocaleString('en-GB', {day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:TZ})+' UK'+' from this page\'s headlines and calendar';
  document.getElementById('gbias').textContent=g.bias;
  document.getElementById('gsum').textContent=g.summary;
  const w=g.weights;
  document.getElementById('gmeter').innerHTML=`<div style="flex:${+w.down} 1 0;background:var(--dn)">${+w.down}%</div><div style="flex:${+w.range} 1 0;background:var(--lo)">${+w.range}%</div><div style="flex:${+w.up} 1 0;background:var(--up)">${+w.up}%</div>`;
  const li=a=>'<ul>'+a.map(x=>`<li>${esc(x)}</li>`).join('')+'</ul>';
  const px=G.price;if(px&&px.price){const up=+px.chg>=0;document.getElementById('gpx').innerHTML=`<span class="p">${esc(Number(px.price).toLocaleString('en-GB',{minimumFractionDigits:2}))}</span><span class="c ${up?'up':'dn'}">${up?'+':''}${esc(px.chg)} (${up?'+':''}${esc(px.pct)}%)</span><span class="s">${px.live?`Live XAU/USD, updated ${esc(new Date(px.at).toLocaleTimeString('en-GB',{timeZone:TZ}))} UK from ${esc(px.src)}. Indicative mid price, not a dealing quote; change is for today.`:`XAU/USD at the last refresh, ${esc(new Date(px.at).toLocaleString('en-GB',{weekday:'short',hour:'2-digit',minute:'2-digit',timeZone:TZ}))} UK, from ${esc(px.src)}. Not a live quote.`}</span>`}else document.getElementById('gpx').remove();
  if(Array.isArray(g.levels)){const K={R:'Resistance',P:'Pivot',S:'Support'};const LV=g.levels.slice();if(px&&px.price){const i=LV.findIndex(l=>l.p<px.price);LV.splice(i<0?LV.length:i,0,{p:px.price,k:'now',d:'Price at the last refresh'})}document.getElementById('glevels').innerHTML=LV.map(l=>`<div class="lv ${esc(l.k)}"><span class="px num">${esc(Number(l.p).toLocaleString('en-GB'))}</span><span class="lk">${esc(K[l.k]||(l.k==='now'?'Price now':''))}</span><span class="ld">${esc(l.d)}</span></div>`).join('');document.getElementById('gnote').textContent=g.levelsNote||''}
  document.getElementById('gbody').innerHTML=`<h3>What would push it higher</h3>${li(g.bull)}<h3>What would push it lower</h3>${li(g.bear)}<h3>Watch this week</h3>${li(g.watch)}`;
}
function renderTilt(){const b=D.news.filter(n=>n.tl==='B').length,r=D.news.filter(n=>n.tl==='R').length,n=D.news.length-b-r,tot=Math.max(1,b+r);
  document.getElementById('tiltbox').innerHTML=`<strong>Headline tilt:</strong> ${b} bullish for gold, ${r} bearish, ${n} neutral <a href="#headlines" style="font-size:13px">see them</a><div class="bar" aria-hidden="true"><div style="width:${b*100/tot}%;background:var(--up)"></div><div style="width:${r*100/tot}%;background:var(--dn)"></div></div>`}
function goldRx(e){if(/Interest Rate Decision|Federal Funds Rate|FOMC Statement|FOMC Economic Projections/.test(e.e)&&e.c==='USD')return'Hike or hawkish signal usually weighs on gold; a pause or dovish tone usually lifts it';
  if(/FOMC Press/.test(e.e))return'Hawkish tone usually weighs on gold; dovish tone usually lifts it';
  if(e.c!=='USD'||e.i==='L')return'';
  if(/Unemployment|Claims|Jobless/i.test(e.e))return'Higher than forecast usually lifts gold';
  if(/CPI|PPI|PCE|Payroll|Employment|GDP|Retail|ISM|PMI|Sentiment|Earnings|Productivity|Labor Costs/i.test(e.e))return'Higher than forecast usually weighs on gold (stronger dollar)';return''}
function render(){renderTilt();renderNews();renderCal();renderNext()}
document.querySelectorAll('[data-i]').forEach(b=>b.addEventListener('click',()=>{const i=b.dataset.i;imp.has(i)?imp.delete(i):imp.add(i);b.setAttribute('aria-pressed',String(imp.has(i)));renderCal()}));
const sp=document.getElementById('showpast');sp.addEventListener('click',()=>{past=!past;sp.setAttribute('aria-pressed',String(past));renderCal()});
renderGold(G);render();

// Event details, market hours, countdown
const SPEC=[
[/Fed Interest Rate|Federal Funds Rate|FOMC Statement|FOMC Economic Projections/i,'The Federal Reserve\'s target for the federal funds rate, set at FOMC meetings about eight times a year.','The Fed. The statement comes out at the decision time; the chair\'s press conference follows 30 minutes later.','The single biggest regular driver of gold. Higher US rates raise the return on cash and Treasuries, which pays more than gold, and usually lift the dollar. The tone about future moves often matters more than the decision itself.'],
[/FOMC Press|Fed Chair|Powell|Fed .*Speaks|FOMC Member/i,'Comments from Fed officials about the economy and the path of interest rates.','Federal Reserve.','Hints of more hikes usually weigh on gold; hints of cuts or a pause usually lift it. Markets can move sharply on single phrases.'],
[/Core CPI|CPI Core/i,'Change in consumer prices excluding food and energy, the Fed\'s preferred read on underlying inflation in the CPI report.','US Bureau of Labor Statistics, monthly, about mid-month at 1:30 pm UK.','Hotter than forecast raises the chance of higher US rates and usually weighs on gold. Softer than forecast usually lifts it.'],
[/CPI/i,'Change in the prices consumers pay for a basket of goods and services, the headline inflation measure.','Statistics office of the country (US: Bureau of Labor Statistics, monthly).','For US CPI, hotter than forecast usually weighs on gold through higher rate expectations and a firmer dollar. Other countries\' CPI matters less, mainly through their own currency.'],
[/Non-Farm|Nonfarm|Payrolls/i,'Change in the number of people employed, excluding farm workers, government agencies aside.','US Bureau of Labor Statistics, monthly, usually the first Friday at 1:30 pm UK.','One of the biggest monthly movers. Strong jobs usually firm the dollar and weigh on gold; weak jobs, like last month\'s -6K, usually lift gold.'],
[/Average Hourly Earnings/i,'Change in the hourly wages paid by businesses.','Released with the US jobs report.','Faster wage growth adds to inflation fears and usually weighs on gold.'],
[/Unemployment Rate/i,'Share of the labour force that is unemployed and looking for work.','Statistics office, monthly (US: with the jobs report).','For the US, a higher rate than forecast usually lifts gold, as it points to rate cuts.'],
[/Jobless Claims|Unemployment Claims/i,'Number of people filing for unemployment benefits for the first time in the past week.','US Department of Labor, weekly on Thursdays at 1:30 pm UK.','Higher claims than forecast usually lift gold a little; it is a fast but noisy signal of the job market.'],
[/PCE/i,'Change in prices of goods and services bought by consumers; the Fed\'s preferred inflation gauge.','US Bureau of Economic Analysis, monthly.','Hotter than forecast usually weighs on gold, softer usually lifts it.'],
[/PPI/i,'Change in the prices producers receive, an early signal for consumer inflation.','Statistics office, monthly.','For the US, hotter than forecast usually weighs on gold.'],
[/GDP/i,'Change in the value of all goods and services produced, the broadest measure of economic growth.','Statistics office, quarterly with revisions (UK also monthly).','For the US, stronger growth than forecast usually firms the dollar and weighs on gold.'],
[/Retail Sales/i,'Change in the total value of sales at the retail level.','Statistics office, monthly.','For the US, strong sales usually firm the dollar and weigh on gold.'],
[/ISM|PMI/i,'A survey of purchasing managers; above 50 means activity is growing, below 50 means it is shrinking.','ISM or S&P Global, monthly.','For the US, stronger readings usually weigh on gold; the prices-paid part also feeds inflation fears.'],
[/JOLTS/i,'Number of job openings in the US.','US Bureau of Labor Statistics, monthly.','More openings than forecast usually firm the dollar and weigh on gold.'],
[/Consumer Sentiment|Consumer Confidence|Inflation Expectations/i,'Survey of how consumers feel about the economy and where they expect prices to go.','University of Michigan or Conference Board (US), monthly.','For the US, rising inflation expectations usually weigh on gold through rate expectations.'],
[/Interest Rate Decision|Rate Statement|Cash Rate|Overnight Rate|Policy Rate/i,'The central bank\'s main policy interest rate.','The country\'s central bank.','Other central banks move gold mainly through the dollar: a hawkish surprise abroad tends to weaken the dollar a little, which can help gold.'],
[/Trade Balance/i,'Difference between the value of exports and imports.','Statistics office, monthly.','Usually a small mover for gold. China\'s trade data can matter as a sign of demand.'],
[/OPEC/i,'Meetings of oil producers that set output policy.','OPEC.','Moves oil, and through inflation expectations and risk mood, sometimes gold.'],
];
function spec(e){const s=SPEC.find(x=>x[0].test(e.e));return s?{m:s[1],s:s[2],g:s[3]}:null}
document.getElementById('cal').addEventListener('click',ev=>toggleDet(ev.target.closest('tr[data-k]')));
document.getElementById('cal').addEventListener('keydown',ev=>{if(ev.key==='Enter'||ev.key===' '){const r=ev.target.closest('tr[data-k]');if(r){ev.preventDefault();toggleDet(r)}}});
function toggleDet(r){if(!r)return;const n=r.nextElementSibling;if(n&&n.classList.contains('det')){n.remove();r.setAttribute('aria-expanded','false');return}
  const e=D.cal[+r.dataset.k],sp=spec(e),d=new Date(e.t);const IMP={H:'High',M:'Medium',L:'Low'};
  const rows=[['When',fmtD(d)+', '+fmtT(d)+' UK'],['Impact',IMP[e.i]+(e.src==='af'?' (estimated by Claude)':'')]];
  if(sp)rows.push(['Measures',sp.m],['Released by',sp.s],['Why it matters for gold',sp.g]);else rows.push(['Why it matters for gold','A smaller event for gold. It mostly moves '+e.c+'.']);
  if(goldRx(e))rows.push(['Usual gold reaction',goldRx(e)]);
  rows.push(['Actual',e.a||'Not released yet'],['Forecast',e.f||'None published'],['Previous',e.p||'None published']);
  const tr=document.createElement('tr');tr.className='det';tr.innerHTML=`<td colspan="8"><dl>${rows.map(x=>`<dt>${esc(x[0])}</dt><dd>${esc(x[1])}</dd>`).join('')}</dl></td>`;r.after(tr);r.setAttribute('aria-expanded','true')}
const zm=(tz,d)=>{const p=new Intl.DateTimeFormat('en-GB',{timeZone:tz,hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(d);return +p.find(x=>x.type==='hour').value*60+ +p.find(x=>x.type==='minute').value};
const SES=[['Sydney','Australia/Sydney',7,16],['Tokyo','Asia/Tokyo',9,18],['London','Europe/London',8,17],['New York','America/New_York',8,17]];
const hm=m=>String(Math.floor(m/60)%24).padStart(2,'0')+':'+String(m%60).padStart(2,'0');
const dur=m=>m>=60?Math.floor(m/60)+'h '+(m%60)+'m':m+'m';
function renderHours(){const d=new Date(),uk=zm('Europe/London',d),wd=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',weekday:'short'}).format(d);
  const closed=wd==='Sat'||(wd==='Sun'&&uk<22*60)||(wd==='Fri'&&uk>=22*60);
  const S=SES.map(([n,tz,o,c])=>{const off=((zm(tz,d)-uk)%1440+1440)%1440,op=((o*60-off)%1440+1440)%1440,cl=((c*60-off)%1440+1440)%1440;const on=!closed&&(op<cl?uk>=op&&uk<cl:uk>=op||uk<cl);return {n,op,cl,on}});
  const L=S[2],N=S[3],ov=[Math.max(L.op,N.op),Math.min(L.cl,N.cl)];
  const seg=(a,b,c)=>a<b?`<div class="hseg ${c}" style="left:${a/14.4}%;width:${(b-a)/14.4}%"></div>`:`<div class="hseg ${c}" style="left:${a/14.4}%;width:${(1440-a)/14.4}%"></div><div class="hseg ${c}" style="left:0;width:${b/14.4}%"></div>`;
  document.getElementById('hbars').innerHTML=S.map(s=>`<div class="hrow"><b>${s.n} <span style="font-weight:400;color:var(--mut)">${hm(s.op)}–${hm(s.cl)}</span></b><div class="htrack">${seg(s.op,s.cl,s.on?'on':'')}<div class="hnow" style="left:${uk/14.4}%"></div></div></div>`).join('')+`<div class="hrow"><b>Overlap</b><div class="htrack">${ov[0]<ov[1]?seg(ov[0],ov[1],'ov'):''}<div class="hnow" style="left:${uk/14.4}%"></div></div></div><div class="hax"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>`;
  let st;if(closed)st='Markets closed for the weekend. Gold reopens Sunday at about 22:00 UK';else{const open=S.filter(s=>s.on).map(s=>s.n);const nx=S.filter(s=>!s.on).map(s=>({n:s.n,m:((s.op-uk)%1440+1440)%1440})).sort((a,b)=>a.m-b.m)[0];
    st=(open.length?open.join(' and ')+' open':'Quiet hours')+(uk>=ov[0]&&uk<ov[1]?', London and New York overlap: usually the busiest time for gold':'')+(nx?`. ${nx.n} opens in ${dur(nx.m)}`:'')}
  document.getElementById('hstat').textContent='Now '+hm(uk)+' UK. '+st+'.'}
function renderCd(){const e=D.cal.find(x=>new Date(x.t)>new Date()&&x.i==='H'&&calOk(x)),el=document.getElementById('cd');if(!e){el.remove?el.style.display='none':0;return}
  const m=Math.max(0,Math.round((new Date(e.t)-new Date())/6e4)),dd=Math.floor(m/1440),h=Math.floor(m%1440/60),mm=m%60;
  el.innerHTML=`Next high impact: <strong>${esc(e.e)}</strong> (${esc(e.c)})<br><b>${dd?dd+'d ':''}${h}h ${String(mm).padStart(2,'0')}m</b>`}
renderHours();renderCd();setInterval(()=>{renderHours();renderCd()},30000);

// Trade planner
{const $=id=>document.getElementById(id),F=['pcur','pbal','pfx','prisk','pent','pstop','ptp','poz'];let dir='buy';
 try{const s=JSON.parse(localStorage.getItem('gd-plan')||'{}');F.forEach(k=>{if(s[k]!=null)$(k).value=s[k]});if(s.dir)dir=s.dir}catch(e){}
 const v=k=>{const x=parseFloat(String($(k).value).replace(/,/g,''));return isFinite(x)?x:NaN};
 const fm=(x,d=2)=>x.toLocaleString('en-GB',{minimumFractionDigits:d,maximumFractionDigits:d});
 const lv=(G.levels||[]).slice().sort((a,b)=>b.p-a.p);
 const qb=(id,target)=>{$(id).innerHTML=lv.map(l=>`<button type="button" data-p="${+l.p}">${esc(Number(l.p).toLocaleString('en-GB'))}</button>`).join('');$(id).addEventListener('click',e=>{const b=e.target.closest('button');if(b){$(target).value=b.dataset.p;calc()}})};
 qb('qs','pstop');qb('qt','ptp');
 document.querySelectorAll('[data-dir]').forEach(b=>b.addEventListener('click',()=>{dir=b.dataset.dir;calc()}));
 function calc(){
  document.querySelectorAll('[data-dir]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.dir===dir)));
  const gbp=$('pcur').value==='GBP';$('fxl').hidden=!gbp;
  try{const s={dir};F.forEach(k=>s[k]=$(k).value);localStorage.setItem('gd-plan',JSON.stringify(s))}catch(e){}
  const bal=v('pbal'),rk=v('prisk'),en=v('pent'),st=v('pstop'),tp=v('ptp'),oz=v('poz')||100,fx=gbp?v('pfx'):1,cur=gbp?'£':'$';
  let warn='',rows=[];
  if(!(bal>0&&rk>0&&en>0&&st>0)||(gbp&&!(fx>0))){$('olots').textContent='–';$('owarn').textContent='';$('okv').innerHTML='<span>Fill in balance, risk, entry and stop</span><span></span>';return}
  if(dir==='buy'&&st>=en)warn='For a buy, the stop should be below entry.';
  if(dir==='sell'&&st<=en)warn='For a sell, the stop should be above entry.';
  if(tp>0&&((dir==='buy'&&tp<=en)||(dir==='sell'&&tp>=en)))warn=warn||'Take profit is on the wrong side of entry.';
  const dist=Math.abs(en-st),riskAcc=bal*rk/100,riskUsd=riskAcc*fx,ozs=riskUsd/dist,lots=ozs/oz;
  $('olots').textContent=fm(lots,lots<0.1?3:2)+' lots';$('owarn').textContent=warn||(lots<0.01?'That is below the usual 0.01 minimum lot size, so widen your risk or tighten your stop.':rk>2?'That is more than 2% of your account on one trade.':'');
  rows.push(['Money at risk',cur+fm(riskAcc)],['Stop distance','$'+fm(dist)+' per oz'],['Position','≈ '+fm(ozs,1)+' oz'],['Value per $1 move',cur+fm(ozs/fx)]);
  if(tp>0){const gain=Math.abs(tp-en)*ozs/fx;rows.push(['Target distance','$'+fm(Math.abs(tp-en))+' per oz'],['Potential profit',cur+fm(gain)],['Reward to risk','1 : '+fm(gain/riskAcc,2)])}
  $('okv').innerHTML=rows.map(r=>`<span>${esc(r[0])}</span><span>${esc(r[1])}</span>`).join('');
 }
 $('pf').addEventListener('input',calc);$('pf').addEventListener('submit',e=>e.preventDefault());calc();
}

// Phone app: live price every 30 seconds, news and calendar every few minutes
const bar=document.getElementById('livebar');
const say=h=>{bar.innerHTML=h;bar.hidden=false};
const stEl=document.getElementById('appst');const setSt=(on,t)=>{stEl.classList.toggle('on',on);stEl.lastChild.textContent=t};
let heroPrev=0;
{const btn=document.getElementById('thbtn');const lab=()=>btn.setAttribute('aria-label',document.documentElement.dataset.gd==='dark'?'Switch to light theme':'Switch to dark theme');lab();
 btn.onclick=()=>{const t=document.documentElement.dataset.gd==='dark'?'light':'dark';localStorage.setItem('gd-theme',t);document.documentElement.dataset.gd=t;
  document.getElementById('th-dark').media=t==='dark'?'all':'not all';document.getElementById('th-light').media=t==='dark'?'not all':'all';
  document.querySelector('meta[name=theme-color]').content=t==='dark'?'#0b1220':'#ffffff';lab();try{drawCharts()}catch(e){}if(window.gdReloadChart)window.gdReloadChart()}}
function hero(){const px=G.price||{},el=document.getElementById('hpx');if(!(px.price>0))return;
  const p=+px.price;el.textContent=p.toLocaleString('en-GB',{minimumFractionDigits:2,maximumFractionDigits:2});
  if(heroPrev&&p!==heroPrev){el.classList.remove('tick-up','tick-dn');void el.offsetWidth;el.classList.add(p>heroPrev?'tick-up':'tick-dn');setTimeout(()=>el.classList.remove('tick-up','tick-dn'),1200)}heroPrev=p;
  const up=+px.chg>=0,c=document.getElementById('hchg');c.className='chg '+(up?'up':'dn');c.textContent=(up?'▲ +':'▼ ')+px.chg+' ('+(up?'+':'')+px.pct+'%) today';
  document.getElementById('hbias').textContent=lastG.bias||'';
  document.getElementById('hnote').textContent=px.live?'Indicative mid price from '+px.src+', '+new Date(px.at).toLocaleTimeString('en-GB',{timeZone:TZ})+' UK. Not a dealing quote.':'Price at the last refresh, '+new Date(px.at).toLocaleTimeString('en-GB',{timeZone:TZ,hour:'2-digit',minute:'2-digit'})+' UK.'}
hero();
// bottom tabs: highlight the section in view
{const tabs=[...document.querySelectorAll('.tabbar a')];const io=new IntersectionObserver(es=>{for(const e of es)if(e.isIntersecting){tabs.forEach(t=>t.classList.toggle('on',t.getAttribute('href')==='#'+e.target.id))}},{rootMargin:'-45% 0px -50% 0px'});
 tabs.forEach(t=>{const sec=document.querySelector(t.getAttribute('href'));if(sec)io.observe(sec)})}
let base={...(G.price||{})},lastPx=0,lastData=0,lastGold=G.refreshed||G.asof||'';
async function tickPrice(){
  try{const r=await fetch('https://xaus.com/api/v1/spot?compact=1',{cache:'no-store'});if(!r.ok)throw new Error('price '+r.status);
    const j=await r.json();const p=+(j.spot_usd_oz??(j.xau&&j.xau.price));if(!(p>0&&p<100000))throw new Error('no price');
    const dayChg=base.price?(+base.chg||0)+(p-base.price):0,ref=p-dayChg;
    G.price={price:+p.toFixed(2),chg:dayChg.toFixed(2),pct:(ref?dayChg/ref*100:0).toFixed(2),src:'xaus.com',at:new Date().toISOString(),live:true};
    now=new Date();renderGold(lastG);hero();try{levelsMap()}catch(e){}setSt(true,'Live');lastPx=Date.now();
    say(`<span><span class="dot"></span>Live. Price every 30 seconds, news every few minutes. Last price ${esc(new Date().toLocaleTimeString('en-GB',{timeZone:TZ}))} UK.</span>`)}
  catch(e){setSt(false,'Offline');say(`<span>Live price paused (no connection?). Retrying shortly.</span>`)}}
async function tickData(){
  try{const r=await fetch('data/data.json?t='+Date.now(),{cache:'no-store'});if(r.ok){const nd=await r.json();
      const have=new Set(D.news.map(n=>n.u));let added=0;
      for(const n of nd.news||[]){if(!n||typeof n.t!=='string'||!/^https:\/\//.test(n.u||'')){continue}
        const old=D.news.find(x=>x.u===n.u);if(old){if(n.tl)old.tl=n.tl;continue}
        const c=classify({s:String(n.s),t:n.t,u:n.u,p:String(n.p),tl:n.tl,fresh:have.size>0});if(c.rel){D.news.push(c);have.add(n.u);added++}}
      D.news.sort((a,b)=>b.p.localeCompare(a.p));D.news=D.news.slice(0,150);
      if(Array.isArray(nd.cal)&&nd.cal.length)D.cal=nd.cal;
      now=new Date();render();drawCharts();lastData=Date.now()}}catch(e){}
  try{const r=await fetch('data/gold.json?t='+Date.now(),{cache:'no-store'});if(r.ok){const g=await r.json();const k=g.refreshed||g.asof||'';
      if(k&&k!==lastGold){lastGold=k;const keep=G.price&&G.price.live?G.price:null;Object.assign(G,g);base={...(g.price||{})};if(keep)G.price=keep;renderGold(G);hero();drawCharts();
        document.getElementById('agoT')&&(document.getElementById('agoT').textContent=agoEl())}}}catch(e){}}
const loop=()=>{if(document.hidden)return;tickPrice();if(Date.now()-lastData>180000)tickData()};
setInterval(loop,30000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden){tickPrice();tickData()}});
tickPrice();lastData=Date.now();
if('serviceWorker' in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});

// ---- Charts ----
// 1) Interactive price chart (TradingView widget), placed under the price card
{const box=document.createElement('section');box.className='band chartband';box.id='chart';
 box.innerHTML='<div class="panel"><div class="row"><h2>XAU/USD chart</h2><div class="seg" id="tvint" role="group" aria-label="Timeframe"><button type="button" class="chip" data-v="5">5m</button><button type="button" class="chip" data-v="15" aria-pressed="true">15m</button><button type="button" class="chip" data-v="60">1h</button><button type="button" class="chip" data-v="240">4h</button><button type="button" class="chip" data-v="D">1D</button></div></div><div id="tvwrap" class="tvwrap"><p class="sub">Loading chart…</p></div><p class="sub tvsrc">Chart by <a href="https://www.tradingview.com/symbols/XAUUSD/" target="_blank" rel="noopener">TradingView</a>, OANDA XAU/USD feed. Key levels from the outlook are listed below.</p></div>';
 document.querySelector('main').prepend(box);
 const load=iv=>{const w=document.getElementById('tvwrap');w.innerHTML='<div class="tradingview-widget-container" style="height:100%;width:100%"><div class="tradingview-widget-container__widget" style="height:100%;width:100%"></div></div>';
  const s=document.createElement('script');s.src='https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js';s.async=true;
  s.textContent=JSON.stringify({autosize:true,symbol:'OANDA:XAUUSD',interval:iv,timezone:'Europe/London',theme:(document.documentElement.dataset.gd||'light'),style:'1',locale:'en',backgroundColor:getComputedStyle(document.documentElement).getPropertyValue('--k-0f182b').trim()||'#ffffff',gridColor:document.documentElement.dataset.gd==='dark'?'rgba(139,155,182,0.08)':'rgba(15,23,42,0.06)',hide_side_toolbar:true,hide_top_toolbar:true,allow_symbol_change:false,save_image:false,calendar:false,support_host:'https://www.tradingview.com'});
  w.firstChild.appendChild(s)};
 let iv=localStorage.getItem('gd-iv')||'15';
 document.querySelectorAll('#tvint .chip').forEach(b=>{b.setAttribute('aria-pressed',String(b.dataset.v===iv));b.onclick=()=>{iv=b.dataset.v;localStorage.setItem('gd-iv',iv);document.querySelectorAll('#tvint .chip').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));load(iv)}});
 load(iv);window.gdReloadChart=()=>load(iv);
 const tb=document.querySelector('.tabbar');if(tb&&!tb.querySelector('a[href="#chart"]')){const a=document.createElement('a');a.href='#chart';a.innerHTML='<svg viewBox="0 0 24 24"><path d="M7 4v16M17 4v16"/><rect x="5" y="8" width="4" height="7" rx="1"/><rect x="15" y="6" width="4" height="9" rx="1"/></svg>Chart';tb.insertBefore(a,tb.children[1]);tb.style.gridTemplateColumns='repeat(5,1fr)'}
}

// 2) Key levels map: levels on one price axis, with today's price marked
const NS='http://www.w3.org/2000/svg';
function svgEl(t,a,txt){const e=document.createElementNS(NS,t);for(const k in a){if((k==='fill'||k==='stroke')&&String(a[k]).startsWith('var('))e.style[k]=a[k];else e.setAttribute(k,a[k])}if(txt!=null)e.textContent=txt;return e}
function levelsMap(){let host=document.getElementById('lvmap');
  if(!host){host=document.createElement('div');host.id='lvmap';host.className='lvmap';const lad=document.getElementById('glevels');lad.parentNode.insertBefore(host,lad)}
  const L=(lastG.levels||[]).filter(l=>+l.p>0);const px=G.price&&+G.price.price;if(!L.length){host.hidden=true;return}
  const ps=L.map(l=>+l.p).concat(px?[px]:[]);let lo=Math.min(...ps),hi=Math.max(...ps);const pad=(hi-lo)*.06||10;lo-=pad;hi+=pad;
  const W=340,H=Math.max(260,L.length*30),y=p=>12+(hi-p)/(hi-lo)*(H-24);
  const s=svgEl('svg',{viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':'Key levels on a price scale with the current price marked'});
  const col={R:'var(--k-f0475a)',S:'var(--k-22c55e)',P:'var(--k-f5a524)'},name={R:'Resistance',S:'Support',P:'Pivot'};
  let lastY=-99;
  for(const l of L.slice().sort((a,b)=>b.p-a.p)){const yy=y(+l.p),g=svgEl('g',{class:'lvl'});
    g.appendChild(svgEl('title',{},`${Number(l.p).toLocaleString('en-GB')} ${name[l.k]||''}: ${l.d||''}`));
    g.appendChild(svgEl('rect',{x:0,y:yy-11,width:W,height:22,fill:'transparent'}));
    g.appendChild(svgEl('line',{x1:86,x2:W-8,y1:yy,y2:yy,stroke:col[l.k]||'var(--k-5b6b86)','stroke-width':2,'stroke-linecap':'round','stroke-dasharray':l.k==='P'?'6 5':''}));
    if(Math.abs(yy-lastY)>=13){g.appendChild(svgEl('text',{x:78,y:yy+4,'text-anchor':'end',class:'lt'},Number(l.p).toLocaleString('en-GB')));lastY=yy}
    s.appendChild(g)}
  if(px){const yy=y(px);const g=svgEl('g',{});g.appendChild(svgEl('title',{},'Price now '+px.toLocaleString('en-GB',{minimumFractionDigits:2})));
    g.appendChild(svgEl('line',{x1:86,x2:W-8,y1:yy,y2:yy,stroke:'var(--k-f5c451)','stroke-width':2}));
    g.appendChild(svgEl('rect',{x:W-118,y:yy-13,width:110,height:26,rx:13,fill:'var(--k-f5c451)'}));
    g.appendChild(svgEl('text',{x:W-63,y:yy+5,'text-anchor':'middle',class:'pt'},px.toLocaleString('en-GB',{minimumFractionDigits:2})));s.appendChild(g)}
  host.replaceChildren(s);host.hidden=false;
  if(!host.nextSibling||!host.nextSibling.classList||!host.nextSibling.classList.contains('lvkey')){const k=document.createElement('div');k.className='lvkey';k.innerHTML='<span><i style="background:var(--k-f0475a)"></i>Resistance</span><span><i style="background:var(--k-f5a524)"></i>Pivot</span><span><i style="background:var(--k-22c55e)"></i>Support</span><span><i style="background:var(--k-f5c451)"></i>Price now</span>';host.after(k)}}

// 3) This week's gold-moving US events by day and impact
function weekRisk(){let host=document.getElementById('wkrisk');
  if(!host){host=document.createElement('div');host.id='wkrisk';host.className='wkrisk';const nx=document.getElementById('next');nx.parentNode.insertBefore(host,nx)}
  const days=new Map();const start=startToday();
  for(const e of D.cal){if(!calOk(e)||e.i==='L')continue;const d=new Date(e.t);if(d<start)continue;const k=fmtD(d);if(!days.has(k))days.set(k,{H:0,M:0,ev:[]});const o=days.get(k);o[e.i]++;o.ev.push(fmtT(d)+' '+e.c+' '+e.e)}
  const A=[...days.entries()].slice(0,6);if(!A.length){host.hidden=true;return}
  const mx=Math.max(...A.map(([,o])=>o.H+o.M),1),W=340,BH=120,bw=Math.min(40,(W-20)/A.length-14);
  const s=svgEl('svg',{viewBox:`0 0 ${W} ${BH+34}`,role:'img','aria-label':'High and medium impact events per day'});
  s.appendChild(svgEl('line',{x1:0,x2:W,y1:BH,y2:BH,stroke:'var(--k-22314d)','stroke-width':1}));
  A.forEach(([k,o],i)=>{const cx=10+(i+.5)*((W-20)/A.length),x=cx-bw/2,g=svgEl('g',{class:'wk'});
    g.appendChild(svgEl('title',{},`${k}: ${o.H} high, ${o.M} medium impact\n`+o.ev.slice(0,8).join('\n')));
    g.appendChild(svgEl('rect',{x:x-6,y:0,width:bw+12,height:BH+34,fill:'transparent'}));
    const hH=o.H/mx*(BH-18),hM=o.M/mx*(BH-18);
    if(hH>0)g.appendChild(svgEl('rect',{x,y:BH-hH,width:bw,height:Math.max(hH,3),rx:4,fill:'var(--k-f0475a)'}));
    if(hM>0)g.appendChild(svgEl('rect',{x,y:BH-hH-hM-(hH>0?2:0),width:bw,height:Math.max(hM,3),rx:4,fill:'var(--k-f5a524)'}));
    g.appendChild(svgEl('text',{x:cx,y:BH-hH-hM-8-(hH>0&&hM>0?2:0),'text-anchor':'middle',class:'vt'},String(o.H+o.M)));
    g.appendChild(svgEl('text',{x:cx,y:BH+20,'text-anchor':'middle',class:'dt'},k.split(' ')[0]));s.appendChild(g)});
  const cap=document.createElement('p');cap.className='sub';cap.style.margin='0 0 8px';cap.textContent='Big gold-moving events per day';host.replaceChildren(cap,s);const k=document.createElement('div');k.className='lvkey';k.innerHTML='<span><i style="background:var(--k-f0475a)"></i>High impact</span><span><i style="background:var(--k-f5a524)"></i>Medium impact</span><span class="sub">Tap a bar for the events</span>';host.appendChild(k);host.hidden=false;
  host.querySelectorAll('g.wk').forEach(g=>g.addEventListener('click',()=>{const t=g.querySelector('title').textContent;let tip=host.querySelector('.tip');if(!tip){tip=document.createElement('div');tip.className='tip';host.appendChild(tip)}tip.textContent=t}))}

// 4) Headline sentiment as a single stacked bar with counts (replaces the plain tilt text)
function sentiment(){const b=D.news.filter(n=>n.tl==='B').length,r=D.news.filter(n=>n.tl==='R').length,n=D.news.length-b-r,t=Math.max(1,b+r+n);
  const box=document.getElementById('tiltbox');if(!box)return;
  box.innerHTML=`<div class="senth"><strong>Headline sentiment for gold</strong><a href="#headlines">See headlines</a></div><div class="sbar" role="img" aria-label="${b} bullish, ${r} bearish, ${n} neutral headlines"><span style="flex:${b} 1 0;background:var(--k-22c55e)" title="${b} bullish"></span><span style="flex:${n} 1 0;background:var(--k-3a4a66)" title="${n} neutral"></span><span style="flex:${r} 1 0;background:var(--k-f0475a)" title="${r} bearish"></span></div><div class="lvkey"><span><i style="background:var(--k-22c55e)"></i>Bullish ${b}</span><span><i style="background:var(--k-3a4a66)"></i>Neutral ${n}</span><span><i style="background:var(--k-f0475a)"></i>Bearish ${r}</span><span class="sub">${Math.round(b/t*100)}% bullish</span></div>`}

const drawCharts=()=>{try{levelsMap()}catch(e){console.error(e)}try{weekRisk()}catch(e){console.error(e)}try{sentiment()}catch(e){console.error(e)}};
drawCharts();

}
