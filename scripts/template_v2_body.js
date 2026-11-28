/* ---------- v2 report body (helpers come from template.html) ---------- */
const HS = ['250','500','750'], HL = ['1 year','2 years','3 years'];
const CALC_ALL = 'calc YF, TWSE, WG';
const cnt = x => x && x.n ? `${Math.round(x.win*x.n)} of ${x.n}` : 'n/a';
const V1 = DATA.v1_events, F = DATA.focus, G = DATA.guard, L0 = M.latest;

function verdictTag(tier, h){
  const a = st[tier][h], b = base[h];
  if (!a || !a.n) return tag('neutral','NO COMPLETE SIGNALS');
  const win = a.win > b.win, med = a.median > b.median;
  if (a.n < 10) {
    if (win && med) return tag('neutral',`AHEAD, ONLY ${a.n} CASES`);
    if (!win && !med) return tag('bad',`BEHIND, ONLY ${a.n} CASES`);
    return tag('neutral',`MIXED, ONLY ${a.n} CASES`);
  }
  if (win && med) return tag('good','BEATS BASELINE');
  if (!win && !med) return tag('bad','TRAILS BASELINE');
  return tag('neutral','MIXED VS BASELINE');
}
const T2 = st.tier2['250'], B1 = base['250'];

const header = `
<header class="flex items-start justify-between border-b border-line pb-4">
  <div>
    <h1 class="text-4xl font-bold">0050 Dip-Buying v2: Revised Buy Signals Compared With v1</h1>
    <p class="term mt-1">0050 = an exchange-traded fund that tracks 50 of the largest companies listed in Taiwan.</p>
    <p class="term">Event study = we mark each day a buy signal fired, then measure what the fund did over the next 1, 2 and 3 years. No selling rule or money management is simulated.</p>
    <p class="term">In-sample = the v2 rules were written after seeing how v1 performed on this same data, so v2's results are not an independent test.</p>
  </div>
  <div class="text-right text-sm shrink-0 ml-8">
    <div>Period studied: <b>${M.study_first}</b>${src('YF')} to <b>${M.price_last}</b>${src('YF')}</div>
    <div class="mt-1">${M.study_days.toLocaleString('en-US')} trading days${src(CALC_Y)}</div>
    <div class="mt-2">${tag('bad','IN-SAMPLE')} ${TAG_ASSUME} <span class="text-faint">= estimated or chosen by us</span></div>
    <button onclick="window.print()" class="no-print mt-3 text-sm border border-line rounded px-3 py-1 hover:bg-panel">Print / Save as PDF</button>
  </div>
</header>
<p class="term mt-3">Source tags beside numbers: [YF] Yahoo Finance · [TWSE] Taiwan Stock Exchange · [WG] WantGoo · [MDJ] MoneyDJ · [calc …] our arithmetic on that source · [est TWSE] our estimate built from TWSE data.</p>`;

const kpis = `
<div class="grid grid-cols-6 gap-4 mt-4">
  ${kpi('Tier 1 buy signals', ev.tier1.length, CALC_Y, `v1: ${V1.tier1.length}${src(CALC_Y)} ${tag('neutral','RULE UNCHANGED')}`, 'Tier 1 = a mild dip: 0050 is at least 8% below its 240-day average price. Only the first day counts; repeats within 250 trading days are ignored.')}
  ${kpi('Tier 2 buy signals', ev.tier2.length, CALC_ALL, `v1: ${V1.tier2.length}${src(CALC_ALL)} ${tag('neutral','SMALL SAMPLE')}`, 'Tier 2 = 10%+ below the 240-day average, plus either margin stress (investors who borrowed to buy) or a cheap P/B (price versus company net assets) against its last 3 years.')}
  ${kpi('Tier 3 buy signals', ev.tier3.length, CALC_ALL, `v1: ${V1.tier3.length}${src(CALC_ALL)} ${tag('neutral','SMALL SAMPLE')}`, 'Tier 3 = the margin ratio (stock value divided by borrowed money) is under 135%. It is the only Tier 3 test.')}
  ${kpi('Tier 2: up after 1 year', cnt(T2), CALC_Y, `Baseline: ${plainPct(B1.win)}${src(CALC_Y)} ${verdictTag('tier2','250')}`, 'Baseline = the same measurement if you had bought on every trading day. A signal only adds value if it beats this.')}
  ${kpi('Tier 2: typical 1-year return', `<span class="${col(T2.median)}">${fmtPct(T2.median)}</span>`, CALC_Y, `Baseline: <span class="${col(B1.median)}">${fmtPct(B1.median)}</span>${src(CALC_Y)}`, 'Typical = the median: half of the results were higher and half lower. Returns include dividends.')}
  ${kpi('Tier 2: worst fall within 1 year', `<span class="neg">${fmtPct(T2.mae_worst)}</span>`, CALC_Y, `Baseline worst: <span class="neg">${fmtPct(B1.mae_worst)}</span>${src(CALC_Y)}`, 'Worst fall = MAE, or Maximum Adverse Excursion: the deepest paper loss from the buy price during that year.')}
</div>`;

const dated = (list, shape, fill, r) => list.map(e => {
  const i = DATA.chart.dates.findIndex(d => d >= e.date);
  return { t: toT(e.date), y: DATA.chart.tr[i < 0 ? DATA.chart.tr.length-1 : i], shape, fill, r, title: e.date };
});
const pricePanel = panel('0050 growth and every v2 buy signal', 'The fund\'s value including dividends, with a marker on each date a v2 signal fired.', `
  <div class="text-sm flex gap-6 mb-2 text-faint"><span>● Tier 1</span><span>◆ Tier 2</span><span>▲ Tier 3</span></div>
  ${timeChart({ w:1180, h:420, series:[{pts:DATA.chart.dates.map((d,i)=>[toT(d),DATA.chart.tr[i]]),color:'#8FA9B4',width:2}], label:'0050 total return with v2 signals',
    markers:[...dated(ev.tier1,'circle','#8FA9B4',5),...dated(ev.tier2,'diamond','#FFFFFF',6),...dated(ev.tier3,'triangle','#E6EDF0',7)], fmt:v=>v })}
  <p class="term mt-1">Value = NT$ per unit after adding back dividends and adjusting for the 2025 split. Source for every value on this chart: [calc YF, TWSE dividends]. Vertical axis starts at 0.</p>
`, 'col-span-8');

const onOff = v => tag(v ? 'bad' : 'neutral', v ? 'ACTIVE' : 'OFF');
const latest = panel(`Latest readings, ${L0.date}`, 'Where each measurement stood on the last trading day in the data.', `
  <table class="data">
    <tr><td>Gap to 240-day average</td><td>${signed(L0.bias,CALC_Y)}</td></tr>
    <tr><td>Market P/B ${A()}</td><td>${L0.pb.toFixed(2)}${src('est TWSE')}</td></tr>
    <tr><td>Rolling 3-year P/B rank ${A()}</td><td>${plainPct(L0.pb_rank3)}${src('calc TWSE')}</td></tr>
    <tr><td>Rolling 3-year P/B Z-Score ${A()}</td><td>${L0.pb_z3.toFixed(2)}${src('calc TWSE')}</td></tr>
    <tr><td>Market margin ratio</td><td>${L0.mr.toFixed(1)}%${src('WG')}</td></tr>
    <tr><td>Foreign net short rank (reading only) ${A()}</td><td>${plainPct(L0.short_rank)}${src('calc MDJ')}</td></tr>
    <tr><td>Foreign net short contracts</td><td>${Math.round(L0.net_short).toLocaleString('en-US')}${src('MDJ')}</td></tr>
    <tr><td>Index change from 20-day high</td><td>${signed(L0.drop20,'calc YF')}</td></tr>
  </table>
  <p class="term mt-2">Net short = futures contracts betting on a fall minus those betting on a rise. Rank = the share of the last 756 trading days at or below today's value. Z-Score = how many standard deviations today's P/B sits from its 3-year average; negative means below average.</p>
  <div class="mt-3 text-sm flex items-center gap-3 flex-wrap">Tier 1 ${onOff(L0.tier1)} Tier 2 ${onOff(L0.tier2)} Tier 3 ${onOff(L0.tier3)}<span class="src">[calc YF, TWSE, WG, MDJ]</span></div>
  <p class="term mt-2">ACTIVE = the rule is met today. It would still be ignored if a signal of that tier fired in the last 250 trading days.</p>
`, 'col-span-4');

const routeOf = e => e.margin_on && e.cheap ? 'MARGIN + CHEAP' : e.margin_on ? 'MARGIN ROUTE' : 'CHEAP P/B ROUTE';
const dateList = list => list.length ? list.map(e => `${e.date}${src('YF')}`).join('<br>') : '<span class="text-faint">none</span>';
const focusRows = Object.entries(F).map(([name,f]) => {
  const v1Dates = f.events.v1_tier2, v2Dates = f.events.tier2, e = ev.tier2.find(x => x.date === v2Dates[0]);
  const near = f.tier2_trading_days_before_low != null && Math.abs(f.tier2_trading_days_before_low) <= 10;
  return `<tr><td>${name}</td>
    <td>${f.low_date}${src('calc YF')}</td><td>${signed(f.min_bias,CALC_Y)}</td>
    <td>${v1Dates.length ? v1Dates[0]+src(CALC_ALL) : tag('bad','NO SIGNAL')}</td>
    <td>${v2Dates.length ? v2Dates[0]+src(CALC_ALL) : tag('bad','NO SIGNAL')}</td>
    <td>${e ? tag('neutral',routeOf(e)) : 'n/a'}</td>
    <td>${f.tier2_trading_days_before_low != null ? f.tier2_trading_days_before_low+src(CALC_Y) : 'n/a'}</td>
    <td>${f.tier2_buy_to_low != null ? signed(f.tier2_buy_to_low,CALC_Y) : 'n/a'}</td>
    <td>${f.tier2_ignored_later_days != null ? f.tier2_ignored_later_days+src(CALC_ALL) : 'n/a'}</td>
    <td>${f.first_cheap_gate ? f.first_cheap_gate+src(CALC_ALL) : 'never'}</td>
    <td>${!e ? tag('bad','MISSED') : near ? tag('good','NEAR THE LOW') : tag('bad','EARLY, FELL FURTHER')}</td></tr>`;
}).join('');
const f22 = F['2022 bear market'], e22 = ev.tier2.find(x => x.date === f22.events.tier2[0]);
const compare = panel('v1 versus v2', 'What changed in the rules, which signals changed, and whether v2 caught the 2018 and 2022 sell-offs.', `
  <div class="grid grid-cols-2 gap-8">
    <div><h3 class="font-semibold mb-2">Rule changes</h3>
    <table class="data">
      <tr><th>Item</th><th style="text-align:left">v1</th><th style="text-align:left">v2</th></tr>
      <tr><td>Cheap P/B</td><td style="text-align:left;white-space:normal">P/B under 1.6, or rank 25% or less over up to 10 years</td><td style="text-align:left;white-space:normal">Rolling 3-year rank 25% or less, or Z-Score −1.2 or lower</td></tr>
      <tr><td>Tier 1</td><td style="text-align:left;white-space:normal">Gap −8% or lower</td><td style="text-align:left;white-space:normal">Unchanged</td></tr>
      <tr><td>Tier 2</td><td style="text-align:left;white-space:normal">Gap −10% or lower AND cheap AND margin alarm</td><td style="text-align:left;white-space:normal">Gap −10% or lower AND (margin alarm OR cheap)</td></tr>
      <tr><td>Tier 3</td><td style="text-align:left;white-space:normal">v1 Tier 2 plus foreign rank 85%+, or margin ratio under 133%</td><td style="text-align:left;white-space:normal">Margin ratio under 135%. Foreign futures are no longer part of any rule</td></tr>
    </table></div>
    <div><h3 class="font-semibold mb-2">Signal dates</h3>
    <table class="data">
      <tr><th>Tier</th><th>v1 signals</th><th>v2 signals</th></tr>
      <tr><td>Tier 1</td><td>${dateList(V1.tier1)}</td><td>${dateList(ev.tier1)}</td></tr>
      <tr><td>Tier 2</td><td>${dateList(V1.tier2)}</td><td>${dateList(ev.tier2)}</td></tr>
      <tr><td>Tier 3</td><td>${dateList(V1.tier3)}</td><td>${dateList(ev.tier3)}</td></tr>
    </table></div>
  </div>
  <h3 class="font-semibold mt-6 mb-2">Did Tier 2 catch the 2018 and 2022 sell-offs?</h3>
  <table class="data">
    <tr><th>Episode</th><th>Lowest price date</th><th>Largest gap to average</th><th>v1 Tier 2</th><th>v2 Tier 2</th><th>What fired v2</th><th>Trading days before low</th><th>Buy price to low</th><th>Later days ignored</th><th>First cheap-P/B day with gap −10%</th><th>Result</th></tr>
    ${focusRows}
  </table>
  <p class="text-sm mt-3">The 2022 signal came from the margin alarm, not the new P/B rule. The 3-year rank was ${plainPct(e22.pb_rank3)}${src('calc TWSE')} on that day, so the 250-day gap then blocked the later days nearer the ${f22.low_date}${src('calc YF')} low.</p>
`, 'col-span-12', tag('neutral','V2 RULES SET AFTER SEEING V1'));

function resultRows(tier, label){
  return HS.map((h,i) => { const a=st[tier][h], s=strict[tier][h], b=base[h]; const ok=a&&a.n; return `<tr><td>${i===0?label:''}</td><td>${HL[i]}</td>
    <td>${a.n}${src(CALC_Y)}</td><td>${ok?cnt(a)+src(CALC_Y):'n/a'}</td><td>${plainPct(b.win)}${src(CALC_Y)}</td>
    <td>${ok?signed(a.median,CALC_Y):'n/a'}</td><td>${signed(b.median,CALC_Y)}</td>
    <td>${ok?signed(a.mean,CALC_Y):'n/a'}</td><td>${signed(b.mean,CALC_Y)}</td>
    <td>${ok?signed(a.worst,CALC_Y):'n/a'}</td><td>${ok?signed(a.mae_mean,CALC_Y):'n/a'}</td><td>${ok?signed(a.mae_worst,CALC_Y):'n/a'}</td>
    <td>${s.n}${src(CALC_Y)}</td><td>${s.n?signed(s.median,CALC_Y):'n/a'}</td><td>${verdictTag(tier,h)}</td></tr>`; }).join('');
}
const results = panel('Results by tier and holding period', 'How each v2 tier performed after 1, 2 and 3 years compared with buying on any day.', `
  <table class="data">
    <tr><th>Tier</th><th style="text-align:left">Hold</th><th>Signals</th><th>Up</th><th>Baseline up %</th><th>Median</th><th>Baseline median</th><th>Average</th><th>Baseline average</th><th>Worst result</th><th>Avg worst fall</th><th>Deepest fall</th><th>Non-overlap signals</th><th>Non-overlap median</th><th>Verdict</th></tr>
    ${resultRows('tier1','Tier 1')}${resultRows('tier2','Tier 2')}${resultRows('tier3','Tier 3')}
  </table>
  <p class="term mt-2">Non-overlap = signals must be at least as far apart as the holding period, so no two results share the same stretch of the market. The 1-year rows show the worst fall within one year. Baseline overlaps itself and is a reference level only.</p>
`);

const ret = (e,h) => e[`ret${h}`]==null ? '<span class="text-faint">not yet</span>' : signed(e[`ret${h}`],CALC_Y);
function caseTable(list, kind){
  return `<table class="data">
    <tr><th>Signal date</th><th>Buy date</th><th>P/B</th><th>3-yr rank</th><th>Z-Score</th><th>Gap</th><th>Margin ratio</th><th>Foreign rank</th>${kind?'<th>How it fired</th>':''}<th>1 year</th><th>2 years</th><th>3 years</th><th>Worst fall, 1 yr</th><th>Deepest, 3 yrs</th><th>Days to low</th><th>Days to break even</th></tr>
    ${list.map(e => `<tr><td>${e.date}${src('YF')}</td><td>${e.entry_date}${src('YF')}</td>
      <td>${e.pb.toFixed(2)}${src('est TWSE')}${A()}</td><td>${e.pb_rank3==null?'n/a':plainPct(e.pb_rank3)+src('calc TWSE')}</td><td>${e.pb_z3==null?'n/a':e.pb_z3.toFixed(2)+src('calc TWSE')}</td>
      <td>${signed(e.bias,CALC_Y)}</td><td>${e.mr==null?'n/a':e.mr.toFixed(1)+'%'+(e.mr_source==='WantGoo'?src('WG'):src('est TWSE')+A())}</td>
      <td>${e.short_rank==null?'no data':plainPct(e.short_rank)+src('calc MDJ')}</td>
      ${kind==='t2'?`<td>${tag('neutral',routeOf(e))}</td>`:''}${kind==='t3'?`<td>${tag('neutral','UNDER 135%')}</td>`:''}
      <td>${ret(e,250)}</td><td>${ret(e,500)}</td><td>${ret(e,750)}</td><td>${e.mae250==null?'not yet':signed(e.mae250,CALC_Y)}</td><td>${signed(e.trough,CALC_Y)}</td><td>${e.trough_days}${src(CALC_Y)}</td><td>${e.recover_days==null?'not yet':e.recover_days===0?'never below':e.recover_days+src(CALC_Y)}</td></tr>`).join('')}
  </table>`;
}
const t2Chart = barChart({ w:1820, h:310, categories:ev.tier2.map(e=>e.date), label:'Tier 2 one-year return and worst fall',
  groups:[{name:'1-year return',values:ev.tier2.map(e=>e.ret250==null?null:+(e.ret250*100).toFixed(1)),colorBySign:true},{name:'Worst fall in 1 year',values:ev.tier2.map(e=>e.mae250==null?null:+(e.mae250*100).toFixed(1)),colorBySign:true}],
  hlines:[{y:+(B1.median*100).toFixed(1),color:'#8FA9B4',label:`Baseline median ${(B1.median*100).toFixed(1)}%`}], fmt:v=>`${v}%` });
const cases = panel('Every signal, case by case', 'Each v2 signal one by one: how far the fund fell afterwards, and how long it took to recover.', `
  <h3 class="font-semibold mb-1">Tier 2: 1-year return (left bar) and worst fall in that year (right bar)</h3>${t2Chart}
  <p class="term mt-1">Source for every value on this chart: [calc YF]. The vertical axis includes 0 and also shows negative values.</p>
  <h3 class="font-semibold mt-5 mb-2">Tier 1 ${tag('neutral','SMALL SAMPLE')}</h3>${caseTable(ev.tier1,'')}
`) + panel('Tier 2 and Tier 3 signals', 'The same case-by-case detail for the two stricter tiers, including which rule fired each signal.', `
  <h3 class="font-semibold mb-2">Tier 2 ${tag('neutral','SMALL SAMPLE')}</h3>${caseTable(ev.tier2,'t2')}
  <h3 class="font-semibold mt-5 mb-2">Tier 3 ${tag('neutral','SMALL SAMPLE')}</h3>${caseTable(ev.tier3,'t3')}
  <p class="term mt-2">Break even = the first close back at or above the buy price after the lowest point. "Not yet" means the data ends before it happened.</p>
`);

const seriesPts = k => DATA.chart.dates.map((d,i)=>[toT(d),DATA.chart[k][i]]);
const mrChart = (()=>{ const w=880,h=250,L=70,R=24,T=16,B=34; const ax=axis(0,Math.max(...DATA.chart.mr.map(p=>p[1])),5); const pts=DATA.chart.mr.map(p=>toT(p[0])); const a=Math.min(...pts),b=Math.max(...pts); const X=t=>L+(t-a)/(b-a)*(w-L-R),Y=v=>T+(ax.hi-v)/(ax.hi-ax.lo)*(h-T-B);
  let g=''; ax.ticks.forEach(v=>{g+=`<line x1="${L}" x2="${w-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="#1E3A45"/><text x="${L-8}" y="${Y(v)+4}" text-anchor="end" fill="#8FA9B4" font-size="12">${v}%</text>`;});
  for(let y=new Date(a).getUTCFullYear()+1;y<=new Date(b).getUTCFullYear();y+=2){g+=`<text x="${X(Date.UTC(y,0,1))}" y="${h-B+18}" text-anchor="middle" fill="#8FA9B4" font-size="12">${y}</text>`;}
  [[140,'#8FA9B4','140% alarm'],[135,'#F2643C','135% alarm']].forEach(([v,c,l],i)=>{g+=`<line x1="${L}" x2="${w-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${c}" stroke-dasharray="6 5"/><text x="${w-R-4}" y="${Y(v)+(i?15:-5)}" text-anchor="end" fill="${c}" font-size="12">${l}</text>`;});
  DATA.chart.mr.filter(p=>p[2]).forEach(p=>{g+=`<circle cx="${X(toT(p[0]))}" cy="${Y(p[1])}" r="2.4" fill="#F2B03C"/>`;}); let d=''; DATA.chart.mr.filter(p=>!p[2]).forEach((p,i)=>{d+=(i?'L':'M')+X(toT(p[0])).toFixed(1)+' '+Y(p[1]).toFixed(1)+' ';}); g+=`<path d="${d}" fill="none" stroke="#E6EDF0" stroke-width="1.5"/>`;
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" role="img" aria-label="margin ratio history">${g}</svg>`; })();
const indicators = panel('The alarm signals over time', 'The history of each measurement used to decide whether a v2 signal fired.', `
  <div class="grid grid-cols-2 gap-6">
    <div><h3 class="font-semibold">Gap to 240-day average</h3>${timeChart({w:880,h:250,series:[{pts:seriesPts('bias'),color:'#E6EDF0',width:1.5}],hlines:[{y:-8,color:'#8FA9B4',label:'Tier 1: -8%',left:true},{y:-10,color:'#F2643C',label:'Tier 2: -10%',below:true}],fmt:v=>v+'%',yearStep:2,label:'gap to average'})}<p class="term">Every value: [calc YF]. The axis includes 0 and also shows negative values.</p></div>
    <div><h3 class="font-semibold">Rolling 3-year P/B rank ${A()}</h3>${timeChart({w:880,h:250,series:[{pts:seriesPts('pb_rank3'),color:'#E6EDF0',width:1.5}],hlines:[{y:25,color:'#F2B03C',label:'Cheap: 25% or less'}],fmt:v=>v+'%',yMax:100,yearStep:2,label:'3-year P/B rank'})}<p class="term">Every value: [calc TWSE]. Vertical axis starts at 0.</p></div>
    <div><h3 class="font-semibold">Market P/B ${A()}</h3>${timeChart({w:880,h:250,series:[{pts:seriesPts('pb'),color:'#E6EDF0',width:1.5}],fmt:v=>v,yearStep:2,label:'market P/B'})}<p class="term">Monthly exchange figure rolled forward daily using index moves. Every value: [est TWSE, YF]. Vertical axis starts at 0.</p></div>
    <div><h3 class="font-semibold">Market margin ratio</h3>${mrChart}<p class="term">White line: published [WG]. <span style="color:var(--assume)">Yellow dots: our estimate</span> [est TWSE] ${A()}, only on days the rules needed it. Vertical axis starts at 0.</p></div>
    <div class="col-span-2"><h3 class="font-semibold">Foreign net short futures</h3><p class="term">Foreign investors' Taiwan index futures: short contracts minus long contracts. Above 0 = net betting on a fall.</p>${timeChart({w:1820,h:230,series:[{pts:DATA.chart.net_short.map(p=>[toT(p[0]),p[1]]),color:'#E6EDF0',width:1.5}],fmt:v=>(v/1000)+'k',label:'foreign net short'})}<p class="term">Every value: [MDJ]. The axis includes 0 and also shows negative values.</p></div>
  </div>
`);

const rules = panel('Signal rules v2', 'The exact test each v2 signal had to pass.', `
  <table class="data">
    <tr><th>Tier</th><th style="text-align:left">Condition</th></tr>
    <tr><td>Cheap P/B</td><td style="text-align:left;white-space:normal">Market P/B rank over the last 756 trading days is 25% or less, or its 756-day Z-Score is −1.2 or lower.</td></tr>
    <tr><td>Margin alarm</td><td style="text-align:left;white-space:normal">Margin ratio under 140%, or index down 8%+ from its 20-day high while the margin ratio is above the previous day.</td></tr>
    <tr><td>Tier 1</td><td style="text-align:left;white-space:normal">Gap to 240-day average is −8% or lower.</td></tr>
    <tr><td>Tier 2</td><td style="text-align:left;white-space:normal">Gap −10% or lower AND (margin alarm OR cheap P/B).</td></tr>
    <tr><td>Tier 3</td><td style="text-align:left;white-space:normal">Margin ratio under 135%.</td></tr>
    <tr><td>Each signal</td><td style="text-align:left;white-space:normal">First day the rule turns on; later triggers within 250 trading days are ignored. Buy at the next day's open.</td></tr>
  </table>
  <p class="term mt-2">These thresholds were set by the strategy owner after reviewing v1 on this same data.</p>
`, 'col-span-5');

const dataPanel = panel('Data sources and estimate quality', 'Where each dataset came from, and how closely our margin estimate matches published figures.', `
  <table class="data">
    <tr><th>Data</th><th style="text-align:left">Source</th><th>From</th><th>To</th><th>Amount</th></tr>
    <tr><td>0050 prices</td><td style="text-align:left">Yahoo Finance</td><td>${M.price_first}${src('YF')}</td><td>${M.price_last}${src('YF')}</td><td>${M.audit.yahoo_rows.toLocaleString('en-US')} rows${src('YF')}</td></tr>
    <tr><td>Market P/B</td><td style="text-align:left">TWSE monthly report</td><td>${M.pb_first}${src('TWSE')}</td><td>${M.pb_last}${src('TWSE')}</td><td>${M.pb_months} months${src('TWSE')}</td></tr>
    <tr><td>Margin ratio</td><td style="text-align:left">WantGoo</td><td>${M.wantgoo_first}${src('WG')}</td><td>${M.wantgoo_last}${src('WG')}</td><td>${M.wantgoo_days.toLocaleString('en-US')} days${src('WG')}</td></tr>
    <tr><td>Margin ratio, earlier ${A()}</td><td style="text-align:left">Estimated from TWSE</td><td colspan="2">Before ${M.wantgoo_first}${src('WG')}</td><td>${M.estimated_days} days${src('est TWSE')}</td></tr>
    <tr><td>Foreign futures</td><td style="text-align:left">MoneyDJ</td><td>${M.foreign_first}${src('MDJ')}</td><td>${M.wantgoo_last}${src('MDJ')}</td><td>2,000 days${src('MDJ')}</td></tr>
  </table>
  <p class="text-sm mt-3">Estimate versus WantGoo on ${C.n}${src('calc TWSE, WG')} shared days: average gap ${C.mean_abs_error.toFixed(3)} points${src('calc TWSE, WG')}, largest ${C.max_abs_error.toFixed(3)} points${src('calc TWSE, WG')}.</p>
  <p class="text-sm mt-2">Prices cleaned: ${M.audit.null_rows_removed}${src(CALC_Y)} empty and ${M.audit.zero_volume_rows_removed}${src(CALC_Y)} no-trade rows removed, ${M.audit.zero_open_or_low_rows_repaired}${src(CALC_Y)} zero-price rows repaired ${A()}, ${M.audit.rows_divided_by_4.toLocaleString('en-US')}${src(CALC_Y)} rows split-adjusted.</p>
`, 'col-span-7');

const assumptions = [
 ['P/B uses the whole market, not 0050','0050 has no published P/B, so the TWSE "market" figure is used instead.'],
 ['Daily P/B is estimated','TWSE publishes month-end P/B only. Each day = latest published P/B × index today ÷ index on that month-end.'],
 ['P/B publication timing','A month-end figure is used only from the 7th trading day of the next month. The latest reading therefore rolls the September figure forward.'],
 ['3-year window','756 trading days including today, and it must be full. The rank first exists on ' + M.pb_rank3_first + ' [calc TWSE].'],
 ['Z-Score','(P/B − 756-day average) ÷ 756-day sample standard deviation. Cheap if rank OR Z-Score passes.'],
 ['"Index down 8%"','Index close at least 8% below its highest close in the last 20 trading days.'],
 ['"Margin ratio rising"','Today\'s ratio is higher than the previous trading day\'s.'],
 ['Margin ratio before 2021-09-10','Estimated as sum of (margin lots × 1000 × close) ÷ total margin loans, then adjusted to match WantGoo.'],
 ['Margin ratio days fetched',`Before 2021-09-10 the estimate exists only on days 0050 is 8%+ below its average, plus the day before. Other days count as "no alarm". Every day under 135% in the data had a gap of ${(G.max_bias_under_135*100).toFixed(1)}% or lower [calc YF].`],
 ['Foreign short reading','Foreign and mainland investors, Taiwan index futures only, short minus long open contracts, ranked over 756 trading days. Shown for information; no v2 rule uses it.'],
 ['Signal spacing','First trigger plus a 250-trading-day gap. The rule must switch off and on again to count.'],
 ['Buy and end prices','Buy at the next trading day\'s open. Measure at the close 250, 500 or 750 trading days after the signal.'],
 ['Worst fall uses intraday lows','MAE uses the lowest price of each day, adjusted for dividends.'],
 ['No trading costs','Results ignore fees, taxes and slippage (getting a slightly worse price than the one quoted).'],
 ['Price repairs','Prices before 2014-01-02 are divided by 4; official TWSE dividends replace missing or wrong Yahoo dividends (2009–2014).'],
];
const assumePanel = panel('Assumptions', 'Everything we had to estimate or decide ourselves in order to run this test.', `
  <div class="grid grid-cols-3 gap-x-8 gap-y-3">${assumptions.map(([a,b])=>`<div class="text-sm"><div>${TAG_ASSUME} <b>${a}</b></div><div class="text-faint mt-1">${b}</div></div>`).join('')}</div>
`, 'col-span-12', TAG_ASSUME);

const sameEpisode = ev.tier2.length;
const limits = [
 `The rules were changed after seeing the results. v2 was designed to fix v1's misses on this same data, so its better signal count is expected and is not independent proof. Only future data can test it.`,
 `Very few signals. Tier 1 has ${ev.tier1.length}${src(CALC_Y)}, Tier 2 has ${ev.tier2.length}${src(CALC_ALL)} and Tier 3 has ${ev.tier3.length}${src(CALC_ALL)}. One extra event could change these percentages a lot.`,
 `Tier 2 now behaves much like Tier 1. All ${sameEpisode}${src(CALC_ALL)} Tier 2 signals fall in the same sell-offs as a Tier 1 signal, so it adds little independent information.`,
 `The 2022 signal was early. It fired ${f22.tier2_trading_days_before_low}${src(CALC_Y)} trading days before the low and the buy price then fell ${fmtPct(f22.tier2_buy_to_low)}${src(CALC_Y)}. The 250-day gap ignored ${f22.tier2_ignored_later_days}${src(CALC_ALL)} later Tier 2 days.`,
 `The 135% change added no new sell-off. Tier 3 still has two events; the 2011 date only moved earlier, from ${V1.tier3[0].date}${src(CALC_ALL)} to ${ev.tier3[0].date}${src(CALC_ALL)}.`,
 `Tier 3 now rests on one measurement. The foreign-short route was removed because it never fired in the testable period, which began only on ${M.foreign_rank_first}${src('calc MDJ')}. Removing it did not change any result.`,
 `A 3-year P/B rank is relative. After a long rise, a market can look "cheap" against the last 3 years while still expensive in absolute terms. The latest P/B is ${L0.pb.toFixed(2)}${src('est TWSE')}${A()}.`,
 `One market era. The test starts in ${M.study_first.slice(0,4)}${src('YF')}, misses the 2008 crash, and covers a strong long-term rise. All possible 3-year starts made money (${plainPct(base['750'].win)}${src(CALC_Y)}).`,
 `Most early margin data is estimated ${A()}. Published figures start ${M.wantgoo_first}${src('WG')}. The match shows we reproduce WantGoo's method, not that it equals the official whole-account ratio.`,
 `The money ladder was not tested. This study does not simulate investing 30%, 40% and 30%, holding cash, or selling, and it ignores taxes and fees.`,
];
const limitsPanel = panel('LIMITATIONS', 'Why these results should be treated with caution.', `
  <ol class="grid grid-cols-2 gap-x-10 gap-y-3 list-decimal pl-5 text-[15px]">${limits.map(x=>`<li>${x}</li>`).join('')}</ol>
`, 'col-span-12', tag('bad','READ BEFORE USING'));

document.getElementById('app').innerHTML = header + kpis + `
  <div class="grid grid-cols-12 gap-4 mt-4">
    ${pricePanel}${latest}${compare}${results}${cases}${indicators}${rules}${dataPanel}${assumePanel}${limitsPanel}
  </div>
  <footer class="term mt-6 pb-4">Research on historical data only. Not investment advice.</footer>`;
</script>
</body>
</html>
