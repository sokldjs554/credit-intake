'use strict';
const el=id=>document.getElementById(id);
const text=(id,value)=>{el(id).textContent=value};
const offline=!!window.EXAMPLES;
const names={H02:'가상 누리',H07:'가상 기린',N05:'가상 다리',H06:'가상 샘물',H03:'가상 다온',N08:'가상 보람',N01:'가상 한빛'};
const topics={H02:'중복 신청서',H07:'기업번호 재판독',N05:'등록증 대조',H06:'가려진 쪽 번호',H03:'증명서 유효기간',N08:'매출액 단위',N01:'정상 접수'};
const types=['여신 신청서','사업자등록증','재무제표','납세증명서','거래내역서'];
const messages={'field:company':'신청서와 등록증의 상호 또는 기업번호를 확인하세요.','field:tax':'증명서가 신청일 전에 만료됐습니다.','field:holder':'예금주가 일치하지 않습니다.','field:sales':'매출액에 단위가 없습니다.','field:account_id':'거래내역서의 기업번호를 확인하세요.','field:financial_id':'재무제표의 기업번호를 확인하세요.',footer:'쪽 번호를 확인할 수 없습니다.',external:'지원 양식 밖의 PDF입니다. 경계 후보만 표시합니다.','duplicate:application':'여신 신청서 두 건이 섞여 있습니다.'};
const paths={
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
const selectedCase=()=>data?.key||'H02';
const stepNames={review:'서류 대조',gallery:'전체 서류',log:'처리 이력'};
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
  el('scene').replaceChildren();el('nav').replaceChildren();text('mode','');text('cases','접수 예제');
  progress(live?'CPU에서 쪽 번호와 문서 경계를 분석하고 있습니다.':'접수 서류를 열고 있습니다.',true);
  try{
    if(token)await api('clear',JSON.stringify({token})).catch(()=>{});
    if(file&&file.size>25*1024**2)throw Error('PDF는 25 MiB까지만 열 수 있습니다.');
    if(!live)data=offline?structuredClone(window.EXAMPLES[key]):await api('example/'+key);
    else data=await api('analyze',file?await file.arrayBuffer():await api('pdf/'+key,undefined,true));
    progress('',false);render();
  }catch(e){data=null;progress(e.message+' 다른 예제를 선택하거나 파일을 다시 열어 주세요.',false)}
}
function render(){
  const key=data.key,r=data.result;
  el('cases').innerHTML=(names[key]||'외부 PDF')+icon('down');
  el('mode').textContent=(key==='external'?'외부 PDF':'합성 예제')+' · '+(data.live?'직접 분석':'저장 결과');
  el('nav').innerHTML=Object.entries(stepNames).map(([k,s])=>btn('view:'+k,icon(k)+s+
    (k==='gallery'?'<small>'+data.pages.length+'</small>':''),'',`aria-pressed="${view===k}"`)).join('');
  if(view==='review')review(r);
  if(view==='gallery')gallery(r);
  if(view==='log')log(r);
}
function mark(r,full=false){
  const [x,y]=r.label_box,[,,x2,y2]=r.value_box;
  return `<i class="marker ${full?'full':''}" style="left:${x/10.08}%;top:${y/14.1}%;width:${(x2-x)/10.08}%;height:${(y2-y)/14.1}%"></i>`;
}
function docCard(d,i){
  const r=row(d,field),v=r?.value,n=d.range.first;
  const ref=row(data.result.docs[2],field).value;
  const status=!i?'기준':!v||!ref?'보류':v===ref?'일치':'불일치';
  const cls=!i?'base':status==='일치'?'same':'diff';
  const title=i?'신청서 '+(i===1?'A':'B'):'사업자등록증';
  return `<article class="docCard ${cls}">
    <div class="docTitle">${icon(i?'paper':'bank')}<b>${title}</b><small>${range(d)}</small>${tool('open:'+n,'원문 확대','open')}</div>
    <button class="paperCrop" data-act="open:${n}" aria-label="${title} ${field} 원문">
      <span class="paper" style="--shift:${r.value_box[1]/14.1}%"><img src="${data.pages[n-1]}" alt="${n}쪽">${mark(r)}</span>
    </button>
    <div class="reading"><strong>${esc(v||'확인 필요')}</strong><span class="status">${icon(!i?'pin':cls==='same'?'check':'warning')}${status}</span></div>
  </article>`;
}
const mainTitle=(t,p,tools='')=>`<section class="intro"><div><h1>${t}</h1><p>${p}</p></div>${tools}</section>`;
function review(r){
  if(data.key!=='H02'||r.quarantine)return single(r);
  const tabs=['상호','기업번호','대표자'].map(k=>btn('field:'+k,k,'',`aria-pressed="${k===field}"`)).join('');
  const tip={'상호':'사업자등록증의 상호와 다른 신청서를 찾아보세요.','기업번호':'숫자 재판독 결과가 일치하지 않으면 기업번호를 보류합니다.','대표자':'대표자가 같아도 상호와 기업번호를 확인해야 합니다.'}[field];
  const src=r.docs;
  el('scene').innerHTML=mainTitle('어느 신청서를 분리할까요?',tip,'<div class="segments" aria-label="대조할 항목">'+tabs+'</div>')+
   `<div class="papers">${[src[2],src[0],src[1]].map(docCard).join('')}</div>
   <section class="decision"><div class="context">${icon('split')}<div><b>신청서가 두 건 접수됐습니다</b>
   <p>선택한 신청서만 별도 보관하고 나머지 서류를 다시 검사합니다.</p></div></div>
   <div class="controls"><label><select id="choice" aria-label="분리할 신청서"><option value="1">신청서 A · 1–3쪽</option><option value="4">신청서 B · 4–5쪽</option></select>${icon('down')}</label>
   ${btn('separate','분리 후 재검사','primary')}</div></section>`;
  el('choice').value=choice;
  el('choice').onchange=e=>choice=Number(e.target.value);
}
function single(r){
  const a=r.adapted,k=data.key,q=r.quarantine,ok=a.state==='ready';
  const titles={H03:'증명서의 유효기간이 지났습니다',N05:'신청서와 등록증의 상호가 다릅니다',H06:'6쪽의 쪽 번호가 보이지 않습니다',N08:'매출액의 단위를 확인할 수 없습니다',external:'분할 후보를 확인하세요'};
  const reasons={H03:'만료일은 12월 14일, 신청일은 12월 15일입니다.',N05:'신청서의 가상 다리와 등록증의 가상 바다를 대조하세요.',H06:'재무제표의 연속성을 검증할 수 없어 추출과 등록을 중단했습니다.',N08:'숫자 45만 판독돼 원 단위로 환산하지 않았습니다.',external:'지원 양식이 아닌 문서는 필드 추출과 모의 등록이 차단됩니다.'};
  let title=titles[k]||'네 서류의 기업번호를 확인하세요';
  let desc=reasons[k]||'여섯 자리 숫자를 두 배율에서 다시 읽고 원문과 대조했습니다.';
  if(q){
    title=ok?'남은 서류가 모두 일치합니다':'남은 신청서의 상호가 다릅니다';
    desc=fmt(q.page,q.page===4?5:3)+' 신청서를 분리했습니다. '+(ok?'가상 누리의 서류 5건이 검사를 통과했습니다.':'가상 바다와 가상 누리는 서로 다른 상호입니다.');
  }
  const ids=r.docs.flatMap(d=>d.range.first===q?.page?[]:d.rows.filter(x=>x.slot==='기업번호'));
  const target=q?row(findDoc(q.page===4?1:4),'상호'):k==='H03'?row(findDoc(9),'만료일'):k==='N08'?row(findDoc(5),'매출액'):k==='N05'?row(findDoc(4),'상호'):ids[0];
  const n=target?.page||(k==='H06'?6:1);
  const details=q?`<p>신청서　<b>${esc(target.value)}</b></p><p>등록증　<b>${esc(row(findDoc(6),'상호').value)}</b></p>${ok?'<p>신청액　<b>'+a.fields.amount.toLocaleString('ko-KR')+'원</b></p>':''}`:
   k==='H03'?btn('open:1','신청일 원문 · 1쪽','soft'):
   k==='N05'?btn('open:1','신청서 상호 · 1쪽','soft'):
   k==='H06'||k==='external'||k==='N08'?btn('view:gallery','전체 서류 확인','soft'):
   ids.map(x=>btn('open:'+x.page,`<span>${x.page}쪽　${kind(findDoc(x.page))}</span><b>${esc(x.value||'보류')}</b>`,'lineItem')).join('');
  const anchor=target?(target.label_box[1]+target.value_box[3])/28.2:k==='H06'?91:22;
  const actions=q?btn('reset','선택 다시 하기','soft'):btn('cases','다른 접수 보기','soft');
  el('scene').innerHTML=mainTitle(title,desc,q?btn('reset',icon('retry')+'다시 선택','soft'):'')+`<div class="result">
  <button class="source" style="--anchor:${anchor}%" data-act="open:${n}" aria-label="${n}쪽 원문 확대"><span class="paper"><img src="${data.pages[n-1]}" alt="${n}쪽">
  ${target?mark(target):k==='H06'?'<i class="marker" style="top:90%;left:75%;width:22%;height:7%"></i>':''}</span></button>
  <section class="summary"><span class="seal ${ok?'':'pending'}">${icon(ok?'check':'warning')}${ok?'검사 통과':'등록 보류'}</span>
  <h2>${q?'상호 대조':esc(target?.slot||'문서 경계')}</h2>
  ${!q&&target?'<strong class="big">'+esc(target.value||'보류')+'</strong>':''}
  ${!q&&target?.digit_views?'<p>한국어 OCR　'+esc(target.kor)+'　/　숫자 재판독　'+esc(target.value||'보류')+'</p>':''}
  ${details}
  <p class="info">${data.live?'직접 분석':q?'선택에 따른 저장된 재검사 결과 · 전송 없음':'합성 예제 · 저장된 분석 결과'}</p>
  <div class="controls">${q?btn('cases','다른 접수 보기','soft'):actions}${btn('view:log','처리 이력 보기','primary')}</div></section></div>`;
}
function gallery(r){
  const docs=r.docs;
  el('scene').innerHTML=mainTitle('전체 서류',data.pages.length+'쪽 · '+r.split.spans.length+(docs.length?'개 문서':'개 분할 후보')+'　원문을 선택하면 판독한 항목과 분할 근거를 볼 수 있습니다.')+
  '<div class="gallery">'+r.split.spans.map(([a,b],i)=>`<section><div class="docTitle">${icon('folder')}<b>${docs[i]?kind(docs[i]):'후보 '+(i+1)}</b><small>${fmt(a,b)}</small>${r.quarantine?.page===a?'<em>별도 보관</em>':''}${docs[i]&&data.live?tool('part:'+a,'분할 PDF 저장','save'):''}</div><div class="leaves">${Array.from({length:b-a+1},(_,j)=>btn('open:'+(a+j),'<img src="'+data.pages[a+j-1]+'" alt="">'+(a+j)+'쪽','leaf')).join('')}</div></section>`).join('')+'</div>';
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
  const slot=data.result.quarantine?'상호':data.key==='H03'?(n===1?'신청일':'만료일'):data.key==='N08'?'매출액':['N01','H07'].includes(data.key)?'기업번호':field;
  focusRow=idx!=null?rows[idx]:rows.find(x=>x.slot===slot)||rows[0];
  const r=data.result,sp=r.split;
  const boundary=n>1?(sp.spans.some(([start])=>start===n)?'새 문서 시작':'같은 문서의 연속'):'첫 쪽';
  const score=n>1?sp.logits[n-2]:null;
  popup('detail','원문 확인',`<div class="reader">
    <div><div class="tools">${tool('page:-1','이전 쪽','prev')}<b>${n} / ${data.pages.length}</b>${tool('page:1','다음 쪽','next')}<span></span>
    ${tool('zoom:-25','축소','minus')}<b id="scale">${scale}%</b>${tool('zoom:25','확대','plus')}</div>
    <div id="viewport"><div id="zoomed" style="width:${scale}%"><span class="paper"><img alt="${n}쪽 원문" src="${data.pages[n-1]}">${focusRow?mark(focusRow,true):''}</span></div></div></div>
    <div class="infoPane"><h3>${d?kind(d)+'　'+range(d):'분할 후보'}</h3>
    ${rows.length?rows.map((x,i)=>btn('row:'+i,esc(x.slot)+'<b>'+esc(x.value||'보류')+'</b>','lineItem',`aria-pressed="${focusRow===x}"`)).join(''):d?btn('open:'+d.range.first,'첫 쪽 필드 보기','soft'):''}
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
    progress('',false);render();window.scrollTo(0,0);
  }catch(e){progress(e.message,false);window.scrollTo(0,0)}
}
el('close').innerHTML=icon('close');el('close').onclick=dismiss;
el('popup').onclick=e=>{
  const r=el('popup').getBoundingClientRect();
  if(e.target===el('popup')&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))dismiss();
};
el('popup').onkeydown=e=>{
  if(modalType==='detail'&&['ArrowLeft','ArrowRight'].includes(e.key)){
    e.preventDefault();scale=100;inspect(galleryPage+(e.key==='ArrowLeft'?-1:1));
  }
};
el('save').innerHTML=icon('save');el('more').innerHTML=icon('more');
for(const id of ['cases','save','more'])el(id).dataset.act=id;
el('file').onchange=e=>{
  const f=e.target.files[0];if(f)loadCase(null,f,true);e.target.value='';
};
document.addEventListener('click',async e=>{
  const b=e.target.closest('button[data-act]');if(!b||busy)return;
  const [act,arg]=b.dataset.act.split(':');
  if(act==='cases')showCases();
  if(act==='case')loadCase(arg);
  if(act==='more')menu();
  if(act==='lab'){
    popup('study','실험 기록','');
    el('tables').hidden=false;el('inside').append(el('tables'));
  }
  if(act==='view'){view=arg;render();window.scrollTo(0,0)}
  if(act==='field'){field=arg;render();document.querySelector('[data-act="field:'+arg+'"]').focus({preventScroll:true})}
  if(act==='open'){scale=100;inspect(+arg)}
  if(act==='page'){scale=100;inspect(galleryPage+Number(arg))}
  if(act==='row')inspect(galleryPage,+arg);
  if(act==='zoom'){
    scale=Math.min(225,Math.max(75,scale+Number(arg)));
    el('zoomed').style.width=scale+'%';text('scale',scale+'%');center();
  }
  if(act==='separate'||act==='register')applyDecision(act);
  if(act==='reset'){
    if(prior){data.result=prior;prior=null;render()}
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
state();loadCase('H02');
