'use strict';
const el=id=>document.getElementById(id);
const text=(id,value)=>{el(id).textContent=value};
const offline=!!window.EXAMPLES;
const names={H02:'가상 누리',H07:'가상 기린',N05:'가상 다리',H06:'가상 샘물',H03:'가상 다온',N08:'가상 보람',N01:'가상 한빛'};
const topics={H02:'중복 신청서',H07:'기업번호 재판독',N05:'등록증 대조',H06:'가려진 쪽 번호',H03:'증명서 유효기간',N08:'매출액 단위',N01:'정상 접수'};
const types=['여신 신청서','사업자등록증','재무제표','납세증명서','거래내역서'];
const messages={'field:company':'신청서와 등록증의 상호 또는 기업번호를 확인하세요.','field:tax':'증명서가 신청일 전에 만료됐습니다.','field:holder':'예금주가 일치하지 않습니다.','field:sales':'매출액에 단위가 없습니다.','field:account_id':'거래내역서의 기업번호를 확인하세요.','field:financial_id':'재무제표의 기업번호를 확인하세요.',footer:'쪽 번호를 확인할 수 없습니다.',external:'지원 양식 밖의 PDF입니다. 경계 후보만 표시합니다.','duplicate:application':'여신 신청서 두 건이 섞여 있습니다.'};
const paths={
 alert:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0M12 7v6m0 4v.1',
 pause:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0M9 12h6',
 locate:'M3 9V5q0-2 2-2h4m6 0h4q2 0 2 2v4M3 15v4q0 2 2 2h4m6 0h4q2 0 2-2v-4M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',

 down:'M6 9l6 6 6-6',prev:'M15 6l-6 6 6 6',next:'M9 6l6 6-6 6',close:'M6 6l12 12M6 18L18 6',
 save:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',more:'M5 12h.1m6.9 0h.1m6.9 0h.1',
 paper:'M6 2h8l5 5v15H5V2h1m8 0v6h5M9 12h6m-6 4h5',
 open:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',check:'M5 12l5 5L20 7',
 warning:'M12 4 2 21h20L12 4zm0 6v4m0 3v.1',
 review:'M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5M3 12h18',
 gallery:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zm11 0h7v7h-7z',
 log:'M3 12a9 9 0 1 0 2-6l-2 2m0-5v5h5m4-1v6l3 2',spark:'M12 2Q11 11 2 12q9 1 10 10 1-9 10-10Q13 11 12 2Z',
 copy:'M8 3h13v14H8zM4 7H3v14h13v-1',
 folder:'M3 6h7l2 3h9v11H3zM3 12h18',
 minus:'M5 12h14',plus:'M5 12h14M12 5v14', split:'M4 12h4q3 0 4-4t4-4h4m-4 12 4 4-4 2M8 12q3 0 4 4t4 4h4M17 2l3 2-3 4',
 pin:'M6 4h12l-2 2v5l3 3H5l3-3V6zM12 14v7',retry:'M4 12a8 8 0 1 0 2-5L4 9m0-6v6h6',
 bank:'M3 9 12 3l9 6H3zm3 3v6m6-6v6m6-6v6M3 21h18',
 shield:'M12 2 4 5v6q0 7 8 11 8-4 8-11V5zM8 12l3 3 5-6'
};
const icon=k=>'<svg viewBox="0 0 24 24" aria-hidden="true" class="ic icon-'+k+'"><path d="'+paths[k]+'"/></svg>';
function node(tag,cls,value){
  const n=document.createElement(tag);n.className=cls||'';
  if(value!=null)n.textContent=value;return n;
}
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=(a,b)=>a===b?a+'쪽':a+'–'+b+'쪽';
const range=d=>fmt(d.range.first,d.range.last);
const kind=d=>types[d?.adapted.joint]||'미확정';
const row=(d,k)=>d?.rows.find(r=>r.slot===k);
const btn=(act,label,cls='',extra='')=>`<button data-act="${act}" class="${cls}" ${extra}>${label}</button>`;
const tool=(act,name,i)=>btn(act,icon(i),'tool',`aria-label="${name}" title="${name}"`);
let data,busy=false,ready=false,view='review',field='상호',choice=4,registered,pg=1,focusRow=null,scale=100;
let galleryPage=1,modalType='',prior=null;
const findDoc=n=>data.result.docs.find(d=>n>=d.range.first&&n<=d.range.last);
const stepNames={review:'서류 검수',gallery:'전체 서류',log:'처리 이력'};
async function api(path,body,raw=false){
  const r=await fetch('/'+path,body===undefined?{}:{method:'POST',headers:{'X-Review':'local'},body});
  if(!r.ok)throw Error((await r.json()).error||'요청 실패');
  return raw?r.arrayBuffer():r.json();
}
function progress(msg,active){
  busy=active;el('loading').hidden=!msg;text('loading',msg);
  el('loading').className=busy?'busy':'';
  el('scene').inert=busy;el('nav').inert=busy;el('cases').disabled=busy;
  el('save').disabled=busy||!data;el('more').disabled=busy;
}
async function state(){
  if(offline)return;
  const n=el('runtime');n.hidden=false;n.textContent='CPU 모델을 준비하고 있습니다. 저장된 예제를 먼저 확인하세요.';
  try{
    const {status}=await api('state');
    if(status==='loading')return setTimeout(state,850);
    ready=status==='ready';n.hidden=ready;
    if(!ready)n.textContent='모델 준비 실패 · 저장된 예제만 볼 수 있습니다.';
  }catch{n.textContent='로컬 분석 서버에 연결할 수 없습니다.'}
}
async function loadCase(key,file,live=false){
  if(busy)return;
  dismiss();
  const token=data?.token;
  data=null;registered=null;prior=null;view='review';field='상호';choice=4;
  el('scene').className='';el('scene').replaceChildren();el('nav').replaceChildren();text('mode','');text('cases','접수 예제');
  progress(live?'CPU에서 쪽 번호와 문서 경계를 분석하고 있습니다.':'접수 서류를 열고 있습니다.',true);
  try{
    if(token)await api('clear',JSON.stringify({token})).catch(()=>{});
    if(file&&file.size>25*1024**2)throw Error('PDF는 25 MiB까지만 열 수 있습니다.');
    if(!live)data=offline?structuredClone(window.EXAMPLES[key]):await api('example/'+key);
    else data=await api('analyze',file?await file.arrayBuffer():await api('pdf/'+key,undefined,true));
    focusStart();progress('',false);render();
  }catch(e){data=null;progress(e.message+' 다른 예제를 선택하거나 파일을 다시 열어 주세요.',false)}
}
function render(){
  const key=data.key,r=data.result;
  el('cases').innerHTML=(names[key]||'외부 PDF')+icon('down');
  el('mode').textContent=(key==='external'?'외부 PDF':'합성 예제')+' · '+(data.live?'직접 분석':'저장 결과');
  el('nav').innerHTML=Object.entries(stepNames).map(([k,s])=>btn('view:'+k,icon(k)+s+
    (k==='gallery'?'<small>'+data.pages.length+'</small>':''),'',`aria-pressed="${view===k}"`)).join('');
  el('scene').className='screen-'+view;
  if(view==='review')review(r);
  if(view==='gallery')gallery(r);
  if(view==='log')log(r);
}
function mark(r,full=false){
  const [x,y]=r.label_box,[,,x2,y2]=r.value_box;
  return `<i class="marker ${full?'full':''}" style="left:${x/10.08}%;top:${y/14.1}%;width:${(x2-x)/10.08}%;height:${(y2-y)/14.1}%"></i>`;
}
const mainTitle=(t,p,tools='')=>`<section class="intro"><div><h1>${t}</h1><p>${p}</p></div>${tools}</section>`;
const focusDefaults={
  H02:[4,'상호'],H03:[9,'만료일'],N05:[4,'상호'],H06:[6,''],N08:[5,'매출액']
};
function focusStart(){
  reading=false;
  [pg,field]=focusDefaults[data.key]||[1,'기업번호'];
  if(data.result.quarantine)pg=data.result.quarantine.page===4?1:4;
  view='review';
}
function recordAt(n,slot){
  const d=findDoc(n);
  return d?.range.first===n?row(d,slot):null;
}
// Coordinates and numeric strings are from the PDF readback. Row names follow the fixed template.
const statement=n=>data?.result?.ledger?.[n];
function statementIndex(n){
  const t=statement(n);
  if(!t)return null;
  const m=/^cell-(\d+)-(\d+)$/.exec(field);
  return m&&t.rows[+m[1]]?.[+m[2]]?[+m[1],+m[2]]:
    t.kind===4?[0,2]:[[6,0],[8,0],[13,0]][t.offset-1];
}
function statementBox(n){
  const index=statementIndex(n);
  if(!index)return null;
  const [i,j]=index;
  const box=statement(n).rows[i][j].box;
  return {label_box:box,value_box:box};
}
// Crop the original day and description. They are not predictions or generator strings.
function proofStrip(row){
  const y=row[0].box[1]-7;
  return '<span class="posting" style="background-position:8.54% '+(100*y/(1410-66))+'%"></span>';
}
function reconcile(t,i){
  const [out,credit,end]=t.rows[i];
  const before=i?t.rows[i-1][2].value:t.opening.value;
  const prev=statement(pg-1);
  if(!i&&t.offset>1&&(before===null||prev?.rows.at(-1)[2].value!==before))
    return '<b>확인 필요</b><span>앞쪽 잔액과 이월액 대조</span>';
  const debit=credit.dash, amount=debit?out.value:credit.value;
  if(out.dash===credit.dash||[before,amount,end.value].some(v=>v==null||v<0))
    return '<b>확인 필요</b><span>금액 판독 보류</span>';
  const valid=before+(debit?-amount:amount)===end.value;
  const won=x=>x.toLocaleString('ko-KR');
  return '<b>'+t.labels[i]+'번 · '+(debit?'출금':'입금')+' 후 잔액 '+(valid?'일치':'확인 필요')+'</b><span>'+
    won(before)+(debit?' − ':' + ')+won(amount)+(valid?' = ':' ≠ ')+won(end.value)+'원</span>';
}
function statementPanel(t){
  const bank=t.kind===4;
  const [i,j]=statementIndex(pg);
  const fmtNum=n=>n===null?'보류':n.toLocaleString('ko-KR');
  const siblings=Object.keys(data.result.ledger).filter(n=>statement(n).kind===t.kind);
  const nav=(bank?btn('cover:'+(pg-t.offset),'계좌 정보','ledgerTab'):'')+siblings.map(n=>btn('sheet:'+n,bank?(statement(n).offset*10-9)+'–'+(statement(n).offset*10)+'번':statement(n).title,
    'ledgerTab','aria-pressed="'+(+n===pg)+'"')).join('');
  const rows=t.rows.map((row,x)=>{
    const label=bank?t.labels[x]:t.labels[x].replace(/^[Ⅰ-Ⅹ]+\. /,'');
    const vals=row.map((c,y)=>{
      const active=x===i&&y===j;
      const value=c.dash?'–':c.value===null?'보류':c.raw;
      return '<td>'+btn('number:'+x+':'+y,esc(value),'numCell',
        'aria-pressed="'+active+'" aria-label="'+esc(label)+' '+(bank?['출금','입금','잔액']:['당기','전기'])[y]+' '+esc(value)+' 원문"')+'</td>';
    }).join('');
    const group=bank?'':/^([Ⅰ-Ⅹ]+\. )/.test(t.labels[x])||[6,11,14,15].includes(x)&&t.offset===1?'major':'minor';
    const head=bank?btn('number:'+x+':2',proofStrip(row),'postingBtn','aria-label="'+label+'번 거래 원문과 잔액"'):esc(label);
    return '<tr class="'+group+'"><th scope="row">'+head+'</th>'+vals+'</tr>';
  }).join('');
  const titles=bank?['거래일시 · 적요','출금','입금','잔액']:['계정과목','당기 · 2025','전기 · 2024'];
  let verify='';
  if(!bank){
    const vs=t.rows.map(row=>row[j].value);
    const [caption,a,b,c,op]=[
      ['자산 = 부채 + 자본',6,11,14,1],['영업이익 = 매출총이익 − 판매비와관리비',8,2,3,-1],
      ['기말 현금 = 기초 현금 + 순증가액',13,12,11,1]
    ][t.offset-1];
    const valid=[a,b,c].every(k=>vs[k]!=null)&&vs[a]===vs[b]+op*vs[c];
    verify='<b>'+(j?'전기':'당기')+' · '+caption+'</b><span>'+[vs[a],'=',vs[b],op===1?'+':'−',vs[c]].map(v=>typeof v==='string'?v:fmtNum(v)).join(' ')+(valid?'　✓':'　확인 필요')+'</span>';
  }else{
    const ok=t.rows.every(([a,b])=>a.dash!==b.dash&&(a.dash?b:a).value!=null);
    const sum=col=>fmtNum(t.rows.reduce((s,row)=>s+(row[col].value??0),0));
    verify=ok?'<b>이 페이지 합계</b><span>출금 '+sum(0)+'원　입금 '+sum(1)+'원</span>':'읽지 못한 칸이 있어 합계를 보류합니다.';
  }
  return '<section class="ledgerView">'+btn('return',''+icon('prev')+'접수 검수로 돌아가기','return')+
    '<div class="financialTitle"><h1>'+esc(t.title)+'</h1><span>'+pg+'쪽 · 단위 '+(bank?'원':'천원')+'</span></div>'+
    '<div class="ledgerTabs">'+nav+'</div>'+
    (bank?'<div class="calc reconciliation" aria-live="polite">'+proofStrip(t.rows[i])+reconcile(t,i)+'</div>':'')+'<div class="ledgerScroll"><table class="accountGrid '+(bank?'bank':'')+'"><thead><tr>'+
    titles.map(title=>'<th>'+title+'</th>').join('')+'</tr></thead><tbody>'+rows+'</tbody></table></div>'+
    '<div class="calc">'+verify+'</div><p class="caption">금액은 숫자 OCR로 읽고 '+(bank?'거래일시와 적요는 원문 이미지입니다.':'계정과목은 서식 순서로 표시했습니다.')+' 금액을 선택하면 원문 칸이 열립니다.</p></section>';
}
function jumpStatement(n){
  if(!statement(n))return;
  view='review';pg=Number(n);field='';render();window.scrollTo(0,0);
}
// A cover can be inspected independently of the packet-level decision.
let reading=false;
function openCover(n){
  const doc=findDoc(n);
  if(!doc?.rows.length)return;
  reading=true;
  const first=['상호','상호','매출액','만료일','예금주'][doc.adapted.joint];
  field=row(doc,first)?.slot||doc.rows[0].slot;
  view='review';pg=doc.range.first;
  dismiss();render();window.scrollTo(0,0);
}
function coverPanel(d){
  const k=d.adapted.joint,first=d.range.first;
  const tabs=[];
  for(let i=first;i<=d.range.last;i++){
    const cap=i===first?['신청인 현황','등록 사항','결산 요약','증명 내역','계좌 정보'][k]:
      k===0?(i===first+1?'여신 조건':'자금 계획'):k===4?'거래 '+(i-first):pageTitle(i);
    tabs.push(btn('sheet:'+i,esc(cap),'ledgerTab','aria-pressed="'+(pg===i)+'"'));
  }
  const tips=[
    '기업번호는 접수처가 부여한 대조용 번호입니다. 자금 용도와 상환 조건은 신청서 원문에서 확인하세요.',
    '아래쪽 기업번호는 접수처 대조용입니다. 사업자등록번호와 법인등록번호는 견본에서 가렸습니다.',
    '요약의 매출액은 백만원, 본표는 천원 단위입니다. 단위가 없는 값은 확인이 필요합니다.',
    '발급일과 만료일은 원문에 기재된 날짜입니다. 접수일에 유효한지 확인하세요.',
    '거래내역을 선택하면 출금·입금과 거래 후 잔액을 확인할 수 있습니다.'
  ];
  const rows=d.rows.slice().sort((a,b)=>a.value_box[1]-b.value_box[1]);
  const extra=pg===first?'':pg===first+1?'여신 과목과 상환 방식, 상환 재원을 원문에서 확인하세요.':
    '자금 집행 예정표에서 항목별 합계와 신청금액을 대조하세요.';
  return '<section class="ledgerView coverView">'+btn('return',icon('prev')+'접수 검수로 돌아가기','return')+
    '<div class="financialTitle"><h1>'+esc(pageTitle(pg))+'</h1><span>'+pg+'쪽</span></div>'+
    (tabs.length>1?'<div class="ledgerTabs">'+tabs.join('')+'</div>':'')+
    (extra?'<p class="note">'+extra+'</p>'+btn('cover:'+first,'첫 쪽 추출값 보기','soft'):
      listRows(rows.map(r=>[pg,r.slot]))+'<p class="note">'+tips[k]+'</p>')+
    '<div class="next">'+btn('view:gallery','전체 서류','soft')+btn('open:'+pg,'원문 확대'+icon('open'),'primary')+'</div></section>';
}

function openSection(){
  if(!data)return;
  const code={'#application':0,'#business':1,'#closing':2,'#tax':3,'#statement':4}[location.hash];
  if(code!==undefined){
    const doc=data.result.docs.find(d=>d.adapted.joint===code);
    if(doc)openCover(doc.range.first);
    return;
  }
  const wanted={'#financial':2,'#account':4}[location.hash];
  if(!wanted||!data)return;
  const page=Object.keys(data.result.ledger||{}).find(n=>statement(n).kind===wanted);
  if(page){reading=true;dismiss();jumpStatement(page)}
}
window.addEventListener('hashchange',openSection);

function pageTitle(n){
  if(statement(n))return statement(n).title;
  const d=findDoc(n);
  if(!d)return data.key==='external'?'외부 PDF':'분할 검토';
  return kind(d)+(data.key==='H02'&&d.adapted.joint===0?(d.range.first===1?' A':' B'):'');
}
function paperViewer(){
  const footer=data.key==='H06'&&pg===6;
  const target=statementBox(pg)||recordAt(pg,field);
  const count=data.pages.length;
  const anchor=target?(target.label_box[1]+target.value_box[3])/28.2:footer?93:28;
  const strip=data.pages.map((src,i)=>{
    const n=i+1,d=findDoc(n);
    const start=d&&n===d.range.first&&n>1;
    return btn('sheet:'+n,`<img alt="" src="${src}"><span>${n}</span>`,start?'thumb start':'thumb',
      `aria-pressed="${pg===n}" title="${pageTitle(n)} · ${n}쪽" aria-label="${pageTitle(n)} ${n}쪽"`);
  }).join('');
  return `<section class="viewer" aria-label="PDF 원문">
   <div class="viewerBar">
     ${btn('view:gallery',icon('gallery')+pageTitle(pg)+icon('down'),'switchDoc','title="전체 서류에서 선택"')}
     <div class="pager">${tool('flip:-1','이전 쪽','prev')}<span><b>${pg}</b> / ${count}</span>${tool('flip:1','다음 쪽','next')}</div>
     <div class="zoomTools">${tool('open:'+pg,'원문 확대 및 판독 근거','open')}</div>
   </div>
   <div class="canvas">
     <button class="sheet" data-act="open:${pg}" aria-label="${pg}쪽 원문과 판독 근거 확대" style="--anchor:${anchor}%">
       <span class="paper"><img alt="${pageTitle(pg)} ${pg}쪽" src="${data.pages[pg-1]}">
       ${target?mark(target):footer?'<i class="marker" style="top:90%;left:75%;width:22%;height:7%"></i>':''}</span>
     </button>
   </div>
   <div class="film" aria-label="원문 쪽 선택">${strip}</div>
  </section>`;
}
function linkCell(n,slot,label){
  const r=recordAt(n,slot);
  const selected=n===pg&&field===slot;
  return btn('cite:'+n+':'+slot,esc(label??(r?.value||'판독 보류'))+icon('locate'),'cite',
    `aria-pressed="${selected}" aria-label="${n}쪽 ${slot} ${esc(r?.value||'판독 보류')} 원문"`);
}
function compare(a,b){
  const codes=['상호','기업번호','대표자'];
  const lines=codes.map(slot=>{
    const x=recordAt(a,slot)?.value,y=recordAt(b,slot)?.value;
    const status=!x||!y?'hold':x!==y?'diff':'ok';
    const label={diff:'불일치',hold:'판독 보류',ok:'일치'}[status];
    return `<div class="line ${status}"><span>${slot}</span>${linkCell(a,slot)}${linkCell(b,slot)}
      <span class="signal" role="img" title="${label}" aria-label="${label}">${icon({diff:'alert',hold:'pause',ok:'check'}[status])}</span></div>`;
  }).join('');
  const col=n=>btn('cite:'+n+':상호',pageTitle(n).replace('여신 ','')+' <small>'+n+'쪽</small>');
  const id=recordAt(pg===b?b:a,'기업번호');
  const readings=id?.digit_views;
  return `<div class="matrix">
    <div class="line labels"><span>항목</span>${col(a)}${col(b)}</div>${lines}
   </div>
   <div class="hint">${icon('locate')}<span>${field==='기업번호'&&readings?
    (pg===b?'등록증':'신청서')+' 숫자 판독　'+readings.map(v=>esc(v||'미인식')).join(' / ')+(id.value?'':'　· 불일치로 보류'):
    '값을 선택하면 원문에서 해당 위치를 확인할 수 있습니다.'}</span></div>`;
}
function heading(title,desc,ok=false){
  return `<div class="lead"><div class="eyebrow"><span class="flag ${ok?'ok':''}">${icon(ok?'check':'alert')}${ok?'검사 통과':'검수 필요'}</span>
   <span>${data.key==='external'?'외부 PDF':'접수 '+esc(data.key)}</span></div>
    <h1>${title}</h1><p>${desc}</p></div>`;
}
function duplicate(){
  const radios=[1,4].map(n=>{
    const d=findDoc(n),active=choice===n;
    return btn('choose:'+n,`<i></i><strong>신청서 ${n===4?'B':'A'}</strong><small>${range(d)}</small>
      <span>${esc(row(d,'상호').value||'판독 보류')}</span>`,'pick',`aria-pressed="${active}"`);
  }).join('');
  const title=choice===4?'상호와 대표자가 다릅니다':'신청서 A는 등록증과 일치합니다';
  const desc=choice===4?'접수된 신청서 두 건 중 한 건이 사업자등록증과 일치하지 않습니다.':
    'A를 분리하면 상호가 다른 신청서 B가 남아 등록이 보류됩니다.';
  return heading(title,desc)+
    compare(choice,6)+`<section class="decide"><h2>분리할 신청서</h2><div class="choices">${radios}</div>
    ${btn('separate',icon('split')+'신청서 '+(choice===4?'B':'A')+' 분리 후 재검사','primary')}
    <p>선택한 서류는 별도 보관하고 나머지 서류만 다시 검사합니다.</p></section>`;
}
function listRows(entries){
  return '<div class="facts">'+entries.map(([n,k,label])=>`<div><span>${esc(label||k)}<small>${n}쪽</small></span>${linkCell(n,k)}</div>`).join('')+'</div>';
}
function details(r){
  const a=r.adapted,k=data.key,q=r.quarantine,ok=a.state==='ready';
  let title,desc,body='';
  if(q){
    const keep=q.page===4?1:4;
    title=ok?'남은 다섯 서류가 일치합니다':'상호가 일치하지 않습니다';
    desc=range(findDoc(q.page))+' 신청서를 분리했습니다. '+(ok?'가상 누리의 서류가 검사를 통과했습니다.':'남은 신청서와 등록증의 상호를 확인해 주세요.');
    body=compare(keep,6)+listRows([[keep,'신청금액']])+
      '<p class="note">'+(data.live?'로컬 재검사 완료':'선택에 따른 저장 결과 · 전송 없음')+'</p>';
  }else if(k==='N05'){
    title='등록증의 상호와 대표자가 다릅니다';
    desc='가상 다리의 신청서에 가상 바다의 등록증이 포함돼 있습니다.';
    body=compare(1,4)+'<p class="note">기업번호를 확정하지 못한 서류도 있어 등록을 보류했습니다.</p>';
  }else if(k==='H03'){
    title='신청일에 이미 만료된 증명서입니다';
    desc='증명서의 만료일과 여신 신청일을 대조해 주세요.';
    body=listRows([[1,'신청일'],[9,'발급일'],[9,'만료일']]);
  }else if(k==='H06'){
    title='6쪽의 쪽 번호가 가려져 있습니다';
    desc='재무제표의 연속성을 확인할 수 없어 분류와 추출을 중단했습니다.';
    body='<div class="facts">'+[5,6,7].map(n=>'<div><span>'+n+'쪽 하단</span>'+btn('sheet:'+n,esc(r.split.raw[n-1]||'판독 보류')+icon('locate'),'cite',`aria-pressed="${pg===n}"`)+'</div>').join('')+'</div>';
  }else if(k==='N08'){
    title='매출액의 단위가 누락됐습니다';
    desc='‘45’의 금액 단위를 확인할 수 없어 원화 환산을 보류했습니다.';
    body=listRows([[5,'매출액'],[5,'결산일'],[1,'신청금액']]);
  }else if(k==='external'){
    title='문서 경계를 확인해 주세요';
    desc='외부 PDF는 분할 후보만 표시합니다. 정보 추출과 등록은 차단됩니다.';
    body=btn('view:gallery',icon('gallery')+'분할 후보 '+r.split.spans.length+'개 보기','soft');
  }else{
    title=ok?'네 서류의 기업번호가 일치합니다':'기업번호를 확인해 주세요';
    desc='신청서와 증빙 서류에서 같은 항목을 두 배율로 판독했습니다.';
    const rows=r.docs.filter(d=>row(d,'기업번호'));
    const active=rows.find(d=>d.range.first===pg)||rows[0];
    const id=row(active,'기업번호');
    body=listRows(rows.map(d=>[d.range.first,'기업번호',kind(d)]))+
      (id?.digit_views?`<div class="note">${kind(active)} · 한국어 OCR　${esc(id.kor)}<br>숫자 재판독　${id.digit_views.map(v=>esc(v||'미인식')).join(' / ')}</div>`:'');
  }
  return heading(title,desc,ok)+body+'<div class="next">'+
    (q?btn('reset',icon('retry')+'다시 선택','soft'):btn('cases','다른 접수 보기','soft'))+
    btn('view:log','처리 이력'+icon('next'),'primary')+'</div>';
}
function review(r){
  const aside=statement(pg)?statementPanel(statement(pg)):reading&&findDoc(pg)?coverPanel(findDoc(pg)):data.key==='H02'&&!r.quarantine?duplicate():details(r);
  el('scene').innerHTML=`<div class="desk">${paperViewer()}<section class="panel" aria-label="검수 결과"><div class="report">${aside}</div></section></div>`;
  if(statement(pg)?.kind===4){
    document.querySelector('.ledgerView').style.setProperty('--statement','url("'+data.pages[pg-1]+'")');
  }
  document.querySelector('[data-act="flip:-1"]').disabled=pg===1;
  document.querySelector('[data-act="flip:1"]').disabled=pg===data.pages.length;
  const strip=document.querySelector('.film'),active=strip.querySelector('[aria-pressed=true]');
  strip.scrollLeft=active.offsetLeft-(strip.clientWidth-active.offsetWidth)/2;
}
function goToSheet(n,slot,action){
  if(n<1||n>data.pages.length)return;
  const panel=document.querySelector('.ledgerScroll');
  const keep=action.startsWith('number:');
  const top=keep&&panel?panel.scrollTop:0;
  pg=n;field=slot||(statement(n)?'':field||'상호');
  if(!statement(n)&&field.startsWith('cell-'))field='상호';
  const doc=reading&&findDoc(pg);
  if(doc&&!statement(pg)&&pg===doc.range.first&&!recordAt(pg,field)){
    field=(row(doc,'상호')||doc.rows[0])?.slot||'';
  }
  const old=document.querySelector('.panel').scrollTop;
  review(data.result);
  document.querySelector('.panel').scrollTop=keep||!statement(pg)?old:0;
  if(keep)document.querySelector('.ledgerScroll').scrollTop=top;
  const active=[...document.querySelectorAll('.desk [data-act]')].find(e=>e.dataset.act===action);
  active?.focus({preventScroll:true});
  if(keep||action.startsWith('cite:')||action.startsWith('sheet:')){
    const mark=document.querySelector('.sheet .marker');
    if(mark&&mark.getBoundingClientRect().top<0){
      document.querySelector('.viewer').scrollIntoView({block:'start'});
    }
  }

}

function gallery(r){
  const docs=r.docs;
  el('scene').innerHTML=mainTitle('전체 서류',data.pages.length+'쪽 · '+r.split.spans.length+(docs.length?'개 문서':'개 분할 후보')+'　원문을 선택하면 판독한 항목과 분할 근거를 볼 수 있습니다.')+
  '<div class="gallery">'+r.split.spans.map(([a,b],i)=>`<section><div class="docTitle">${icon('folder')}<b>${docs[i]?kind(docs[i]):'후보 '+(i+1)}</b><small>${fmt(a,b)}</small>${r.quarantine?.page===a?'<em>별도 보관</em>':''}${docs[i]?.rows.length?btn('cover:'+a,'추출값'+icon('next'),'coverBtn','aria-label="'+a+'쪽 추출값 보기"'):''}${docs[i]&&data.live?tool('part:'+a,'분할 PDF 저장','save'):''}</div><div class="leaves">${Array.from({length:b-a+1},(_,j)=>btn('open:'+(a+j),'<img src="'+data.pages[a+j-1]+'" alt="">'+(a+j)+'쪽'+(statement(a+j)?'<small>'+esc(statement(a+j).kind===2?statement(a+j).title:'거래 '+statement(a+j).offset)+'</small>':'<small>　</small>'),'leaf')).join('')}</div></section>`).join('')+'</div>';
}
function log(r){
  const a=r.adapted,ok=a.state==='ready',h=registered?.trace||(!data.live&&!r.quarantine?r.http:null);
  const steps=[
    ['PDF 접수',data.pages.length+'쪽 · '+(data.live?data.ms+' ms':'저장된 합성 예제')],
    ['문서 분할',r.docs.length?r.docs.length+'개 문서 · INT8 경계 모델과 쪽 번호 OCR':'경계 확정 보류'],
    ['분류 및 추출',r.docs.length?'이미지 분류와 제목 OCR · '+r.docs.reduce((n,d)=>n+d.rows.length,0)+'개 필드':'미실행'],
    ...(r.quarantine?[['신청서 분리',r.quarantine.page+'쪽부터 별도 보관 · '+r.quarantine.reason]]:[]),
    ['검사 결과',ok?'검사 통과':a.issues.map(s=>messages[s]||s).join(' ')],
    ['모의 등록',!ok?'전송 차단':h?('POST '+h.posts+'회 · 조회 '+h.gets+'회 · DB '+(registered?.rows??h.rows)+'행'+(data.live?'':' (저장 기록)')):data.live?'검수자 확인 대기':'저장된 재검사 · 전송 없음']
  ];
  el('scene').innerHTML=mainTitle('처리 이력',data.live?'로컬 CPU 분석 기록':'합성 접수 건의 저장 기록입니다. 실제 금융기관에 전송되지 않습니다.',btn('save',icon('save')+'결과 저장','soft'))+
  '<section class="log">'+steps.map(([label,info])=>'<div><b>'+label+'</b><span>'+esc(info)+'</span></div>').join('')+
  (ok&&data.live&&!registered?'<div class="register"><label><input type="checkbox" id="confirm">원문과 추출값을 대조했습니다</label>'+btn('register','모의 등록','primary','disabled id="send"')+'</div>':'')+
  (registered?'<p>모의 등록 완료　'+esc(registered.receipt.registration_id)+'</p>':'')+
  '<details><summary>판독 기록 JSON</summary><pre>'+esc(JSON.stringify(report(),null,2))+'</pre></details></section>';
  if(el('confirm'))el('confirm').onchange=e=>el('send').disabled=!e.target.checked;
}
function report(){
  return {key:data.key,edition:data.edition,mode:data.live?'local':'stored',result:data.result,registration:registered||undefined};
}
function download(blob,name){
  const a=node('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),2500);
}
function restoreTables(){
  if(el('inside').contains(el('tables'))){
    el('tables').hidden=true;document.body.append(el('tables'));
  }
}
el('popup').onclose=restoreTables;
function dismiss(){
  restoreTables();
  el('popup').close();el('inside').replaceChildren();modalType='';
}
function popup(type,title,content){
  const p=el('popup');
  modalType=type;p.className=type;text('popupTitle',title);
  el('inside').innerHTML=content;
  if(!p.open)p.showModal();
  p.scrollTop=0;
}
function showCases(){
  popup('choose','접수 건 선택',Object.keys(names).map(k=>btn('case:'+k,`<span>${names[k]}</span><small>${topics[k]}</small>${k===data?.key?icon('check'):''}`,'lineItem',`data-key="${k}"`)).join('')+'<p class="info">합성 예제 7건 · 저장된 판독 결과</p>');
}
function menu(){
  popup('choose','검수 도구',(data?btn('save','결과 저장','lineItem'):'')+(!offline?btn('live','예제 직접 분석','lineItem',ready&&names[data?.key]?'':'disabled')+btn('upload','PDF 불러오기','lineItem',ready?'':'disabled'):'')+
    btn('cases','다른 접수 선택','lineItem')+btn('lab','실험 기록','lineItem')+
    '<p class="info">'+(offline?'합성 서류와 미리 실행한 분석을 사용합니다. 재검사는 선택한 문서에 따라 저장된 결과를 불러옵니다.':'지원 예제만 모의 등록할 수 있습니다. 민감한 문서는 업로드하지 마세요. 최대 25 MiB, 20쪽입니다.')+'</p>');
}
function inspect(n,idx){
  if(n<1||n>data.pages.length)return;
  galleryPage=n;
  const d=findDoc(n),first=d?.range.first===n;
  const rows=first?d.rows:[];
  const slot=view==='review'&&pg===n?field:data.result.quarantine?'상호':data.key==='H03'?(n===1?'신청일':'만료일'):data.key==='N08'?'매출액':['N01','H07'].includes(data.key)?'기업번호':field;
  focusRow=statementBox(n)||(idx!=null?rows[idx]:rows.find(x=>x.slot===slot)||rows[0]);
  const r=data.result,sp=r.split;
  const boundary=n>1?(sp.spans.some(([start])=>start===n)?'새 문서 시작':'같은 문서의 연속'):'첫 쪽';
  const score=n>1?sp.logits[n-2]:null;
  popup('detail','원문 확인',`<div class="reader">
    <div><div class="tools">${tool('page:-1','이전 쪽','prev')}<b>${n} / ${data.pages.length}</b>${tool('page:1','다음 쪽','next')}<span></span>
    ${tool('zoom:-25','축소','minus')}<b id="scale">${scale}%</b>${tool('zoom:25','확대','plus')}</div>
    <div id="viewport"><div id="zoomed" style="width:${scale}%"><span class="paper"><img alt="${n}쪽 원문" src="${data.pages[n-1]}">${focusRow?mark(focusRow,true):''}</span></div></div></div>
    <div class="infoPane"><h3>${d?kind(d)+'　'+range(d):'분할 후보'}</h3>
    ${statement(n)?'<p>'+statement(n).title+' · 숫자 OCR</p>'+btn('goto:'+n,'표 대조하기','soft'):rows.length?rows.map((x,i)=>btn('row:'+i,esc(x.slot)+'<b>'+esc(x.value||'보류')+'</b>','lineItem',`aria-pressed="${focusRow===x}"`)).join(''):d?btn('open:'+d.range.first,'첫 쪽 필드 보기','soft'):''}
    ${focusRow?.digit_views?'<p>한국어 OCR　'+esc(focusRow.kor)+'<br>숫자 판독 1배 / 2배　'+focusRow.digit_views.map(x=>esc(x||'미인식')).join(' / ')+'</p>':''}
    <h3>분할 근거</h3>
    <p>하단 쪽 번호　${esc(sp.raw[n-1]||'미확인')}<br>${boundary}${Number.isFinite(score)?' · 경계 로짓 '+score.toFixed(3):''}</p>
    <small>경계 로짓이 0 이상이면 다음 문서의 시작으로 판단합니다. 쪽 번호와 충돌하면 분할을 보류합니다.</small>
    ${d?'<p>제목 OCR　'+esc(d.titles[0]||'미인식')+'</p>':''}</div></div>`);
  el('inside').querySelector('[data-act="page:-1"]').disabled=n===1;
  el('inside').querySelector('[data-act="page:1"]').disabled=n===data.pages.length;
  const img=el('zoomed').querySelector('img');
  img.onload=center;center();
}
function center(){
  const m=el('viewport'),t=m?.querySelector('.marker');
  if(m&&t){m.scrollTop=t.offsetTop+t.offsetHeight/2-m.clientHeight/2;m.scrollLeft=t.offsetLeft+t.offsetWidth/2-m.clientWidth/2}
}
async function applyDecision(action){
  if(busy)return;
  const page=choice,reason='신청서 '+(page===4?'B':'A')+' 별도 검수';
  const r=data.result;
  progress('검수 결과를 확인하고 있습니다.',true);
  try{
    if(action==='register'){
      if(!data.live||!el('confirm')?.checked||r.adapted.state!=='ready')throw Error('원문 대조가 필요합니다.');
      registered=await api('register',JSON.stringify({token:data.token,revision:r.adapted.revision,confirmed:true}));
    }else if(data.key==='H02'&&!r.quarantine){
      if(data.live)data=await api('quarantine',JSON.stringify({token:data.token,revision:r.adapted.revision,page,reason}));
      else{
        if(!data.checks?.[page])throw Error('이 예제는 로컬 서버에서 직접 분석해 주세요.');
        prior=r;
        data.result={...r,adapted:data.checks[page],quarantine:{page,reason},http:undefined};
      }
    }
    if(action!=='register')focusStart();
    progress('',false);render();window.scrollTo(0,0);
  }catch(e){progress(e.message,false);window.scrollTo(0,0)}
}
el('close').innerHTML=icon('close');el('close').onclick=dismiss;
el('popup').onclick=e=>{
  const r=el('popup').getBoundingClientRect();
  if(e.target===el('popup')&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))dismiss();
};
document.addEventListener('keydown',e=>{
  if(busy||!data||el('popup').open||view!=='review'||e.altKey||e.metaKey||e.ctrlKey)return;
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
    e.preventDefault();
    const delta=e.key==='ArrowLeft'?-1:1;
    goToSheet(pg+delta,field,'flip:'+delta);
  }
});
el('popup').onkeydown=e=>{
  if(modalType==='detail'&&['ArrowLeft','ArrowRight'].includes(e.key)){
    e.preventDefault();scale=100;inspect(galleryPage+(e.key==='ArrowLeft'?-1:1));
  }
};
el('save').innerHTML=icon('save')+'<span>결과 저장</span>';el('more').innerHTML=icon('more');
for(const id of ['cases','save','more'])el(id).dataset.act=id;
el('file').onchange=e=>{
  const f=e.target.files[0];if(f)loadCase(null,f,true);e.target.value='';
};
document.addEventListener('click',async e=>{
  const b=e.target.closest('button[data-act]');if(!b||busy)return;
  const [act,arg,slot]=b.dataset.act.split(':');
  if(act==='cover'){openCover(+arg);return}
  if(act==='number'){
    goToSheet(pg,'cell-'+arg+'-'+slot,b.dataset.act);
    return;
  }
  if(act==='return'){
    if(location.hash)location.hash='';
    focusStart();render();window.scrollTo(0,0);
    return;
  }
  if(act==='choose')choice=Number(arg);
  if(act==='cite'||act==='choose'||act==='sheet'||act==='flip'){
    goToSheet(act==='flip'?pg+Number(arg):+arg,act==='choose'?'상호':slot,b.dataset.act);
    return;
  }
  if(act==='cases')showCases();
  if(act==='case'){if(location.hash)location.hash='';loadCase(arg)}
  if(act==='more')menu();
  if(act==='lab'){
    popup('study','실험 기록','');
    el('tables').hidden=false;el('inside').append(el('tables'));
  }
  if(act==='view'){view=arg;render();window.scrollTo(0,0)}
  if(act==='open'){
    if(view==='gallery'&&statement(+arg)){reading=true;jumpStatement(+arg)}
    else{scale=100;inspect(+arg)}
  }
  if(act==='goto'){reading=true;dismiss();jumpStatement(+arg)}
  if(act==='page'){scale=100;inspect(galleryPage+Number(arg))}
  if(act==='row')inspect(galleryPage,+arg);
  if(act==='zoom'){
    scale=Math.min(225,Math.max(75,scale+Number(arg)));
    el('zoomed').style.width=scale+'%';text('scale',scale+'%');center();
  }
  if(act==='separate'||act==='register')applyDecision(act);
  if(act==='reset'){
    if(prior){data.result=prior;prior=null;focusStart();render();window.scrollTo(0,0)}
    else loadCase(data.key,null,data.live);
  }
  if(act==='live')loadCase(data.key,null,true);
  if(act==='upload'){dismiss();el('file').click()}
  if(act==='save'&&data)download(new Blob([JSON.stringify(report(),null,2)],{type:'application/json'}),'review-'+data.key+'.json');
  if(act==='part'&&data.live){
    const d=findDoc(+arg);
    try{
      const buf=await api('part',JSON.stringify({token:data.token,revision:data.result.adapted.revision,page:+arg}),true);
      download(new Blob([buf],{type:'application/pdf'}),'part-'+d.range.first+'-'+d.range.last+'.pdf');
    }catch(err){progress(err.message,false)}
  }
});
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
  if(offline&&window.EXAMPLES.H07.edition===128){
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
state();loadCase('H02').then(openSection);
