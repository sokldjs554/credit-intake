'use strict';
const el=id=>document.getElementById(id);
const text=(id,value)=>{el(id).textContent=value};
const offline=!!window.EXAMPLES;
const names={H07:'기업번호 대조',H02:'타사 신청서 혼입',H03:'만료된 증명서',H06:'쪽 번호 가림',N01:'숫자 재판독',N05:'타사 등록증',N08:'매출 단위 누락'};
const types=['신청서','사업자등록증','재무제표','납세증명서','거래내역서'];
const why={external:'지원 양식 밖의 PDF입니다. 분할 후보까지만 표시하며 추출과 전송을 차단했습니다.',footer:'쪽 번호를 확인할 수 없어 분할을 멈췄습니다.', 'duplicate:application':'신청서가 두 건입니다. 등록증의 기업번호와 대조해 주세요.', 'field:company':'신청서와 등록증의 기업 정보 불일치', 'field:financial_id':'재무제표 기업번호 확인 필요','field:account_id':'거래내역서 기업번호 확인 필요','field:sales':'매출액 숫자 또는 단위 확인 필요','field:request':'신청금액 판독 또는 단위 확인 필요','field:tax':'증명서 유효기간 확인 필요','field:holder':'예금주 불일치'};
let data,pg,selected,ready=false,busy=false;
for(const [id,name] of Object.entries(names))el('case').add(new Option(id+'　'+name,id));
const outside=new Option('다른 예제 선택','');
outside.disabled=true;
el('case').add(outside);
function lock(v){
  busy=v;
  el('case').disabled=v;
  el('upload').disabled=v||!ready;
  el('analyze').disabled=v||!ready||!el('case').value;
  el('content').inert=v;el('export').disabled=v||!data;
}
async function api(path,body,raw=false){
  const response=await fetch('/'+path,body===undefined?{}:{method:'POST',headers:{'X-Review':'local'},body});
  if(!response.ok)throw Error((await response.json()).error||'요청을 처리하지 못했습니다.');
  return raw?response.arrayBuffer():response.json();
}
async function state(){
  if(offline){
    text('engine','저장된 분석 결과');
    text('foot','이 파일에는 합성 예제와 저장된 분석 결과만 들어 있습니다. CPU 추론과 모의 등록은 로컬 서버에서 실행하세요.');
    el('upload').hidden=el('analyze').hidden=true;
    return;
  }
  try{
    el('stateNote').hidden=false;text('stateNote','CPU 모델 준비 중 · 저장 예제는 열 수 있습니다.');
    const s=(await api('state')).status;
    if(s==='loading')return setTimeout(state,750);
    ready=s==='ready';
    el('stateNote').hidden=ready;text('stateNote',ready?'':'모델 로드 실패 · 저장 예제만 이용할 수 있습니다.');
    text('engine',ready?'CPU 준비 완료':'모델 로드 실패 · 예제 열람 가능');
    el('engine').classList.toggle('ready',ready);
    lock(busy);
  }catch{ text('engine','서버 연결 확인 필요');text('stateNote','서버 연결 확인 필요'); }
}
function progress(message,active=true){
  el('progress').hidden=!message;
  el('progress').classList.toggle('working',active);
  text('progress',message);
}
async function openCase(mode,file){
  if(busy)return;
  lock(true);
  const key=el('case').value, old=data?.token;
  data=null;selected=null;text('meta','');
  el('flag').hidden=true;el('export').disabled=true;text('title','기업 여신 신청');
  el('content').hidden=el('receipt').hidden=true;
  text('receipt','');
  el('paper').removeAttribute('src');
  progress(mode==='stored'?'저장된 예제를 여는 중입니다.':'CPU에서 PDF를 읽고 있습니다. 쪽 번호와 문서 경계를 확인한 뒤 지원 양식의 필드를 대조합니다.');
  try{
    if(old)await api('clear',JSON.stringify({token:old})).catch(()=>{});
    if(mode==='stored')data=offline?window.EXAMPLES[key]:await api('example/'+key);
    else{
      if(file&&file.size>25*1024*1024)throw Error('25 MiB 이하 PDF를 선택하세요.');
      data=await api('analyze',file?await file.arrayBuffer():await api('pdf/'+key,undefined,true));
    }
    el('case').value=names[data.key]?data.key:'';
    text('upload',mode==='stored'?'PDF 불러오기':'문서 바꾸기');
    progress('');
    display();
  }catch(e){el('case').value='';progress(e.message,false)}
  finally{lock(false)}
}
function kind(d){return types[d.adapted.joint]||'미확정'}
function spans(){return data.result.split.spans}

function node(tag,cls,value){
  const element=document.createElement(tag);
  element.className=cls;
  if(value!=null)element.textContent=value;
  return element;
}
function icon(id){
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),use=document.createElementNS(ns,'use');
  use.setAttribute('href','#'+id);svg.setAttribute('aria-hidden','true');
  svg.classList.add('icon');svg.append(use);return svg;
}
function numberRows(){
  return data.result.docs.flatMap(doc=>doc.rows.map((row,index)=>({doc,row,index})))
    .filter(t=>t.row.slot==='기업번호'&&data.result.quarantine?.page!==t.row.page);
}
let tab='compare', zoom=100, registered=null;
const fmt=(a,b)=>a===b?a+'쪽':a+'–'+b+'쪽';
function tag(button,active){
  button.setAttribute('aria-pressed',String(active));
}
function selectTab(name){
  if(name==='compare'&&(!selected?.digit_views||!numberRows().some(t=>t.row===selected))){
    const first=numberRows().find(t=>t.row.digit_views);
    if(first)return turn(first.row.page,first.index,false,'compare');
    name='fields';
  }
  tab=name;
  if(tab==='compare')compare();
  else el('compare').replaceChildren();
  for(const b of el('tabs').children){
    tag(b,tab===b.dataset.tab);
    el(b.dataset.tab).hidden=b.dataset.tab!==tab;
  }
  el('viewLog').hidden=tab==='log';
}
for(const b of el('tabs').children)b.onclick=()=>selectTab(b.dataset.tab);
el('viewLog').onclick=()=>{selectTab('log');el('tabs').scrollIntoView({block:'nearest'})};

function drawFolders(){
  const film=el('film'),result=data.result;
  film.replaceChildren();
  const groups=spans().length?spans():[[1,data.pages.length]];
  film.scrollLeft=0;
  for(const [j,[a,b]] of groups.entries()){
    const d=result.docs[j],cut=result.quarantine?.page===a;
    const label=d?kind(d):'후보 '+(j+1);
    const group=node('section','folder tone'+(d?d.adapted.joint:5));
    const head=node('div','folderTitle');
    head.append(icon('folder'),node('b','',cut?'격리 · '+label:label),node('small','',fmt(a,b)));
    group.style.flexGrow=Math.max(1.64,b-a+1);
    group.style.setProperty('--qty',b-a+1);
    const thumbs=node('div','thumbs');
    for(let i=a;i<=b;i++){
      const button=node('button','thumb');
      const img=node('img');
      img.alt=label+' '+i+'쪽';
      img.src=data.pages[i-1];
      button.dataset.pg=i;
      button.append(img,node('span','',i));
      button.onclick=()=>turn(i,0,true);
      thumbs.append(button);
    }
    group.append(head,thumbs);
    film.append(group);
  }
}
function digits(a,b){
  const out=node('strong','digits',a?'':'보류');
  if(a)Array.from(a).forEach((c,i)=>out.append(node('span',b&&c!==b[i]?'different':'',c)));
  return out;
}
function compare(){
  const items=numberRows().filter(t=>t.row.digit_views);
  const block=el('compare');
  block.replaceChildren();
  if(!items.length)return;
  const r=selected?.digit_views?selected:items[0].row;
  const panel=node('div','summary');
  const label=(name,val,other,cls)=>{
    const g=node('div',cls);
    g.append(node('small','',name),digits(val,other));return g;
  };
  const a=r.kor||'',b=r.value||'';
  panel.append(label('한국어 OCR',a,b,'from'),icon('arrow'),label('숫자 재판독',b,a,'to'));
  const desc=node('p','explain');
  const same=a&&items.every(t=>t.row.kor===a);
  const equal=b&&items.every(t=>t.row.value===b);
  const views=r.digit_views.map(x=>x||'미인식');
  const msg=!b?pg+'쪽 원본 '+views[0]+' · 2배 확대 '+views[1]+' · 숫자 구간 '+r.runs+'개. 채택 조건을 충족하지 못했습니다.':
    same&&equal&&a.slice(1)===b.slice(1)&&a!==b&&items.length>1?'서류 '+items.length+'곳 모두 첫 자리를 한국어 OCR은 '+a[0]+'으로, 숫자 전용 OCR은 '+b[0]+'로 읽었습니다.':
    pg+'쪽에서 원본과 2배 확대본의 여섯 자리가 일치했습니다.';
  desc.append(icon(b?'checkmark':'alert'),node('span','',msg));
  const grid=node('div','grid');
  const head=node('div','evrow captions');
  for(const name of ['서류','원문','한국어 OCR','재판독'])head.append(node('span','',name));
  grid.append(head);
  for(const {doc,row,index} of items){
    const btn=node('button','evrow evidenceRow');
    const title=node('span','evName',kind(doc));
    title.prepend(node('small','',row.page));
    const cv=node('canvas','strip');
    const [x,y,l,z]=row.value_box;
    const w=Math.min(250,l-x);
    cv.width=w;cv.height=z-y;
    const img=new Image();
    img.onload=()=>{
      const u=img.naturalWidth/1008,v=img.naturalHeight/1410;
      cv.getContext('2d').drawImage(img,x*u,y*v,w*u,(z-y)*v,0,0,w,z-y);
    };
    img.src=data.pages[row.page-1];
    btn.append(title,cv,digits(row.kor,row.value),digits(row.value,row.kor));
    tag(btn,row===selected);
    btn.setAttribute('aria-label',kind(doc)+' '+row.page+'쪽 기업번호 대조 '+(row.value||'보류'));
    btn.onclick=()=>turn(row.page,index,true,'compare');
    grid.append(btn);
  }
  block.append(panel,desc,grid);
  if(!b||data.result.adapted.issues.includes('duplicate:application')){
    const companies=data.result.docs.flatMap(d=>d.rows.filter(t=>t.slot==='상호').map(row=>({doc:d,row})));
    const area=node('div','companies');
    for(const {doc,row} of companies){
      const btn=node('button','btn',row.page+'쪽 · '+row.value);
      btn.onclick=()=>turn(row.page,doc.rows.indexOf(row),true,'fields');
      area.append(btn);
    }
    if(companies.length>1)block.append(area);
  }
  const btn=node('button','more','판독 기준');
  btn.prepend(icon('info'));btn.onclick=()=>help('기업번호 판독 기준',[
    '한국어 OCR은 한글과 숫자를 함께 읽습니다. 같은 오독이 여러 문서에 반복될 수 있습니다.',
    '숫자 전용 Tesseract는 원본과 2배 확대본에 나온 여섯 자리가 일치하고 잉크 구간도 6개일 때 값을 채택합니다. 두 결과가 같아도 오독 가능성이 있습니다.',
    '납세증명서는 이 양식에서 기업번호 대조 대상이 아닙니다. 상세 판독값은 추출 필드에서 확인할 수 있습니다.'
  ]);
  block.append(btn);
}
function splitInfo(){
  const {docs,split}=data.result;
  const target=el('split');
  target.replaceChildren(node('h2','',docs.length?'페이지 경계 확인':'페이지 경계 후보'));
  target.append(node('p','',data.key==='external'?'지원 양식 외 PDF입니다. 경계 예측만 표시합니다.':
    'INT8 모델이 인접한 두 쪽을 비교합니다. 쪽 번호 OCR로 문서의 연속성을 확인합니다.'));
  const d=docs.find(x=>x.range.first<=pg&&pg<=x.range.last);
  if(d)target.append(node('p','classifier',el('doc').title));
  let i=pg===1?1:pg-1;
  if(data.pages.length===1){target.append(node('p','','한 쪽이라 비교할 경계가 없습니다.'));return}
  const pair=node('div','neighbors');
  for(const n of [i,i+1]){
    const t=node('button'),pic=node('img');
    pic.alt=n+'쪽 원문 확대';pic.src=data.pages[n-1];
    t.append(pic,node('b','',n+'쪽'),node('small','','쪽 번호  '+(split.raw?.[n-1]||'미확인')));
    t.onclick=()=>large(n);
    pair.append(t);
  }
  const range=spans().find(([a,b])=>a<=i&&i<=b);
  const logit=split.logits?.[i-1];
  const label=!range?'구간 미확정':range[1]===i?'새 문서 시작':'같은 문서의 연속';
  target.append(pair,node('h3','',i+' → '+(i+1)+'쪽　'+label+(docs.length?'':' 후보')),
    node('p','',Number.isFinite(logit)?'경계 로짓 '+logit.toFixed(3)+' · 0 이상이면 분할, 음수면 연결입니다.':'경계 점수가 없습니다.'));
  const bar=node('div','line switches');
  for(const [name,n] of [['← 이전 경계',i],['다음 경계 →',i+2]]){
    const btn=node('button','btn',name);
    btn.disabled=n<2||n>data.pages.length;
    btn.onclick=()=>turn(n,0,true,'split');bar.append(btn);
  }
  target.append(bar);
}
function historyPanel(){
  const r=data.result,a=r.adapted,h=registered?.trace||(!data.live&&r.http);
  const lines=[
    ['PDF 접수',data.pages.length+'쪽 · '+(data.live?'로컬 CPU '+data.ms+' ms':'합성 저장 예제')],
    ['분할',r.docs.length?spans().length+'개 구간 확인':'후보 '+spans().length+'개 · 확정 보류'],
    ['서류 분류',r.docs.length?(data.edition===123?'새 서식용 분류층 · ':'')+'ResNet-18 특징과 제목 OCR 대조':'미실행'],
    ['필드 추출',r.docs.length?'고정 영역 OCR · '+r.docs.reduce((n,d)=>n+d.rows.length,0)+'개 필드':'미실행'],
    ['검수',r.quarantine?r.quarantine.page+'쪽부터 격리 · '+r.quarantine.reason:a.state==='ready'?'검사 통과':'확인 필요'],
    ['모의 등록',a.state!=='ready'?'차단 · 전송 없음':registered?'등록 완료':data.live?'검수자 확인 대기':h?.action==='registered'?'저장된 성공 기록':'전송 없음']
  ];
  el('steps').replaceChildren();
  lines.forEach(([name,info],i)=>{
    const line=node('div');
    line.append(node('small','',i+1),node('b','',name),node('span','',info));el('steps').append(line);
  });
  text('trace',h?'POST '+h.posts+'회 · 조회 '+h.gets+'회 · DB '+(registered?.rows??h.rows)+'행'+
    (h.trace?.some(t=>t.event==='timeout')?'　첫 응답이 끊겨 다시 전송하지 않고 등록 여부를 조회했습니다.':''):'');
  text('json',JSON.stringify(exportData(),null,2));
}
function exportData(){
  return {key:data.key,edition:data.edition,mode:data.live?'local':'stored',result:data.result,registration:registered||undefined};
}
el('export').onclick=()=>{
  const url=URL.createObjectURL(new Blob([JSON.stringify(exportData(),null,2)],{type:'application/json'}));
  const link=node('a');link.href=url;link.download='review-'+data.key+'.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1500);
};
function help(title,paragraphs){
  el('largePager').hidden=true;
  text('modalTitle',title);
  el('bodyModal').replaceChildren(...paragraphs.map(p=>node('p','',p)));
  el('modal').showModal();
}
el('guide').onclick=()=>help('검수 화면 사용법',[
  '예제를 바꾸면 접수 건 전체가 바뀝니다. 서류 묶음에서 쪽을 선택하고 원문에서 항목을 눌러 보세요. 확대 화면에서는 좌우 방향키로 원문을 넘길 수 있습니다.',
  'H07은 동일한 기업번호를 네 곳에서 잘못 읽은 사례입니다. N05는 다른 회사의 등록증이 섞였고 H06은 쪽 번호를 확인할 수 없어 보류합니다.',
  '분할 근거에서 앞뒤 페이지를, 처리 이력에서 등록 여부를 확인할 수 있습니다. 결과 저장은 현재 분석 기록을 JSON으로 내려받습니다.',
  offline?'이 페이지는 저장된 합성 예제 7건을 사용합니다. 입력 파일 분석과 모의 등록은 로컬 서버에서만 가능합니다.':'신뢰하는 비민감 문서만 사용하세요. 지원 양식 외 문서는 분할 후보까지만 확인할 수 있습니다.'
]);
let expanded=1;
function large(n){
  if(!data||n<1||n>data.pages.length)return;
  expanded=n;
  const im=node('img');im.src=data.pages[n-1];im.alt=n+'쪽 전체 원문';
  const doc=data.result.docs.find(d=>d.range.first<=n&&d.range.last>=n);
  text('modalTitle',doc?kind(doc):'원문');
  text('sheetIndex',n+' / '+data.pages.length);
  el('largePager').hidden=false;
  el('backSheet').disabled=n===1;
  el('nextSheet').disabled=n===data.pages.length;
  el('bodyModal').replaceChildren(im);
  if(!el('modal').open)el('modal').showModal();
  el('modal').scrollTop=0;
}
el('backSheet').onclick=()=>large(expanded-1);
el('nextSheet').onclick=()=>large(expanded+1);
el('modal').onkeydown=e=>{
  if(el('largePager').hidden)return;
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
    e.preventDefault();
    large(expanded+(e.key==='ArrowLeft'?-1:1));
  }
};
el('expandPage').onclick=()=>large(pg);
el('closeModal').onclick=()=>el('modal').close();
function resize(pct){
  zoom=Math.max(60,Math.min(210,pct));
  el('figure').style.width=zoom+'%';
  text('scale',zoom+'%');
  el('minus').disabled=zoom<=60;el('plus').disabled=zoom>=210;
  const mount=el('mount');
  const m=el('mark');
  mount.scrollTop=m.hidden?0:m.offsetTop+m.offsetHeight/2+el('figure').offsetTop-mount.clientHeight/2;
  const fitsFirstRow=selected && data.result.docs.some(d=>d.rows[0]===selected) &&
    m.offsetTop+m.offsetHeight+el('figure').offsetTop+6<=mount.clientHeight;
  if(fitsFirstRow && zoom===100)mount.scrollTop=0;

  mount.scrollLeft=m.hidden?0:m.offsetLeft+m.offsetWidth/2+el('figure').offsetLeft-mount.clientWidth/2;
}
el('minus').onclick=()=>resize(zoom-20);
el('plus').onclick=()=>resize(zoom+20);
el('scale').onclick=()=>resize(100);
let lastWidth=innerWidth;
window.addEventListener('resize',()=>{
  if(lastWidth!==innerWidth&&data&&!el('desk').hidden)resize(zoom);
  lastWidth=innerWidth;
});
function display(){
  const r=data.result,a=r.adapted,key=data.key;
  el('figure').classList.toggle('print',data.edition===123);
  registered=null;el('receipt').hidden=true;
  const hold=a.state!=='ready';
  const name=a.fields?.name||r.docs[0]?.rows.find(t=>t.slot==='상호')?.value?.replaceAll(' ','');
  text('title',name?name+' 여신 신청':key==='external'?'외부 PDF 검수':'기업 여신 신청');
  text('flag',hold?'확인 필요':'검사 통과');
  el('flag').prepend(icon(hold?'alert':'checkmark'));
  el('flag').className=hold?'held':'';el('flag').hidden=false;
  const cnt=new Set(r.docs.map(kind)).size;
  text('meta',(key==='external'?'외부 · 직접 분석':data.live?'합성 · 직접 분석':'합성 · 저장 결과')+'　/　PDF '+data.pages.length+'쪽　/　'+(cnt?'서류 '+cnt+'종':'분할 보류')+'　/　검수 v'+a.revision);
  const warnings=a.issues.map(s=>why[s]||s);
  if(key==='H06')warnings.unshift('6쪽 하단 확인 필요');
  text('notice',warnings.join(' · '));
  el('notice').hidden=!hold;
  if(hold)el('notice').prepend(icon('alert'));
  text('outcome',hold?'모의 등록 보류':data.live?'모의 등록 준비':'모의 전산 처리');
  const f=a.fields;
  text('reason',hold?'검수 사유를 확인하기 전에는 전송하지 않습니다.':
    '신청액 '+(f?.amount?.toLocaleString('ko-KR')??'미확인')+'원 · '+(data.live?'원문 확인 후 전송할 수 있습니다.':r.http?.action==='registered'?'저장된 등록 기록 '+r.http.rows+'건':'저장 예제'));
  el('doc').replaceChildren();
  el('log').querySelector('details').open=false;
  spans().forEach(([lo,hi],i)=>el('doc').add(new Option((r.docs[i]?kind(r.docs[i]):'후보 '+(i+1))+'　'+fmt(lo,hi)+(r.quarantine?.page===lo?' (격리)':''),lo)));
  drawFolders();
  const initial={H02:4,H03:9,H06:6,N05:4,N08:5};
  const page=r.quarantine?(r.quarantine.page===4?1:4):(initial[key]||1);
  el('content').hidden=false;
  el('export').disabled=false;
  el('tabs').children[1].hidden=!r.docs.length;
  turn(page,key==='H03'?1:key==='N08'?2:0,false,!r.docs.length?'split':['H07','N05','N01'].includes(key)?'compare':'fields');
  historyPanel();actions();
}

function turn(pageNo,index=0,jump=false,forced=null){
  pg=pageNo;
  const r=data.result,i=spans().findIndex(([l,h])=>pg>=l&&pg<=h),d=r.docs[i];
  el('doc').selectedIndex=i;
  el('prev').disabled=pg===1;el('next').disabled=pg===data.pages.length;
  text('page',pg+' / '+data.pages.length);
  el('part').hidden=!d||!data.live;
  el('doc').title=d?'제목 OCR　'+(d.titles[0]||'미인식')+'　·　분류 1위 '+Math.round(100*Math.max(...d.adapted.probability))+'%':'쪽 번호 검증　'+(r.split.reasons.length?'확인 필요':'완료');
  el('part').onclick=async()=>{
    try{
      const first=d.range.first, name=data.key+'-'+first+'-'+d.range.last+'.pdf';
      const buf=await api('part',JSON.stringify({token:data.token,revision:r.adapted.revision,page:first}),true);
      const url=URL.createObjectURL(new Blob([buf],{type:'application/pdf'}));
      const link=document.createElement('a');
      link.href=url;link.download=name;link.click();
      setTimeout(()=>URL.revokeObjectURL(url),10000);
    }catch(e){progress(e.message,false)}
  };
  const rows=d?.rows||[];
  const row=pg===d?.range.first?rows[index]:null;
  selected=row;
  const footer=data.key==='H06',ext=data.key==='external';
  const box=row?[...row.label_box.slice(0,2),...row.value_box.slice(2)]:footer?[240,1260,768,1400]:[50,40,958,208];
  const [x,y,x2,y2]=box,w=x2-x,h=y2-y;
  const mark=el('mark'),paper=el('paper');
  mark.hidden=el('cropbox').hidden=ext;
  Object.assign(mark.style,{left:x/10.08+'%',top:y/14.1+'%',width:w/10.08+'%',height:h/14.1+'%'});
  const img=data.pages[pg-1];
  paper.alt=(d?kind(d)+' ':'')+pg+'쪽 원문';
  mark.className=row?'focusRow':'focusArea';
  const draw=()=>{
    if(selected!==row||paper.src!==img||!paper.naturalWidth)return;
    const c=el('crop'),u=paper.naturalWidth/1008,v=paper.naturalHeight/1410;
    c.width=w;c.height=h;
    c.getContext('2d').drawImage(paper,x*u,y*v,w*u,h*v,0,0,w,h);
  };
  paper.onload=()=>{draw();resize(zoom)};
  if(paper.src!==img){el('crop').width=w;paper.src=img}else draw();
  text('which',pg+'쪽 · '+(row?.slot||(footer?'하단 쪽 번호':'상단 영역')));
  const pair=el('pair');
  pair.replaceChildren();
  function value(label,val,word){
    const div=document.createElement('div'),small=document.createElement('small'),b=document.createElement('b');
    b.className=word?'word':'';
    small.textContent=label;b.textContent=val||'보류';div.append(small,b);pair.append(div);
  }
  const digits=row?.digit_views;
  value(digits?'한국어 OCR':row?'판독 항목':'현재 쪽',digits?row.kor:row?row.slot:pg+'쪽',!digits);
  pair.append(Object.assign(document.createElement('span'),{textContent:'→'}));
  value(digits?'숫자 전용 판독':row?'OCR 결과':'문서 구간',row?row.value:(d?kind(d):'확인 필요'),!digits);
  text('detail',digits?'1배 '+(digits[0]||'미인식')+' · 2배 '+(digits[1]||'미인식')+' · 잉크 구간 '+row.runs+'개'+(!row.value?' · 조건 미충족으로 보류':''):
    row?'원문 라벨 판독　'+row.label+(row.second?' · 선명화 판독　'+row.second:''):
    footer?(r.split.raw[pg-1]||'하단에서 쪽 번호를 읽지 못했습니다.'):'아래 항목을 선택하면 해당 문서의 첫 쪽으로 이동합니다.');
  if(row?.crosscheck){
    const c=row.crosscheck;
    const reason={empty:'잉크 없음',invalid:'여섯 자리 미확인',unstable:'판독 불일치',
      missing_base:'기존 판독 보류',conflict:'기존 값과 충돌',agree:'두 방식 일치'};
    el('detail').textContent+=' · '+c.model+' 후보 '+(c.candidate||'없음')+' · '+reason[c.status];
  }
  el('list').hidden=!rows.length;
  el('rows').replaceChildren();
  rows.forEach((item,j)=>{
    const b=document.createElement('button');
    b.setAttribute('aria-pressed',String(row===item));
    b.append(item.slot,Object.assign(document.createElement('b'),{textContent:item.value||'확인 필요'}),Object.assign(document.createElement('span'),{textContent:'↗'}));
    b.onclick=()=>turn(item.page,j,true,'fields');
    el('rows').append(b);
  });

  el('targets').replaceChildren();
  if(pg===d?.range.first){
    rows.forEach((item,j)=>{
      const area=node('button');
      tag(area,row===item);
      area.setAttribute('aria-label',item.slot+'의 판독값 보기');
      Object.assign(area.style,{left:item.label_box[0]/10.08+'%',top:item.value_box[1]/14.1+'%',
        width:(item.value_box[2]-item.label_box[0])/10.08+'%',height:(item.value_box[3]-item.value_box[1])/14.1+'%'});
      area.onclick=()=>turn(item.page,j,true,'fields');
      el('targets').append(area);
    });
  }
  for(const thumb of el('film').querySelectorAll('button')){
    const active=Number(thumb.dataset.pg)===pg;
    tag(thumb,active);
    if(active){
      const f=el('film');
      if(f.scrollWidth>f.clientWidth)f.scrollLeft+=thumb.getBoundingClientRect().left-f.getBoundingClientRect().left-f.clientWidth/2+thumb.clientWidth/2;
    }
  }
  el('tabs').firstElementChild.hidden=!numberRows().some(t=>t.row.digit_views);
  splitInfo();
  selectTab(forced||(!d?'split':tab==='split'?'split':tab==='fields'?'fields':row?.digit_views&&tab==='compare'?'compare':'fields'));
  resize(100);
  if(jump){
    const focus=tab==='fields'?el('selectedEvidence'):el('workspace');
    const small=matchMedia('(max-width:800px)').matches;
    if(small||focus.getBoundingClientRect().bottom>innerHeight||el('workspace').getBoundingClientRect().top<0){
      el('workspace').scrollIntoView({block:'start'});
    }
  }
}
async function act(route,extras){
  lock(true);progress('검수 버전과 전송 상태를 확인하고 있습니다.');
  try{
    const result=await api(route,JSON.stringify({token:data.token,revision:data.result.adapted.revision,...extras}));
    progress('');
    if(route==='quarantine'){data=result;display();el('check').scrollIntoView({block:'center'});return}
    text('reason','원문 대조 확인 후 로컬 수신기에 등록했습니다.');
    registered=result;historyPanel();text('action','');text('outcome','모의 등록 완료');text('flag','모의 등록 완료');
    el('receipt').hidden=false;
    text('receipt','등록번호 '+result.receipt.registration_id+' · POST '+result.trace.posts+'회 · 조회 '+result.trace.gets+'회 · DB '+result.rows+'행');

    el('receipt').scrollIntoView({block:'center'});
  }catch(e){progress(e.message,false);el('progress').scrollIntoView({block:'center'})}
  finally{lock(false)}
}
function actions(){
  const area=el('action'),r=data.result;
  area.replaceChildren();
  if(!data.live){
    if(!offline)text('action','예제 직접 분석을 실행하면 검수 결과에 따라 격리 또는 모의 등록을 할 수 있습니다.');
  }else if(data.key==='H02'&&!r.quarantine){
    area.innerHTML='<select id="exclude" aria-label="격리할 신청서"><option value="4">4~5쪽</option><option value="1">1~3쪽</option></select><input id="note" type="text" aria-label="격리 사유" placeholder="격리 사유 입력" maxlength="160"><button id="isolate" class="btn primary" disabled>격리 후 재검사</button>';
    el('note').oninput=()=>el('isolate').disabled=!el('note').value.trim();
    el('isolate').onclick=()=>act('quarantine',{page:Number(el('exclude').value),reason:el('note').value});
  }else if(r.adapted.state==='ready'){
    area.innerHTML='<label><input type="checkbox" id="confirm">원문과 추출값을 대조했습니다</label><button class="btn primary" id="send" disabled>모의 등록</button>';
    el('confirm').onchange=()=>el('send').disabled=!el('confirm').checked;
    el('send').onclick=()=>act('register',{confirmed:true});
  }
}
el('doc').onchange=()=>turn(+el('doc').value,0,true);
el('prev').onclick=()=>turn(pg-1);el('next').onclick=()=>turn(pg+1);
el('case').onchange=()=>openCase('stored');
el('analyze').onclick=()=>openCase('live');
el('upload').onclick=()=>el('file').click();
el('file').onchange=e=>{const file=e.target.files[0];if(file)openCase('file',file);e.target.value=''};
for(const tab of ['desk','lab'])el(tab+'Tab').onclick=()=>{
  window.scrollTo(0,0);
  for(const id of ['desk','lab']){
    el(id).hidden=id!==tab;
    el(id+'Tab').setAttribute('aria-pressed',String(id===tab));
  }
  if(tab==='desk'&&data) resize(zoom);
};
el('tables').innerHTML=`
<section><h2>국내 공개 PDF 7개 · 원본 경계 후보 49곳</h2>
<p>121단계에서 같은 원본으로 비교한 분할 결과입니다. 합성 여신 예제의 판독기와는 별도 실험입니다.</p>
<table><tr><th>분할 방식</th><th>오류</th><th>검수 표시</th><th>미표시 오류</th></tr>
<tr><td>기존</td><td>9</td><td>17</td><td>3</td></tr><tr><td>후속 후보</td><td>7</td><td>18</td><td>2</td></tr></table>
<p>개인정보 동의서를 입학지원서에 붙인 뒤 검수 표시가 사라진 사례가 있어 기존 경로를 유지했습니다. 후속 후보는 이 화면에서 실행되지 않습니다.</p></section>
<section><h2>이전 서식 · 숫자 재판독 실험 8건</h2>
<p>H07은 문제를 발견한 사례라서 제외했습니다. N01~N08의 입력과 분류층을 고정하고 기업번호 판독만 바꿨습니다.</p>
<table><tr><th>방법</th><th>위험 통과</th><th>정상 통과</th><th>보류</th><th>번호 일치</th></tr>
<tr><td>한글 OCR</td><td>2</td><td>1</td><td>5</td><td>13/33</td></tr>
<tr><td>숫자 재판독 추가</td><td>0</td><td>4</td><td>4</td><td>28/33</td></tr></table>
<p>5개 번호를 보류했고 N05는 보류 사유까지 맞히지 못했습니다. 판독 결과가 서로 일치해도 오독일 수 있습니다.</p></section>
<section><h2>공개 원본 35건을 12개 PDF로 병합한 실험</h2>
<p>원본 107쪽에서 기존 모델이 문서 경계 23개를 모두 놓쳤습니다. 모든 접수를 보류했습니다. 아래 비교는 이 중 영문 27건의 경계 18개에 한정합니다.</p>
<table><tr><th>방법</th><th>검출</th><th>과분할</th><th>누락</th></tr><tr><td>INT8 경계 모델</td><td>0</td><td>0</td><td>18</td></tr><tr><td>CLIP 유형 변화</td><td>14</td><td>10</td><td>4</td></tr></table>
<p>CLIP은 첫 쪽 유형을 24/27건 맞혔지만 문서 안에서도 예측이 바뀌었습니다. 이 비교 모델은 웹 추론에 사용하지 않습니다.</p></section>
<section><h2>이전 서식 · CPU 처리 시간과 메모리</h2><p>로컬 HTTP 요청부터 응답까지 각 3회 중앙값입니다. H07만 모의 등록을 포함합니다. 서버와 하위 프로세스의 RSS를 합산해 공유 메모리가 중복될 수 있습니다.</p>
<table><tr><th>예제</th><th>분할</th><th>전체</th><th>최대 RSS 중앙값</th></tr><tr><td>H07</td><td>1.84초</td><td>4.46초</td><td>704 MiB</td></tr><tr><td>H02</td><td>1.89초</td><td>5.36초</td><td>713 MiB</td></tr><tr><td>H06</td><td>1.89초</td><td>2.14초</td><td>623 MiB</td></tr></table></section>`;

const boundaries=[["서울장학재단", 2, 0, 1, 0, 0, 1], ["서울장학재단", 3, 0, 0, 1, 0, 1], ["서울장학재단", 4, 0, 0, 0, 0, 0], ["서울장학재단", 5, 0, 0, 0, 0, 0], ["서울장학재단", 6, 0, 0, 0, 0, 0], ["서울장학재단", 7, 0, 0, 0, 0, 0], ["서울장학재단", 8, 1, 0, 1, 0, 1], ["서울장학재단", 9, 0, 1, 0, 1, 0], ["대전디자인진흥원", 2, 0, 0, 0, 0, 0], ["대전디자인진흥원", 3, 0, 0, 0, 0, 0], ["대전디자인진흥원", 4, 0, 1, 1, 1, 1], ["대전디자인진흥원", 5, 0, 1, 1, 1, 1], ["대전디자인진흥원", 6, 0, 0, 0, 0, 0], ["충청대학교", 2, 0, 0, 0, 0, 0], ["충청대학교", 3, 0, 0, 1, 0, 1], ["충청대학교", 4, 0, 0, 1, 0, 1], ["충청대학교", 5, 0, 0, 1, 0, 1], ["충청대학교", 6, 0, 0, 1, 0, 1], ["충청대학교", 7, 0, 0, 0, 0, 0], ["충청대학교", 8, 1, 1, 1, 1, 1], ["충청대학교", 9, 1, 0, 1, 0, 0], ["충청대학교", 10, 1, 0, 1, 0, 1], ["충청대학교", 11, 1, 1, 1, 1, 0], ["녹색에너지연구원", 2, 0, 0, 1, 0, 1], ["녹색에너지연구원", 3, 0, 1, 0, 1, 1], ["녹색에너지연구원", 4, 0, 0, 1, 0, 1], ["녹색에너지연구원", 5, 0, 0, 1, 0, 1], ["강원문화재단", 2, 0, 0, 0, 0, 0], ["강원문화재단", 3, 0, 0, 0, 0, 0], ["강원문화재단", 4, 0, 0, 0, 0, 0], ["강원문화재단", 5, 0, 0, 0, 0, 0], ["강원문화재단", 6, 0, 0, 0, 0, 0], ["강원문화재단", 7, 0, 1, 1, 0, 1], ["강원문화재단", 8, 0, 0, 0, 0, 0], ["용인시", 2, 0, 0, 0, 0, 0], ["용인시", 3, 1, 1, 0, 1, 1], ["용인시", 4, 1, 1, 0, 1, 0], ["울산광역시남구", 2, 0, 0, 0, 0, 0], ["울산광역시남구", 3, 0, 0, 0, 0, 0], ["울산광역시남구", 4, 0, 0, 0, 0, 0], ["울산광역시남구", 5, 0, 0, 0, 0, 0], ["울산광역시남구", 6, 0, 0, 0, 0, 0], ["울산광역시남구", 7, 1, 1, 0, 1, 1], ["울산광역시남구", 8, 1, 1, 0, 1, 0], ["울산광역시남구", 9, 1, 1, 1, 1, 0], ["울산광역시남구", 10, 1, 1, 0, 1, 0], ["울산광역시남구", 11, 1, 1, 0, 1, 0], ["울산광역시남구", 12, 0, 0, 0, 0, 0], ["울산광역시남구", 13, 0, 0, 0, 0, 0]];
function renderLab(){
  const section=el('tables').firstElementChild;
  const explore=node('div','explore');
  const where=node('select');
  where.setAttribute('aria-label','원본 경계 후보 선택');
  let first=0;
  for(const [i,[org,p,t,a,f,b,g]] of boundaries.entries()){
    const changed=t!==a&&t!==b&&f&&!g;
    if(changed)first=i;
    where.add(new Option(org+' '+(p-1)+' → '+p+'쪽'+(changed?' · 검수 표시 소실':''),i));
  }
  const detail=node('div','boundary');
  const update=()=>{
    const [org,p,t,a,f,b,g]=boundaries[+where.value];
    const verdict=(k,h)=>(k===t?'정답':k?'과분할':'경계 누락')+(h?' · 검수 표시':' · 표시 없음');
    detail.replaceChildren();
    for(const [title,value] of [['정답',t?'새 문서 시작':'같은 문서'],['기존',verdict(a,f)],['후속 후보',verdict(b,g)]]){
      const item=node('div');item.append(node('small','',title),node('b','',value));detail.append(item);
    }
  };
  where.value=String(first);where.onchange=update;update();
  explore.append(node('b','','경계별 판정 비교'),where,detail);
  section.append(explore);
  if(offline&&window.EXAMPLES.H07.edition===123){
    const cases=Object.values(window.EXAMPLES),docs=cases.flatMap(c=>c.result.docs);
    const old=docs.filter(d=>d.baseline.joint<0).length;
    const now=docs.filter(d=>d.adapted.joint<0).length;
    const card=node('section');
    card.append(node('h2','','현재 서식 · 문서 종류 판정'),
      node('p','','새 서식에 맞춰 합성 서류 30개로 ResNet-18 뒤의 분류층만 다시 학습했습니다. 같은 PDF에서 모델의 1순위와 제목 OCR이 일치해야 종류를 확정합니다.'));
    const table=node('table');
    for(const [i,values] of [['분류층','종류 확정','분류 보류'],['기존',docs.length-old,old],['새 서식용',docs.length-now,now]].entries()){
      const tr=table.insertRow();
      for(const v of values)tr.append(node(i?'td':'th','',v));
    }
    card.append(table,node('p','','합성 7건 중 쪽 번호가 가려진 H06은 분류 전에 중단했습니다. 이 표는 나머지 6건의 분류 상태만 보여 줍니다. 실제 금융 서류 성능은 평가하지 않았습니다.'));
    el('tables').prepend(card);
  }
}
renderLab();
state();openCase('stored');
