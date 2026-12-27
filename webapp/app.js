'use strict';
const el=id=>document.getElementById(id);
const text=(id,value)=>{el(id).textContent=value};
const offline=!!window.EXAMPLES;
const names={H07:'기업번호 대조',H02:'타사 신청서 혼입',H03:'만료된 증명서',H06:'쪽 번호 가림',N01:'숫자 재판독',N05:'타사 등록증',N08:'매출 단위 누락'};
const types=['신청서','사업자등록증','재무제표','납세증명서','거래내역서'];
const why={external:'지원 양식 밖의 PDF입니다. 분할 후보까지만 표시하며 추출과 전송을 차단했습니다.',footer:'쪽 번호를 확인할 수 없어 분할을 멈췄습니다.', 'duplicate:application':'신청서가 두 건입니다. 등록증의 기업번호와 대조해 주세요.', 'field:company':'신청서와 등록증의 기업 정보 불일치', 'field:financial_id':'재무제표 기업번호 확인 필요','field:account_id':'거래내역서 기업번호 확인 필요','field:sales':'매출액 숫자 또는 단위 확인 필요','field:request':'신청금액 판독 또는 단위 확인 필요','field:tax':'증명서 유효기간 확인 필요','field:holder':'예금주 불일치'};
let data,pg,selected,ready=false,busy=false;
for(const [id,name] of Object.entries(names))el('case').add(new Option(id+'　'+name,id));
function lock(v){
  busy=v;
  el('case').disabled=v;
  el('upload').disabled=el('analyze').disabled=v||!ready;
  el('content').inert=v;
}
async function api(path,body,raw=false){
  const response=await fetch('/'+path,body===undefined?{}:{method:'POST',headers:{'X-Review':'local'},body});
  if(!response.ok)throw Error((await response.json()).error||'요청을 처리하지 못했습니다.');
  return raw?response.arrayBuffer():response.json();
}
async function state(){
  if(offline){
    text('engine','저장 예제');
    text('foot','이 파일에는 합성 예제와 저장된 분석 결과만 들어 있습니다. CPU 추론과 모의 등록은 로컬 서버에서 실행하세요.');
    el('upload').hidden=el('analyze').hidden=true;
    return;
  }
  try{
    const s=(await api('state')).status;
    if(s==='loading')return setTimeout(state,750);
    ready=s==='ready';
    text('engine',ready?'CPU 모델 준비 완료':'모델 로드 실패 · 예제 열람 가능');
    el('engine').classList.toggle('ready',ready);
    lock(busy);
  }catch{ text('engine','서버 연결 확인 필요'); }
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
  el('proofs').hidden=true;el('evidence').replaceChildren();el('readings').replaceChildren();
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
    if(names[data.key])el('case').value=data.key;
    text('upload',mode==='stored'?'↑　PDF 불러오기':'↑　문서 바꾸기');
    progress('');
    display();
  }catch(e){progress(e.message,false)}
  finally{lock(false)}
}
function kind(d){return types[d.adapted.joint]||'미확정'}
function spans(){return data.result.split.spans}
// Both columns crop the very same source pixels. No ground truth enters the view.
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
function original(item){
  const crop=node('canvas','snippet'),img=new Image();
  const [x,y]=item.label_box,[,,r,b]=item.value_box;
  crop.width=r-x;crop.height=b-y;
  crop.setAttribute('aria-label',item.page+'쪽 '+item.slot+' 원문');
  crop.setAttribute('role','img');
  img.onload=()=>crop.getContext('2d').drawImage(img,x*img.width/1008,y*img.height/1410,
      crop.width*img.width/1008,crop.height*img.height/1410,0,0,crop.width,crop.height);
  img.src=data.pages[item.page-1];
  return crop;
}
function showField(item){
  turn(item.row.page,item.index);
  el('inspector').scrollIntoView({block:'start'});
  el('doc').focus({preventScroll:true});
}
function numberRows(){
  return data.result.docs.flatMap(doc=>doc.rows.map((row,index)=>({doc,row,index})))
    .filter(t=>t.row.slot==='기업번호'&&data.result.quarantine?.page!==t.row.page);
}
function comparison(){
  const items=numberRows();
  const first=items.find(t=>t.row.digit_views);
  const section=el('comparison'),all=el('allProof'),proof=el('proofs');
  section.hidden=true;
  proof.hidden=true;
  all.setAttribute('aria-expanded','false');
  for(const id of ['readings','evidence','location','headline','verdict','proofTitle','allProof'])el(id).replaceChildren();
  if(!first)return;
  section.hidden=false;
  const row=first.row;
  const a=row.kor||'', b=row.value||'', digits=row.digit_views;
  const both=!!(a&&b), changed=both&&a!==b;
  const differences=Array.from(a,(v,i)=>v===b[i]?null:i).filter(i=>i!==null);
  const single=changed&&a.length===b.length&&differences.length===1;
  const title=!b?'숫자 판독을 보류했습니다.':!a?'숫자 판독으로 번호를 읽었습니다.':
    !changed?'두 판독 결과가 일치합니다.':single?(differences[0]===0?'첫 자리를':(differences[0]+1)+'번째 자리를')+' 다르게 읽었습니다.':'기업번호를 다르게 읽었습니다.';
  text('headline',title);
  text('location',kind(first.doc)+'　/　'+row.page+'쪽　/　기업번호');
  el('location').append(icon('zoom'));
  el('location').onclick=()=>showField(first);
  function column(key,title,value,note){
    const card=node('article','reading '+key), label=node('div','readLabel');
    label.append(node('span','letter',key),title);
    const num=node('div','digits');
    if(!value)num.append(node('span','empty',key==='A'?'미인식':'보류'));
    else for(const [i,ch] of Array.from(value).entries()){
      const diff=changed&&a[i]!==b[i];
      num.append(node('span',diff?'different':'',ch));
    }
    const origin=node('button','origin');
    origin.setAttribute('aria-label',title+' 원문 '+row.page+'쪽 열기');
    origin.append(original(row),icon('zoom'));origin.onclick=()=>showField(first);
    card.append(label,num,origin,node('p','readNote',note));el('readings').append(card);
  }
  const same=items.filter(t=>t.row.kor===a).length;
  column('A','한국어 OCR',a,!a?'원문에서 번호를 읽지 못했습니다.':
    (same===items.length&&same>1?'서류 '+same+'곳에서 같은 번호를 읽었습니다.':'한글과 숫자를 함께 판독했습니다.'));
  column('B','숫자 전용 판독',b,!b?'원본 '+(digits[0]||'미인식')+' · 확대 '+(digits[1]||'미인식')+' · 숫자 구간 '+row.runs+'개':
    '원본과 2배 확대본의 숫자 '+row.runs+'자리가 일치합니다.');
  text('verdict','같은 원문 한 줄을 두 방식으로 읽었습니다.');
  const extra=items.length-1;
  const buttonLabel=extra===3?'다른 세 서류의 근거 보기':extra>0?'다른 서류 '+extra+'부의 근거 보기':'원문 보기';
  function label(){
    text('allProof',proof.hidden?buttonLabel:'근거 접기');
    all.append(icon('arrow'));all.setAttribute('aria-expanded',String(!proof.hidden));
  }
  label();
  all.onclick=()=>{
    if(!extra)return showField(first);
    proof.hidden=!proof.hidden;label();
    if(!proof.hidden)all.scrollIntoView({block:'start'});
    else section.scrollIntoView({block:'start'});
  };
  text('proofTitle','기업번호 원문 '+items.length+'곳');
  for(const item of items){
    const t=item.row, btn=node('button','evidenceRow');
    const id=node('span','docId',kind(item.doc));
    id.append(node('small','',t.page+'쪽'));
    const result=node('span','miniResult');
    result.append(node('span','old',t.kor||'미인식'),icon('arrow'),node('span','new',t.value||'보류'));
    btn.append(id,original(t),result,icon('zoom'));
    btn.onclick=()=>showField(item);
    el('evidence').append(btn);
  }
}

function display(){
  const {key,live,ms,result:r}=data,a=r.adapted;
  const external=key==='external', hold=a.state!=='ready';
  comparison();
  el('content').hidden=false;
  text('meta',(live?'실제 CPU 분석 · '+(ms/1000).toFixed(2)+'초':'저장된 분석')+'　/　'+(external?'외부 PDF':'합성 '+key)+' · '+data.pages.length+'쪽 · 검수 v'+a.revision);
  text('flag',hold?'확인 필요':live?'모의 등록 가능':'검사 통과');
  el('flag').classList.toggle('hold',hold);
  const message={
    H07:['네 번 일치한 기업번호가 틀렸습니다','서류 네 곳의 첫 숫자를 모두 3으로 읽었습니다. 원문과 재판독 결과를 비교해 보세요.'],
    H02:['신청서 두 건의 기업이 다릅니다','1쪽과 4쪽 신청서의 상호와 번호를 6쪽 등록증과 대조하세요.'],
    H03:['접수일에 이미 만료된 증명서입니다','접수 기준일은 2026년 12월 15일입니다. 신청금액의 단위도 확인하세요.'],
    H06:['쪽 번호가 가려져 분할을 보류했습니다','경계 후보가 있어도 쪽 순서를 검증하지 못하면 추출을 중단합니다.'],
    N01:['기업번호를 두 배율로 다시 읽었습니다','번호 칸의 원본과 확대본에서 읽은 숫자와 잉크 구간 수를 확인하세요.'],
    N05:['등록증의 상호가 신청서와 다릅니다','배율에 따라 다르게 읽힌 번호는 비워 뒀습니다. 상호도 대조하세요.'],
    N08:['매출액에 금액 단위가 없습니다','숫자만으로 원과 천원을 구분할 수 없어 등록을 멈췄습니다.'],
    external:['외부 PDF의 분할 후보입니다','공개 문서 시험에서 경계 23개를 모두 놓쳤습니다. 각 쪽을 직접 확인하세요.']
  }[key]||['기업 여신 접수 검수','선택한 서류의 원문과 추출한 값을 확인하세요.'];
  text('title',!el('comparison').hidden&&!hold&&!r.quarantine?'원문과 추출값':r.quarantine?'신청서 한 건을 격리하고 다시 검사했습니다':message[0]);
  text('intro',!el('comparison').hidden&&!hold&&!r.quarantine?'서류 또는 항목을 선택해 원문 위치를 확인하세요.':r.quarantine?'격리한 문서는 원본에 남고 모의 등록 대상에서 빠집니다.':message[1]);
  text('outcome',hold?'확인 필요':'검사 통과');
  const f=a.fields;
  const values=!hold&&f?' / '+f.name+' · '+f.number+' · 신청액 '+f.amount.toLocaleString('ko-KR')+'원':'';
  text('reason',(r.quarantine?r.quarantine.page+'쪽부터 시작하는 신청서 격리 · '+r.quarantine.reason+' / ':'')+
    (a.issues.map(i=>why[i]||i).join(' · ')||'필수 서류 5종과 기업 정보, 금액 단위, 날짜를 확인했습니다.')+values);
  el('doc').replaceChildren();
  spans().forEach(([lo,hi],i)=>el('doc').add(new Option((r.docs[i]?kind(r.docs[i]):'후보 '+(i+1))+'　'+lo+(lo===hi?'':'–'+hi)+'쪽'+(r.quarantine?.page===lo?' (격리)':''),lo)));
  const steps=[['01　분할','INT8 경계 모델과 쪽 번호 OCR · '+spans().length+'개 구간 후보'],
    ['02　문서 분류',r.docs.length?'ResNet-18 특징과 분류층을 제목 OCR과 대조':'분할 또는 양식 확인 전 중단'],
    ['03　필드 추출',r.docs.length?'고정 위치의 한글 OCR과 기업번호 두 배율 판독':'미실행'],
    ['04　모의 등록',hold?'보류 · 전송 차단':live?'검수자가 확인하면 로컬 수신기에 전송':'저장 예제 · 전송 불가']];
  el('steps').innerHTML=steps.map(([h,v])=>'<div><b>'+h+'</b>'+v+'</div>').join('');
  const focus={H02:4,H03:9,H06:6,N05:4,N08:5};
  turn(r.quarantine?(r.quarantine.page===4?1:4):(focus[key]||1),key==='H03'?1:key==='N08'?2:0);
  actions();
}
function turn(pageNo,index=0,jump=false){
  pg=pageNo;
  const r=data.result,i=spans().findIndex(([l,h])=>pg>=l&&pg<=h),d=r.docs[i];
  el('doc').selectedIndex=i;
  el('prev').disabled=pg===1;el('next').disabled=pg===data.pages.length;
  text('page',pg+' / '+data.pages.length);
  el('part').hidden=!d||!data.live;
  text('scores',d?'제목 OCR　'+(d.titles[0]||'미인식')+'　·　분류 1위 '+Math.round(100*Math.max(...d.adapted.probability))+'%':'쪽 번호 검증　'+(r.split.reasons.length?'확인 필요':'완료'));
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
  const draw=()=>{
    if(selected!==row||paper.src!==img||!paper.naturalWidth)return;
    const c=el('crop'),u=paper.naturalWidth/1008,v=paper.naturalHeight/1410;
    c.width=w;c.height=h;
    c.getContext('2d').drawImage(paper,x*u,y*v,w*u,h*v,0,0,w,h);
  };
  paper.onload=draw;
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
    footer?'하단에서 쪽 번호를 읽지 못했습니다.':'아래 항목을 선택하면 해당 문서의 첫 쪽으로 이동합니다.');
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
    b.onclick=()=>turn(item.page,j,true);
    el('rows').append(b);
  });
  if(jump)el('selectedEvidence').scrollIntoView({block:'nearest'});
}
async function act(route,extras){
  lock(true);progress('검수 버전과 전송 상태를 확인하고 있습니다.');
  try{
    const result=await api(route,JSON.stringify({token:data.token,revision:data.result.adapted.revision,...extras}));
    progress('');
    if(route==='quarantine'){data=result;display();el('check').scrollIntoView({block:'center'});return}
    text('action','');text('outcome','모의 등록 완료');text('flag','모의 등록 완료');
    el('receipt').hidden=false;
    text('receipt','등록번호 '+result.receipt.registration_id+' · POST '+result.trace.posts+'회 · 조회 '+result.trace.gets+'회 · DB '+result.rows+'행');
    el('steps').lastChild.lastChild.textContent='등록 결과 확인 완료 · 로컬 임시 DB';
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
el('doc').onchange=()=>turn(+el('doc').value);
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
};
el('tables').innerHTML=`
<section><h2>국내 공개 PDF 7개 · 원본 경계 후보 49곳</h2>
<p>121단계에서 같은 원본으로 비교한 분할 결과입니다. 합성 여신 예제의 판독기와는 별도 실험입니다.</p>
<table><tr><th>분할 방식</th><th>오류</th><th>검수 표시</th><th>미표시 오류</th></tr>
<tr><td>기존</td><td>9</td><td>17</td><td>3</td></tr><tr><td>후속 후보</td><td>7</td><td>18</td><td>2</td></tr></table>
<p>개인정보 동의서를 입학지원서에 붙인 뒤 검수 표시가 사라진 사례가 있어 기존 경로를 유지했습니다. 후속 후보는 이 화면에서 실행되지 않습니다.</p></section>
<section><h2>같은 양식의 새 합성 접수 8건</h2>
<p>H07은 문제를 발견한 사례라서 제외했습니다. N01~N08의 입력과 분류층을 고정하고 기업번호 판독만 바꿨습니다.</p>
<table><tr><th>방법</th><th>위험 통과</th><th>정상 통과</th><th>보류</th><th>번호 일치</th></tr>
<tr><td>한글 OCR</td><td>2</td><td>1</td><td>5</td><td>13/33</td></tr>
<tr><td>숫자 재판독 추가</td><td>0</td><td>4</td><td>4</td><td>28/33</td></tr></table>
<p>5개 번호를 보류했고 N05는 보류 사유까지 맞히지 못했습니다. 판독 결과가 서로 일치해도 오독일 수 있습니다.</p></section>
<section><h2>공개 원본 35건을 12개 PDF로 병합한 실험</h2>
<p>원본 107쪽에서 기존 모델이 문서 경계 23개를 모두 놓쳤습니다. 모든 접수를 보류했습니다. 아래 비교는 이 중 영문 27건의 경계 18개에 한정합니다.</p>
<table><tr><th>방법</th><th>검출</th><th>과분할</th><th>누락</th></tr><tr><td>INT8 경계 모델</td><td>0</td><td>0</td><td>18</td></tr><tr><td>CLIP 유형 변화</td><td>14</td><td>10</td><td>4</td></tr></table>
<p>CLIP은 첫 쪽 유형을 24/27건 맞혔지만 문서 안에서도 예측이 바뀌었습니다. 이 비교 모델은 웹 추론에 사용하지 않습니다.</p></section>
<section><h2>CPU 처리 시간과 메모리</h2><p>로컬 HTTP 요청부터 응답까지 각 3회 중앙값입니다. H07만 모의 등록을 포함합니다. 서버와 하위 프로세스의 RSS를 합산해 공유 메모리가 중복될 수 있습니다.</p>
<table><tr><th>예제</th><th>분할</th><th>전체</th><th>최대 RSS 중앙값</th></tr><tr><td>H07</td><td>1.84초</td><td>4.46초</td><td>704 MiB</td></tr><tr><td>H02</td><td>1.89초</td><td>5.36초</td><td>713 MiB</td></tr><tr><td>H06</td><td>1.89초</td><td>2.14초</td><td>623 MiB</td></tr></table></section>`;
state();openCase('stored');
