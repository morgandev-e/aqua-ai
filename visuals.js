'use strict';
// Inline visuals: renders the validated chart spec that core/visuals.py puts at the end of an answer.
// The spec is data only (columns, rows, an ECharts option without functions). This file adds the
// theme, tooltips and the table fallback. No network access except lazy-loading the local chart library.
const AquaVisuals=(()=>{
  const FENCE=/\n*```aqua-visual\n([\s\S]*?)\n```\s*$/;
  const TYPES=['bar','line','pie','scatter','table','timeline'];
  const PALETTE=['#08b8c5','#8b9cff','#f0a35e','#5fd1a0','#ec7a98','#c4a5ff','#7cc8f2','#e3cc63'];
  const live=new Set();
  let loading=null;

  function plain(v,n=200){return String(v==null?'':v).replace(/[<>]/g,'').slice(0,n)}
  function fmt(v,unit){
    if(v==null||v==='')return '';
    if(typeof v==='number'){
      const s=Math.abs(v)>=1e15?String(v):v.toLocaleString(undefined,{maximumFractionDigits:6});
      if(!unit)return s;
      return /^[$€£¥]$/.test(unit)?unit+s:unit==='%'?s+'%':s+' '+plain(unit,16);
    }
    return plain(v);
  }
  function check(spec){
    if(!spec||spec.v!==1||!TYPES.includes(spec.type))return false;
    if(!Array.isArray(spec.columns)||spec.columns.length<1||spec.columns.length>8)return false;
    if(!Array.isArray(spec.rows)||spec.rows.length<1||spec.rows.length>120)return false;
    return spec.rows.every(r=>Array.isArray(r)&&r.length===spec.columns.length);
  }
  // Split "summary text + fenced spec" into message.text and message.visual.
  function attach(message){
    if(!message||typeof message.text!=='string')return message;
    const m=message.text.match(FENCE);
    if(!m)return message;
    const head=message.text.slice(0,m.index).trim();
    try{
      const spec=JSON.parse(m[1]);
      if(!check(spec))throw Error('invalid');
      message.visual=spec;message.text=head||plain(spec.title);
    }catch{message.text=(head?head+'\n\n':'')+'The chart data could not be read, so no chart is shown.'}
    return message;
  }
  function csv(spec){
    const q=v=>{const s=v==null?'':String(v);return /[",\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s};
    return [spec.columns,...spec.rows].map(r=>r.map(q).join(',')).join('\n');
  }
  function colors(){
    const cs=getComputedStyle(document.body);
    const v=(n,d)=>(cs.getPropertyValue(n)||'').trim()||d;
    return {text:v('--text','#1d1d1f'),muted:v('--muted','#777'),line:v('--line','#e6e6e7'),surface:v('--surface','#fff'),ink:v('--accent-ink','#008994'),dark:document.body.classList.contains('dark')};
  }
  // Merge the Aqua theme into the (theme-free) option from the server.
  function themed(spec,c){
    const opt=JSON.parse(JSON.stringify(spec.option||{}));
    const unit=spec.unit||'';
    opt.dataset={source:[spec.columns,...spec.rows],sourceHeader:true};
    opt.color=PALETTE;opt.backgroundColor='transparent';
    opt.textStyle={color:c.text,fontFamily:'inherit'};
    opt.animationDuration=500;
    const axis=a=>{if(!a)return a;a.axisLine={lineStyle:{color:c.line}};a.axisTick={lineStyle:{color:c.line}};
      a.axisLabel=Object.assign({color:c.muted,hideOverlap:true},a.axisLabel||{},{color:c.muted});
      a.splitLine={show:a.type==='value',lineStyle:{color:c.line,opacity:.7}};
      a.nameTextStyle={color:c.muted,align:a.nameLocation==='middle'?'center':'left'};return a};
    for(const k of ['xAxis','yAxis'])if(opt[k])opt[k]=Array.isArray(opt[k])?opt[k].map(axis):axis(opt[k]);
    opt.tooltip=Object.assign({confine:true,backgroundColor:c.surface,borderColor:c.line,borderWidth:1,padding:[8,10],
      textStyle:{color:c.text,fontSize:13},extraCssText:'box-shadow:0 8px 24px rgba(0,0,0,.28);border-radius:10px;',
      valueFormatter:v=>typeof v==='number'?fmt(v,unit):plain(v)},opt.tooltip||{});
    if(opt.legend)opt.legend.textStyle={color:c.muted};
    if((opt.series||[]).some(s=>s.type==='pie')){
      opt.tooltip.formatter=p=>{const v=p.value[p.encode.value[0]];return p.marker+' '+plain(p.name,80)+': <b>'+plain(fmt(v,unit))+'</b> ('+Number(p.percent).toFixed(1)+'%)'};
    }
    if(opt.xAxis&&opt.xAxis.type==='time'&&!Array.isArray(opt.xAxis)){
      // time axis: show the date (and the time only when the data has intraday points), not a full timestamp
      const xi=spec.x,intraday=spec.rows.some(r=>/[T ]\d{2}:\d{2}/.test(String(r[xi])));
      const pattern=intraday?'{yyyy}-{MM}-{dd} {HH}:{mm}':'{yyyy}-{MM}-{dd}';
      opt.tooltip.formatter=ps=>{
        ps=Array.isArray(ps)?ps:[ps];if(!ps.length)return '';
        const when=window.echarts?echarts.time.format(ps[0].value[xi],pattern,false):plain(ps[0].value[xi]);
        return '<div style="font-weight:600;margin-bottom:4px">'+when+'</div>'+ps.map(p=>{
          const v=p.value[p.encode.y[0]];
          return '<div>'+p.marker+' '+plain(p.seriesName,60)+' <b style="float:right;margin-left:14px">'+plain(opt.tooltip.valueFormatter(v))+'</b></div>';
        }).join('');
      };
    }
    for(const s of opt.series||[]){
      s.emphasis=Object.assign({focus:s.type==='pie'?'self':'series'},s.emphasis||{});
      if(s.type==='pie'){s.emphasis={focus:'none',scale:true,scaleSize:6};s.itemStyle=Object.assign({},s.itemStyle,{borderColor:c.surface,borderWidth:2});s.label=Object.assign({},s.label,{color:c.text})}
      if(s.type==='scatter')s.label=Object.assign({},s.label,{color:c.muted});
      if(s.type==='bar'&&s.label&&s.label.show){
        const horizontal=opt.xAxis&&opt.xAxis.type==='value';
        s.label=Object.assign({},s.label,{color:c.muted,formatter:p=>{const e=p.encode||{};const i=(horizontal?e.x:e.y)[0];return fmt(p.value[i])}});
      }
      if(s.type==='line')s.lineStyle={width:2.5};
    }
    return opt;
  }
  function loadChartLibrary(){
    if(window.echarts)return Promise.resolve();
    if(loading)return loading;
    loading=new Promise((resolve,reject)=>{
      const s=document.createElement('script');s.src='vendor/echarts.min.js';
      s.onload=()=>window.echarts?resolve():reject(Error('chart library missing'));
      s.onerror=()=>reject(Error('chart library unavailable'));
      document.head.append(s);
    });
    loading.catch(()=>{loading=null});
    return loading;
  }
  function h(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
  function table(spec){
    const wrap=h('div','aqua-visual-table');wrap.tabIndex=0;wrap.setAttribute('aria-label','Data table');
    const t=h('table'),thead=h('thead'),hr=h('tr');
    spec.columns.forEach((c,i)=>{const th=h('th',spec.y&&spec.y.includes(i)?'num':'',plain(c,60));hr.append(th)});
    thead.append(hr);const tb=h('tbody');
    for(const r of spec.rows){const tr=h('tr');r.forEach((v,i)=>tr.append(h('td',typeof v==='number'?'num':'',typeof v==='number'?fmt(v):plain(v))));tb.append(tr)}
    t.append(thead,tb);wrap.append(t);return wrap;
  }
  function timeline(spec){
    const list=h('ol','aqua-visual-timeline');
    for(const r of spec.rows){
      const li=h('li');li.tabIndex=0;
      li.append(h('time','',plain(r[spec.x],60)));
      const body=h('div','tl-body');
      const rest=r.map((v,i)=>i===spec.x?null:v).filter(v=>v!=null&&v!=='');
      body.append(h('strong','',plain(rest[0]||'')));
      if(rest.length>1)body.append(h('span','',rest.slice(1).map(x=>plain(x)).join(' · ')));
      li.append(body);list.append(li);
    }
    return list;
  }
  function sources(spec){
    const box=h('div','aqua-visual-sources');
    if(!spec.sources||!spec.sources.length)return box;
    box.append(h('span','','Sources: '));
    spec.sources.forEach((s,i)=>{
      let href=null;try{const u=new URL(s.url);if(u.protocol==='https:')href=u.href}catch{}
      if(!href)return;
      const a=h('a','',plain(s.title,70));a.href=href;a.target='_blank';a.rel='noopener noreferrer';box.append(a);
    });
    return box;
  }
  function download(spec){
    const a=document.createElement('a');a.download='aqua-data.csv';
    a.href=URL.createObjectURL(new Blob([csv(spec)],{type:'text/csv'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
  }
  function build(spec){
    const card=h('section','aqua-visual');card.dataset.type=spec.type;card.setAttribute('aria-label',plain(spec.title,120));
    const head=h('div','aqua-visual-head'),titles=h('div');
    titles.append(h('h3','',plain(spec.title,120)));
    if(spec.subtitle)titles.append(h('p','',plain(spec.subtitle,160)));
    const tools=h('div','aqua-visual-tools');
    const chartable=!['table','timeline'].includes(spec.type);
    const body=h('div','aqua-visual-body');
    const view=h('div','aqua-visual-chart');
    const data=spec.type==='timeline'?timeline(spec):table(spec);
    body.append(view,data);
    const note=h('div','aqua-visual-note');note.hidden=true;
    let bChart,bTable,chart=null;
    function show(which){
      view.hidden=which!=='chart';data.hidden=which==='chart';
      if(bChart){bChart.setAttribute('aria-pressed',String(which==='chart'));bTable.setAttribute('aria-pressed',String(which!=='chart'))}
      if(which==='chart'&&chart)chart.resize();
    }
    if(chartable){
      bChart=h('button','aqua-vbtn','Chart');bTable=h('button','aqua-vbtn','Table');
      bChart.type=bTable.type='button';bChart.onclick=()=>show('chart');bTable.onclick=()=>show('table');
      tools.append(bChart,bTable);
    }
    const dl=h('button','aqua-vbtn','CSV');dl.type='button';dl.setAttribute('aria-label','Download data as CSV');dl.onclick=()=>download(spec);tools.append(dl);
    head.append(titles,tools);
    card.append(head,body,note);
    function fallback(why){
      view.hidden=true;data.hidden=false;if(bChart){bChart.disabled=true;bChart.setAttribute('aria-pressed','false');bTable.setAttribute('aria-pressed','true')}
      note.hidden=false;note.textContent=why;note.classList.add('warn');
    }
    if(!chartable){view.hidden=true}
    else{
      view.style.height=(spec.type==='bar'&&spec.option&&spec.option.xAxis&&spec.option.xAxis.type==='value'?Math.max(240,Math.min(620,spec.rows.length*34+70)):340)+'px';
      view.setAttribute('role','img');view.setAttribute('aria-label',plain(spec.title,120)+'. Use the Table button for the data.');
      data.hidden=true;
      if(!spec.option)fallback('This chart had no drawing instructions, so here is the data table.');
      else loadChartLibrary().then(()=>{
        if(!card.isConnected&&!view.isConnected)return;
        try{
          chart=echarts.init(view,null,{renderer:'canvas'});
          const draw=()=>chart.setOption(themed(spec,colors()),true);
          draw();
          const rec={chart,draw,card};live.add(rec);
          new ResizeObserver(()=>{if(!view.hidden)chart.resize()}).observe(view);
          card.addEventListener('aqua-visual-dispose',()=>{live.delete(rec);chart.dispose()});
        }catch(e){if(chart)try{chart.dispose()}catch{};chart=null;fallback('The chart could not be drawn here, so this is the data table instead.')}
      }).catch(()=>fallback('The chart library did not load, so this is the data table instead.'));
    }
    const foot=h('div','aqua-visual-foot');
    const meta=[];
    if(spec.asOf)meta.push('Data as of '+plain(spec.asOf,90));
    if(spec.axisNote)meta.push(plain(spec.axisNote));
    const notes=Array.isArray(spec.notes)?spec.notes.filter(n=>n&&typeof n.text==='string').slice(0,6):[];
    const infos=[];
    if(spec.caveats)infos.push(plain(spec.caveats,400));
    for(const n of notes)if(n.level!=='warn')infos.push(plain(n.text,240));
    if(meta.length||infos.length){
      const line=h('p','aqua-vmeta',meta.join(' · '));
      if(infos.length)line.append(infoIcon(infos));
      foot.append(line);
    }
    for(const n of notes)if(n.level==='warn')foot.append(h('p','aqua-vwarn',plain(n.text,240)));
    foot.append(sources(spec));
    const via=[];if(spec.tools&&spec.tools.length)via.push('data via '+spec.tools.map(x=>plain(x)).join(', '));if(spec.ms)via.push((spec.ms/1000).toFixed(1)+' s');
    if(via.length)foot.append(h('p','tiny',via.join(' · ')));
    card.append(foot);
    return card;
  }
  // Small "i" icon with a dark tooltip (hover, keyboard focus or tap) listing the data notes.
  function infoIcon(lines){
    const wrap=h('span','aqua-vinfo');
    const btn=h('button','aqua-vinfo-btn','i');btn.type='button';btn.setAttribute('aria-label','Notes about this data');btn.setAttribute('aria-expanded','false');
    const tip=h('span','aqua-vtip');tip.setAttribute('role','tooltip');
    for(const t of lines)tip.append(h('span','aqua-vtip-line',t));
    btn.addEventListener('click',e=>{e.stopPropagation();const o=wrap.classList.toggle('open');btn.setAttribute('aria-expanded',String(o))});
    wrap.append(btn,tip);return wrap;
  }
  if(typeof document!=='undefined')document.addEventListener('click',()=>{for(const w of document.querySelectorAll('.aqua-vinfo.open')){w.classList.remove('open');const b=w.querySelector('button');if(b)b.setAttribute('aria-expanded','false')}});
  function mount(message,el){
    if(!message||!message.visual||!el||el.querySelector('.aqua-visual'))return;
    if(!check(message.visual))return;
    const card=build(message.visual);
    const text=el.querySelector('.message-text');
    if(text)text.after(card);else el.append(card);
  }
  if(typeof MutationObserver!=='undefined'&&typeof document!=='undefined')new MutationObserver(()=>{for(const r of [...live]){if(!r.card.isConnected){live.delete(r);try{r.chart.dispose()}catch{}}else try{r.draw()}catch{}}})
    .observe(document.body||document.documentElement,{attributes:true,attributeFilter:['class']});
  const api={attach,mount,check,csv,themed,build};
  if(typeof module!=='undefined')module.exports=api;
  return api;
})();
if(typeof window!=='undefined')window.aquaVisuals=AquaVisuals;
