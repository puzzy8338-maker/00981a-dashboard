'use strict';
const $=id=>document.getElementById(id);
let model, days, byDate, prices, compareRows, filter='all', selected=new Set(), stockCatalog=[];
let activePage='compare';
const numberFmt=(n,d=0)=>n==null?'—':Number(n).toLocaleString('zh-TW',{maximumFractionDigits:d,minimumFractionDigits:0});
const signed=(n,d=0)=>n==null?'—':(n>0?'+':'')+numberFmt(n,d);
const delta=(a,b)=>a==null||b==null?null:b-a;
const cls=n=>n>0?'pos':n<0?'neg':'';
const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const price=(code,date)=>prices[code]?.[date]?.[0]??null;
const source=(code,date)=>prices[code]?.[date]?.[1]??'';
const indexPrice=date=>model.index_prices?.[date]?.[0]??null;
const indexSource=date=>model.index_prices?.[date]?.[1]??'';
const sLabel=[['nav','每單位淨值','元',4],['units','流通在外單位數','單位',0],['net_assets','淨資產','元',0],['cash_amount','現金金額','元',0],['reported_cash_weight','公告現金權重','%',2],['cash_weight','調整後現金權重','%',4],['stock_weight','股票權重','%',2],['futures_amount','期貨名目本金','元',0],['futures_weight','期貨權重','%',2],['futures_lots','期貨總口數','口',0],['tx_lots','台指期貨口數','口',0]];
function setText(id,v){$(id).textContent=v}
function showError(message){$('error').hidden=false;setText('error',message)}
function opts(el,arr,value){el.replaceChildren();for(const [v,t] of arr){const o=new Option(t,v);el.add(o)}if(value!==undefined)el.value=value}
function td(v,style=''){return '<td class="'+style+'">'+escape(v)+'</td>'}
function table(id,headers,rows){$(id).innerHTML='<table><thead><tr>'+headers.map(h=>'<th>'+escape(h)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.join('')+'</tr>').join('')+'</tbody></table>';if(!rows.length)$(id).insertAdjacentHTML('beforeend','<p class="note" style="padding:12px">沒有符合條件的資料。</p>')}
function dates(){return days.map(d=>d.date)}
function cards(){const a=days.at(-1),b=days.at(-2);const defs=[['nav','每單位淨值','元',4],['cash_weight','調整後現金權重','%',2],['stock_weight','股票權重','%',2],['units','流通在外單位數（億）','億',2],['tx_lots','台指期貨口數','口',0]];
 $('cards').innerHTML=defs.map(([key,label,unit,dp])=>{const v=a.summary[key],d=delta(b?.summary[key],v),factor=key==='units'?1e8:1;return '<div class="card"><div class="label">'+label+'</div><strong>'+numberFmt(v==null?null:v/factor,dp)+(unit==='%'&&v!=null?'%':'')+'</strong><small>較上一筆公告 <span class="'+cls(d)+'">'+signed(d==null?null:d/factor,dp)+(d==null?'':unit==='%'?' 個百分點':' '+unit)+'</span></small></div>'}).join('')
}
function compare(){let a=byDate.get($('oldDate').value),b=byDate.get($('newDate').value);
 if(!a||!b)return;
 if(a.date>b.date){$('oldDate').value=b.date;$('newDate').value=a.date;[a,b]=[b,a]}
 const sm=sLabel.map(([k,l,u,d])=>{const x=a.summary[k],y=b.summary[k],c=delta(x,y);return [td(l+' ('+u+')'),td(numberFmt(x,d)),td(numberFmt(y,d)),td(signed(c,d)+(u==='%'&&c!=null?' pp':''),cls(c))]});
 table('summaryTable',['項目',a.date,b.date,'變化'],sm)
 const fAgg=d=>{let m=new Map();for(const f of d.futures){let x=m.get(f.code)||{code:f.code,name:f.name,weight:0,lots:0,months:[]};x.weight=x.weight==null||f.weight==null?null:x.weight+f.weight;x.lots+=f.lots;x.months.push(f.month);m.set(f.code,x)}return m};
 const x=fAgg(a),y=fAgg(b);
 let futures=[...new Set([...x.keys(),...y.keys()])].map(code=>{let p=x.get(code),q=y.get(code),old=p?.lots??(a.futures_known?0:null),cur=q?.lots??(b.futures_known?0:null),pw=p?p.weight:(a.futures_known?0:null),qw=q?q.weight:(b.futures_known?0:null);return {code,name:q?.name||p?.name,old,cur,change:delta(old,cur),pw,qw,wchange:delta(pw,qw),oldMonths:p?.months.join(', ')||'—',newMonths:q?.months.join(', ')||'—'}});
 table('futureTable',['代號','名稱','前口數','今口數','變化','前權重 (%)','今權重 (%)','權重變化 (pp)','前契約月','今契約月'],futures.map(f=>[td(f.code),td(f.name,'name'),td(numberFmt(f.old)),td(numberFmt(f.cur)),td(signed(f.change),cls(f.change)),td(numberFmt(f.pw,2)),td(numberFmt(f.qw,2)),td(signed(f.wchange,2),cls(f.wchange)),td(f.oldMonths),td(f.newMonths)]))
 const am=new Map(a.holdings.map(h=>[h.code,h])),bm=new Map(b.holdings.map(h=>[h.code,h]));
 compareRows=[...new Set([...am.keys(),...bm.keys()])].map(code=>{let x=am.get(code),y=bm.get(code),old=x?.shares??0,cur=y?.shares??0,change=cur-old,p=price(code,b.date);return {code,name:y?.name||x?.name,weight:y?y.weight:0,oldWeight:x?x.weight:0,old,cur,change,p,amount:p==null?null:change*p,source:source(code,b.date)}}).sort((a,b)=>(b.weight??-1)-(a.weight??-1));
 compareRows.futures=futures;compareRows.summary=sLabel.map(([k,l,u])=>[l,u,a.summary[k],b.summary[k],delta(a.summary[k],b.summary[k])]);
 renderStockTable()
}
function renderStockTable(){if(!compareRows)return;const q=$('stockSearch').value.trim().toLowerCase();
 let rows=compareRows.filter(r=>(!q||(r.code+' '+r.name).toLowerCase().includes(q))&&(filter==='all'||(filter==='buy'&&r.change>0)||(filter==='sell'&&r.change<0)||(filter==='same'&&r.change===0)));
 if(filter==='buy')rows.sort((a,b)=>b.change-a.change);if(filter==='sell')rows.sort((a,b)=>a.change-b.change);
 table('stockTable',['股票代號','股票名稱','前權重 (%)','今權重 (%)','前股數','今股數','股數變化','收盤價','差額金額 (NTD)','股價來源'],rows.map(r=>[td(r.code),td(r.name,'name'),td(numberFmt(r.oldWeight,2)),td(numberFmt(r.weight,2)),td(numberFmt(r.old)),td(numberFmt(r.cur)),td(signed(r.change),cls(r.change)),td(numberFmt(r.p,2)),td(signed(r.amount,0),cls(r.amount)),td(r.source||'—')]));
 let n=compareRows.filter(r=>r.p==null).length;setText('comparisonNote','顯示 '+rows.length+'／'+compareRows.length+' 檔；目標日缺少 '+n+' 檔收盤價，金額留空。');
}
const palette=['#1769aa','#d97706','#23876c','#8b5cb4','#b83c50','#35a7bc','#697b29','#8d6e63','#6976bd','#bf608e'];
function line(name,x,y,color,axis){return {type:'scatter',mode:'lines+markers',name,x,y,yaxis:axis||'y',marker:{size:4},line:{color,width:2},connectgaps:false}}
function chart(id,traces,y1,y2,range,combined=false){if(!window.Plotly){setText(id,'互動圖表套件載入失敗，請確認網路後重新整理。');return}
 const ticks=range.filter((_,i)=>i%Math.max(5,Math.ceil(range.length/16))===0);
 const layout={paper_bgcolor:'#fff',plot_bgcolor:'#fff',font:{family:'Microsoft JhengHei, Arial, sans-serif',size:12,color:'#243649'},margin:{l:70,r:y2?74:28,t:24,b:68},hovermode:'x unified',legend:{orientation:'h',y:1.13,x:0},xaxis:{type:'category',categoryorder:'array',categoryarray:range,tickmode:'array',tickvals:ticks, ticktext:ticks, tickangle:-30,gridcolor:'#e7edf3'},yaxis:{title:y1,automargin:true,gridcolor:'#e7edf3',zerolinecolor:'#b5c4d1'},uirevision:range[0]+'-'+range.at(-1)};
 if(y2)layout.yaxis2={title:y2,overlaying:'y',side:'right',automargin:true,showgrid:false};
 if(combined){
   // One Plotly figure and one categorical X axis. Different units are kept
   // in aligned plotting bands, rather than distorting one scale.
   layout.margin.t=55;
   layout.legend={orientation:'h',y:1.12,x:0};
   layout.yaxis={...layout.yaxis,domain:[.53,1],anchor:'x'};
   layout.yaxis2={...layout.yaxis2,anchor:'x'};
   layout.yaxis3={title:'股票權重 (%)',domain:[.25,.45],anchor:'x',automargin:true,gridcolor:'#e7edf3',zeroline:false};
   layout.yaxis4={title:'單位數變化 (億)',domain:[0,.18],anchor:'x',automargin:true,gridcolor:'#e7edf3',zerolinecolor:'#b5c4d1'};
   layout.xaxis.anchor='y4';
 }
 Plotly.react(id,traces,layout,{responsive:true,displaylogo:false,scrollZoom:true,modeBarButtonsToRemove:['lasso2d','select2d']});
}
function rangeDays(){let a=$('fromDate').value,b=$('toDate').value;if(a>b){[a,b]=[b,a];$('fromDate').value=a;$('toDate').value=b}return days.filter(x=>x.date>=a&&x.date<=b)}
function stockInfo(ds){let map=new Map();for(const d of ds)for(const h of d.holdings)map.set(h.code,{...h,lastWeight:0});for(const h of ds.at(-1)?.holdings||[])map.get(h.code).lastWeight=h.weight??0;return [...map.values()].sort((a,b)=>b.lastWeight-a.lastWeight||a.code.localeCompare(b.code))}
function refreshStockControls(reset){const ds=rangeDays();stockCatalog=stockInfo(ds);let old=$('individual').value;
 if(reset)selected=new Set(stockCatalog.slice(0,10).map(s=>s.code));else selected=new Set([...selected].filter(c=>stockCatalog.some(s=>s.code===c)));
 opts($('individual'),stockCatalog.map(s=>[s.code,s.code+' '+s.name]),stockCatalog.some(s=>s.code===old)?old:stockCatalog[0]?.code);
 stockChecks();
}
function stockChecks(){const q=$('weightSearch').value.toLowerCase();$('stockChecks').replaceChildren();for(const s of stockCatalog.filter(s=>(s.code+' '+s.name).toLowerCase().includes(q))){let l=document.createElement('label');let i=document.createElement('input');i.type='checkbox';i.checked=selected.has(s.code);i.addEventListener('change',()=>{i.checked?selected.add(s.code):selected.delete(s.code);renderWeights()});l.append(i,document.createTextNode(s.code+' '+s.name+' '+numberFmt(s.lastWeight,2)+'%'));$('stockChecks').append(l)}}
function renderWeights(){let ds=rangeDays(),x=ds.map(d=>d.date),threshold=$('minShares').checked;let traces=stockCatalog.filter(s=>selected.has(s.code)).map((s,i)=>line(s.code+' '+s.name,x,ds.map(d=>{let h=d.holdings.find(h=>h.code===s.code);return h&&(!threshold||h.shares>10000)?h.weight:null}),palette[i%palette.length]));chart('weightsChart',traces,'持股權重 (%)',null,x)}
function renderIndividual(){let ds=rangeDays(),x=ds.map(d=>d.date),c=$('individual').value;if(!c)return;let y=ds.map(d=>d.holdings.find(h=>h.code===c)?.shares??0),p=ds.map(d=>price(c,d.date));chart('individualChart',[line('持有股數',x,y,palette[0]),line('收盤價',x,p,palette[1],'y2')],'股數','收盤價 (元)',x);
 setText('individualNote',c+'：'+p.filter(v=>v!=null).length+'／'+p.length+' 個公告日期有收盤價。股票不在當日持股表時股數為 0；不會填補缺漏股價。');
}
function histRows(ds){return ds.map(d=>{const i=days.indexOf(d),prev=days[i-1]?.summary,s=d.summary;return [d.date,s.nav,delta(prev?.nav,s.nav),s.cash_weight,s.reported_cash_weight,s.units,delta(prev?.units,s.units),s.net_assets,s.cash_amount,s.futures_amount,s.futures_weight,s.tx_lots,s.stock_weight,indexPrice(d.date)]})}
function renderAnalysis(reset=false){const ds=rangeDays(),x=ds.map(d=>d.date),ys=ds.map(d=>d.summary);refreshStockControls(reset);
 const change=ds.map(d=>delta(days[days.indexOf(d)-1]?.summary.units,d.summary.units));
 const unitBar={type:'bar',name:'流通在外單位數變化',x,y:change.map(n=>n==null?null:n/1e8),customdata:change,yaxis:'y4',marker:{color:change.map(n=>n==null?'#999':n>=0?'#b52d3b':'#16805c')},hovertemplate:'%{customdata:,.0f} 單位<extra></extra>'};
 chart('navChart',[line('每單位淨值',x,ys.map(s=>s.nav),palette[0]),line('00981A 市價',x,x.map(d=>price('00981A',d)),palette[2]),line('調整後現金權重',x,ys.map(s=>s.cash_weight),palette[1],'y2'),line('股票權重（公告）',x,ys.map(s=>s.stock_weight??null),palette[3],'y3'),unitBar],'淨值／市價 (元)','現金權重 (%)',x,true);
 const idx=x.map(indexPrice);
 const taiex=line('加權指數收盤',x,idx,palette[1],'y2');
 taiex.customdata=x.map(indexSource);taiex.hovertemplate='%{y:,.2f} 點<br>%{customdata}<extra>加權指數收盤</extra>';
 chart('txChart',[line('TX 口數',x,ys.map(s=>s.tx_lots),palette[0]),taiex],'台指期貨口數 (口)','加權指數 (點)',x);
 setText('indexNote','加權指數收盤：'+idx.filter(v=>v!=null).length+'／'+x.length+' 個公告日期有資料。左軸為期貨口數，右軸為台灣發行量加權股價指數（點）；缺值留空。');
 renderWeights();renderIndividual();
 table('historyTable',['日期','淨值','淨值變化','調整現金權重 (%)','公告現金權重 (%)','流通單位數','單位數變化','淨資產','現金金額','期貨名目本金','期貨權重 (%)','TX 口數','股票權重 (%)','加權指數 (點)'],histRows(ds).slice().reverse().map(r=>r.map((v,i)=>td(i===0?v:[2,6].includes(i)?signed(v,i===2?4:0):numberFmt(v,[1,3,4,10].includes(i)?4:[12,13].includes(i)?2:0),[2,6].includes(i)?cls(v):''))))
}
function rangePreset(n){let end=days.at(-1).date;let start=days[0].date;if(n!=='all'){let limit=new Date(end+'T00:00:00Z');limit.setUTCDate(limit.getUTCDate()-Number(n)+1);start=days.find(d=>d.date>=limit.toISOString().slice(0,10))?.date||start}
 $('fromDate').value=start;$('toDate').value=end;if(activePage==='analysis')renderAnalysis(true)
}
function status(){const m=model.meta,s=m.sync||{},o=m.official||{},pc=m.price_coverage||{};const coverage=pc.required?((pc.required-pc.missing)/pc.required*100).toFixed(1)+'%':'—';const ic=m.index_coverage||{},sc=m.stock_weight_coverage||{};
 $('statusContent').innerHTML='<div class="statusgrid">'+[['原始 Excel 備份',m.archive_count+' / '+m.expected_count,'包含同日備份版本'],['有效公告日',m.trading_dates,m.earliest_date+' ～ '+m.latest_date],['股價覆蓋率',coverage,(pc.missing??'—')+' 筆待補'],['加權指數覆蓋率',ic.required?((ic.required-ic.missing)/ic.required*100).toFixed(1)+'%':'—',(ic.missing??'—')+' 日待補'],['股票權重資料',sc.required?(sc.required-sc.missing)+' / '+sc.required:'—','原始 Excel 股票欄位'],['官網最新公告日',o.official_date||'未確認',o.checked_at||'尚未更新'],['官網 XLSX',({downloaded:'已下載',revised:'已更新',unchanged:'已驗證無變更',already_archived:'已備份',error:'下載失敗'})[o.result]||'尚未檢查',o.file||'直接來自統一投信']].map(([a,b,c])=>'<div><small>'+escape(a)+'</small><strong>'+escape(b)+'</strong><small>'+escape(c)+'</small></div>').join('')+'</div><p class="note">最近一次股價更新：'+escape(pc.checked_at||'尚未執行 GitHub Actions')+'；最新快取股價日期：'+escape(pc.latest_quote_date||'無')+'；初始匯入股價快取：'+escape(m.cache_import?.files??0)+' 份。</p><p class="note">最近加權指數資料日期：'+escape(ic.latest_quote_date||'無')+'；指數快取更新時間：'+escape(ic.checked_at||'尚未更新')+'。</p><p class="note">原始資料解析失敗：'+m.rejected.length+'；同日備份：'+m.duplicates.length+'；尚未備份檔案：'+m.missing_files.length+'。</p>'+
 [ ...(o.issues||[]),...(s.issues||[]),...m.missing_files,...m.rejected.map(r=>r.file+': '+r.reason)].map(e=>'<p class="notice">'+escape(e)+'</p>').join('')+
 '<p class="note">每日直接從統一投信官網匯出 XLSX；Google Drive 僅供歷史回補。官網只提供最新一日，未公告的日期不捏造。相同日期優先使用未加 (n) 的檔名，其他版本仍保留於 GitHub archive/portfolio。</p>';
}
function exportSheets(name,sheets){if(!window.XLSX){alert('Excel 套件暫時無法載入，請重新整理頁面。');return}
 const wb=XLSX.utils.book_new();for(const [sheet,rows] of sheets){const ws=XLSX.utils.aoa_to_sheet(rows);ws['!cols']=(rows[0]||[]).map((_,i)=>({wch:i===0?22:17}));XLSX.utils.book_append_sheet(wb,ws,sheet)}XLSX.writeFile(wb,name)}
function exportCompare(){if(!compareRows)return;exportSheets('00981A_比較_'+$('oldDate').value+'_'+$('newDate').value+'.xlsx',[
 ['股數比較',[['股票代號','股票名稱','前權重 (%)','今權重 (%)','前股數','今股數','股數變化','收盤價','估算差額 (NTD)','股價來源'],...compareRows.map(r=>[r.code,r.name,r.oldWeight,r.weight,r.old,r.cur,r.change,r.p,r.amount,r.source])]],
 ['ETF摘要',[['項目','單位','比較日','目標日','變化'],...compareRows.summary]],
 ['期貨比較',[['代號','名稱','前口數','今口數','口數變化','前權重','今權重','權重變化','前契約月份','今契約月份'],...compareRows.futures.map(f=>[f.code,f.name,f.old,f.cur,f.change,f.pw,f.qw,f.wchange,f.oldMonths,f.newMonths])]]])}
function exportRange(){let ds=rangeDays();exportSheets('00981A_進階_'+ds[0].date+'_'+ds.at(-1).date+'.xlsx',[
 ['每日指標',[['日期','淨值','淨值變化','調整現金權重 (%)','公告現金權重 (%)','流通在外單位數','單位數變化','淨資產','現金金額','期貨名目本金','期貨權重 (%)','TX口數','股票權重 (%)','加權指數 (點)'],...histRows(ds)]],
 ['持股明細',[['日期','股票代號','股票名稱','股數','持股權重 (%)','當日收盤價','股價來源'],...ds.flatMap(d=>d.holdings.map(h=>[d.date,h.code,h.name,h.shares,h.weight,price(h.code,d.date),source(h.code,d.date)]))]],
 ['期貨明細',[['日期','期貨代號','期貨名稱','權重 (%)','口數','契約年月'],...ds.flatMap(d=>d.futures.map(f=>[d.date,f.code,f.name,f.weight,f.lots,f.month]))]]])}
function bind(){document.querySelectorAll('.nav button').forEach(b=>b.addEventListener('click',()=>{activePage=b.dataset.page;document.querySelectorAll('.nav button').forEach(v=>{v.classList.toggle('selected',v===b);v.setAttribute('aria-selected',String(v===b))});document.querySelectorAll('.page').forEach(s=>s.hidden=s.id!==activePage);if(activePage==='analysis')renderAnalysis();}));
 for(const id of ['oldDate','newDate'])$(id).addEventListener('change',compare);
 $('stockSearch').addEventListener('input',renderStockTable);
 document.querySelectorAll('#compareTabs button').forEach(b=>b.addEventListener('click',()=>{filter=b.dataset.filter;document.querySelectorAll('#compareTabs button').forEach(v=>v.classList.toggle('selected',v===b));renderStockTable()}));
 for(const id of ['fromDate','toDate'])$(id).addEventListener('change',()=>renderAnalysis(true));
 document.querySelectorAll('#ranges button').forEach(b=>b.addEventListener('click',()=>rangePreset(b.dataset.range)));
 $('minShares').addEventListener('change',renderWeights);$('weightSearch').addEventListener('input',stockChecks);
 for(const [id,fn] of [['top10',()=>stockCatalog.slice(0,10)],['allStocks',()=>stockCatalog],['clearStocks',()=>[]]])$(id).addEventListener('click',()=>{selected=new Set(fn().map(s=>s.code));stockChecks();renderWeights()});
 $('individual').addEventListener('change',renderIndividual);$('exportCompare').addEventListener('click',exportCompare);$('exportRange').addEventListener('click',exportRange)
}
async function init(){try{const r=await fetch('data/dashboard.json',{cache:'no-cache'});if(!r.ok)throw new Error('HTTP '+r.status);model=await r.json();days=model.days;prices=model.prices||{};if(!days?.length)throw new Error('沒有已驗證的投資組合資料');byDate=new Map(days.map(d=>[d.date,d]));const d=dates().map(v=>[v,v]);opts($('oldDate'),d.slice().reverse(),days.at(-2)?.date||days[0].date);opts($('newDate'),d.slice().reverse(),days.at(-1).date);opts($('fromDate'),d,days[0].date);opts($('toDate'),d,days.at(-1).date);rangePreset('90');refreshStockControls(true);setText('latest','最新公告：'+days.at(-1).date);setText('lastCheck','官網檢查：'+(model.meta.official?.checked_at||'尚未執行'));cards();compare();status();bind();}catch(e){showError('載入資料失敗：'+e.message+'。請確認 GitHub Pages 已部署，或在本機以 HTTP 伺服器開啟。')}}
init();
