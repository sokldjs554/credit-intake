'use strict';
// Pages and fields are owned by the reader. All three views operate on those same objects.
let view='pair',reviews={},undo=null,boundaryIndex=1;
const popup=$('pop'),byPage=i=>docs.find(d=>d.start<=i&&d.end>=i);
const dirty=()=>!!info&&(docs.some(changed)||Object.keys(reviews).length||info.actions?.length||info.vlm);
const issueList=d=>flags(d,docs).concat(modelFlags(d),Object.entries(reviews).filter(([i,v])=>v==='hold'&&i>=d.start&&i<=d.end).map(([i])=>Number(i)+1+'쪽 경계 보류'));
const icon=path=>`<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`;
const cut=icon('<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8 8l12 12M8 16 20 4"/>');
const join=icon('<path d="M5 4v4l7 7 7-7V4M12 15v6"/>');
const glass=icon('<circle cx="10" cy="10" r="6.6"/><path d="m15 15 5 5M7 10h6M10 7v6"/>');
const infoIcon=icon('<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7v.4"/>');
const upload=icon('<path d="M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5"/>');
const markIcon=icon('<path d="m4 12 5 5 10-10"/>');
function modal(title,html){
 $('popTitle').textContent=title;$('popbody').innerHTML=html;
 if(!popup.open)popup.showModal();popup.scrollTop=0;
}
function closePop(){popup.close();$('popbody').replaceChildren()}
function clearView(){
 closePop();undo=null;reviews={};boundaryIndex=1;
 $('menu').disabled=false;document.body.dataset.view='empty';
}
function remember(){
 undo={cuts:[...cuts],reviews:{...reviews},docs:docs.map(d=>({...d})),num,view,boundaryIndex,
   actions:info.actions?.slice(),message:info.message};
}
function revert(){
 if(!undo)return;
 ({cuts,docs,reviews,num,view,boundaryIndex}=undo);
 info.actions=undo.actions;info.message=undo.message;undo=null;draw();
}
function decide(i,decision){
 if(!i||!pages[i])return;
 const split=decision==='split',change=decision!=='hold'&&!!cuts[i]!==split;
 const affected=[byPage(i),byPage(i-1)];
 if(change&&affected.some(changed)&&!confirm('경계가 바뀌는 서류의 편집값과 검수 상태를 초기화하고 다시 추출할까요?'))return;
 remember();
 const prior=docs,snapshot=warningSnapshot();
 if(change){
   cuts[i]=split?'직접 분할':'';
   docs=group(pages,cuts).map(d=>prior.find(o=>o.start===d.start&&o.end===d.end)||d);
 }
 reviews[i]=decision;
 if(decision==='hold'||undo.reviews[i]==='hold')byPage(i).status='pending';
 invalidate(snapshot);boundaryIndex=i;num=i;
 info.actions??=[];info.actions.push({right:i+1,decision});
 draw();
}
function showMenu(){
 if(session)return;
 modal('접수 서류',`<div class="menu">
 ${info?'<button data-act="model">판독 근거 · 모델 연결</button><button data-act="open">새 PDF 분석</button>':''}
 <button data-act="stored">저장 예제 열기</button>
 <button data-do="sample">15쪽 예제 직접 분석</button>
 <a download href="sample.pdf">예제 PDF 내려받기</a>
 ${localQwen?'':'<a href="examples.html" target="_blank" rel="noopener">기존 7개 예제 · 거래 대조 · 모의 등록</a><a href="ai/report.md" target="_blank" rel="noopener">국내 서식 평가 기록</a>'}
 ${info?'<button id="reset" data-act="empty">검수 기록 비우기</button>':''}
 </div><p>PDF는 브라우저에서 처리합니다. 결과 JSON에는 원문과 편집값이 포함됩니다. 실제 금융기관에 등록하지 않습니다.</p>`)
}
function modelDialog(){
 modal('판독 근거와 모델',`<div id="models"><p>${esc(info.name)} · ${info.stored?'저장 예제':`PDF 텍스트 ${pages.length-info.ocr}쪽 · OCR ${info.ocr}쪽 · ${(info.elapsedMs/1000).toFixed(1)}초`}</p>
 <p>${range(current())} · ${esc(current().reason)} · ${esc(current().basis)}</p>${modelPanel()}</div>`);
 if($('explain'))$('explain').open=true;
}
function enlarge(i,f){
 const p=pages[i];
 modal(`원문　${i+1} / ${pages.length}쪽`,`<div class="full"><div class="sheet"><img src="${p.url}" alt="${i+1}쪽 원문">${f?.page===i?mark(f.box):''}</div></div><div class="popbar"><button data-act="magnify">확대 / 맞춤</button><button class="primary" data-act="inspect" data-n="${i}">이 쪽 검수</button></div>`);
 centerMark();
}
function centerMark(){
 const v=popup.querySelector('.full'),m=v?.querySelector('.mark');
 if(m){v.scrollTop=m.offsetTop-v.clientHeight*.38;v.scrollLeft=m.offsetLeft+m.offsetWidth/2-v.clientWidth/2}
}
function ready(){
 $('views').hidden=$('pick').hidden=$('save').hidden=false;
 document.querySelector('[data-view=pair]').disabled=pages.length<2;
 boundaryIndex=info.stored?3:(info.pairs.find(needsReview)?.right??2)-1;
 switchView(pages.length>1?'pair':'field',pages.length>1?boundaryIndex:0);
}
// The snapshot is a separate artefact. Never apply it to an upload, even one with the same name.
async function stored(){
 if(session||dirty()&&!confirm('검수 기록을 지우고 저장 예제를 열까요?'))return;
 reset();const id=revision;
 stage.innerHTML='<div class="loading" role="status">예제 원문을 불러오고 있습니다.</div>';
 try{
   const data=await (await fetch('example.json')).json();
   if(id!==revision)return;
   pages=data.pages.map(({image,folio,kind,rows},index)=>{
     const [num,total]=folio.split('/').map(Number);
     const lines=rows.flatMap(r=>{
       const [x,y,x2,y2]=r.value_box;
       return (r.value?[r.value]:[...new Set(r.digit_views||[])]).map(value=>({
         text:r.slot+' '+value,x:x/1008,y:y/1410,w:(x2-x)/1008,h:(y2-y)/1410}));
     });
     return {url:image,index,lines,rows,mode:'저장 판독',width:1008,height:1410,
       hint:{kind,num,total,reason:'저장된 분류 · '+kinds[kind]}};
   });
   cuts=pages.map(p=>p.hint.num===1?'저장된 분할':'');
   docs=group(pages,cuts);
   info={name:'기업여신_접수서류.pdf',sha256:data.sha256,pairs:[],stored:true};
   ready();
 }catch(e){if(id===revision)landing('예제를 불러오지 못했습니다. PDF를 직접 열 수 있습니다.')}
}
function switchView(next,i){
 closePop();
 if(!info||!pages.length)return;
 if(next==='pair'){
   if(pages.length===1)return;
   num=boundaryIndex=Math.max(1,i??(view==='field'?num:boundaryIndex));
 }else if(i!==undefined)num=i;
 view=next;zoom=1;draw();window.scrollTo(0,0);
}
function move(i){if(pages[i])switchView('field',i)}
function mark([x,y,w,h]){
 return `<i class="mark" style="left:${Math.max(0,x-.006)*100}%;top:${Math.max(0,y-.005)*100}%;width:${Math.min(1-x,w+.012)*100}%;height:${Math.min(1-y,h+.01)*100}%"></i>`
}
function pageCard(i,markers='',action='large'){
 return `<button class="sheet" data-act="${action}" data-n="${i}" aria-label="${i+1}쪽 ${action==='inspect'?'검수':'확대'}"><img src="${pages[i].url}" alt="${i+1}쪽 원문">${markers}<span class="glass">${glass}</span></button>`
}
function evidence(i){
 const p=pages[i],f=p.lines.find(l=>/상호|예금주|법인명/.test(l.text.replace(/\s/g,'')));
 let line=f||p.lines.find(l=>l.y<.34&&l.text.length>=3)||p.lines[0];
 // Manually located captions in the saved example only.
 if(info.stored&&[1,2,4].includes(i))line={x:.055,y:.244,w:.165,h:.034,text:i===4?'가상 바다':'가상 누리'};
 const footer=info.stored?{x:.84,y:.912,w:.11,h:.04}:p.lines.find(l=>l.y>.79&&/\d\s*\/\s*\d/.test(l.text));
 return {line,footer}
}
function crop(i,line,tight=false){
 const p=pages[i],y=line?.y??.04,span=tight?Math.max(.064,(line?.h||.07)*1.03):Math.max(.105,Math.min(.28,(line?.h??.075)*1.8));
 const top=Math.min(1-span,Math.max(0,y+(line?.h||0)/2-span/2));
 return `<button class="clip" aria-label="${i+1}쪽 근거 확대" data-act="large" data-n="${i}" style="aspect-ratio:${p.width}/${span*p.height}"><img src="${p.url}" alt="${i+1}쪽 원문 일부" style="transform:translateY(-${top*100}%)"></button>`
}
function pairSide(i){
 const p=pages[i],{line,footer}=evidence(i),h=p.hint;
 const markers=[line,footer].filter(Boolean).map(l=>mark([l.x,l.y,l.w,l.h])).join('');
 const name=info.stored&&i===2?'자금 사용 계획서':kinds[byPage(i).kind];
 return `<div class="side"><div class="caption"><b>${i+1}쪽</b>${name}<small>${h.num?h.num+' / '+h.total:p.mode}</small></div>
 ${pageCard(i,markers)}<div class="mobileProof">${crop(i,line,info.stored)}${!line?'<small>판독 줄 없음 · 원문 확인</small>':''}${footer?crop(i,footer,info.stored):''}</div></div>`
}
function drawPair(){
 const i=num,p=pages[i],prev=pages[i-1],sample=info.stored&&i===3;
 const collision=info.pairs[i-1]&&needsReview(info.pairs[i-1]);
 const reason=sample?'신청금액은 같지만 <b>상호가 다르고</b> 쪽 번호가 다시 시작됩니다.':
   collision?'경계 판정에 추가 확인이 필요합니다. 두 쪽의 원문을 대조하세요.':
   p.hint.num===1?'뒤쪽의 인쇄된 쪽 번호가 1부터 시작합니다.':prev.hint.num&&prev.hint.num===prev.hint.total?'앞쪽은 인쇄된 마지막 페이지입니다.':'제목, 신청인과 쪽 번호가 이어지는지 확인하세요.';
 const label={split:'분리 확인',join:'연결 확인',hold:'판단 보류'}[reviews[i]];
 stage.innerHTML=`<div class="work pair">
 <div class="heading"><div class="pairnav"><button data-act="back" aria-label="이전 경계" ${i===1?'disabled':''}>‹</button><select id="boundary" aria-label="대조할 페이지">${pages.slice(1).map((_,j)=>`<option ${j+1===i?'selected':''} value="${j+1}">${j+1} · ${j+2}쪽${reviews[j+1]==='hold'?' 보류':reviews[j+1]?' ✓':info.pairs[j]&&needsReview(info.pairs[j])?' !':''}</option>`).join('')}</select><button data-act="forward" aria-label="다음 경계" ${i===pages.length-1?'disabled':''}>›</button></div>
 <h1>${i+1}쪽부터 새 ${sample?'신청서':'서류'}인가요?</h1><p>${reason}</p></div>
 <div class="spread">${pairSide(i-1)}<div class="seam">${cuts[i]?cut:join}</div>${pairSide(i)}</div>
 <div class="pairmeta"><button data-act="model">${infoIcon} ${info.stored?'저장 예제':'직접 분석'} · 판독 근거${info.vlm?' · VLM 연결됨':''}</button><span>${sample?'계획 합계와 신청금액　5,500만 원':esc(info.name)+' · '+pages.length+'쪽'}</span></div>
 <footer><div><b role="status">${label||'현재 '+(cuts[i]?'분리':'연결')}</b>${undo?'<button data-act="undo">되돌리기</button>':''}${label?'<button data-act="inspect" data-n="'+i+'">원문 검수</button>':''}</div>
 <div class="decisions"><button class="plain" data-act="hold">보류</button><button data-act="join">${join} 이어 붙이기</button><button class="primary" data-act="split">${cut} ${i+1}쪽부터 분리</button></div></footer></div>`;
}
function drawGroups(){
 stage.innerHTML=`<div class="work groups"><div class="grouphead"><div><span>${info.stored?'저장 예제':'직접 분석'}　 /　 총 ${pages.length}쪽</span><h1>서류 <em>${docs.length}</em>묶음</h1></div>
 <div><button data-act="model">판독 근거</button>${undo?'<button data-act="undo">되돌리기</button>':''}</div></div>
 <p>원문을 눌러 검수하거나 쪽 사이의 경계를 대조하세요.　검수 완료 ${docs.filter(d=>d.status==='checked').length}건</p>
 <div class="gallery">${docs.map(d=>{
 const company=d.fields.find(f=>['상호','예금주'].includes(f.label))?.value;
 return `<section class="group"><div class="groupcap"><button data-act="inspect" data-n="${d.start}">${kinds[d.kind]}<small>${esc(company)}</small></button><small>${range(d)} · ${labels[d.status]}</small></div>
 <div class="sheets">${d.pages.map(p=>`<div>${pageCard(p.index,'','inspect')}<div class="paperBar"><b>${p.index+1}쪽</b>${p.index?`<button data-act="pair" data-n="${p.index}">${p.index}·${p.index+1} 대조</button>`:''}</div>
 ${p.index?`<button class="toggle" data-act="${cuts[p.index]?'join':'split'}" data-n="${p.index}">${cuts[p.index]?join+' 앞 묶음과 합치기':cut+' 여기서 분리'}</button>`:''}</div>`).join('')}</div></section>`}).join('')}</div></div>`;
}

function draw(){
 document.body.dataset.view=view;
 for(const b of $('views').children)b.setAttribute('aria-pressed',b.dataset.view===view);
 if(view==='pair')return drawPair();
 if(view==='groups')return drawGroups();
 drawField();
}
function drawField(){
 const d=current(),fields=d.fields;
 focus=fields.find(f=>f.label==='상호')?.options.find(o=>o.page===num)||fields.flatMap(f=>f.options).find(o=>o.page===num)||null;
 stage.innerHTML=`<div class="work fieldview">
 <div class="filetools"><select id="type" aria-label="문서 종류">${kinds.map((name,i)=>`<option value="${i}" ${i===d.kind?'selected':''}>${name}</option>`).join('')}</select>
 <span>${range(d)}</span><button data-act="model">${info.stored?'저장 예제':'직접 분석'} · 판독 근거</button>
 <button id="part" data-do="pdf">분할 PDF 저장</button></div>
 <div class="desk"><svg id="link" aria-hidden="true"><path/></svg><aside><small>원문 검수　 /　 ${range(d)}</small><h1>${kinds[d.kind]}</h1>
 <p>항목의 쪽 번호를 누르면 원문에서 근거를 확인할 수 있습니다.</p><div class="quote" id="quote"></div>
 <div id="near"></div></aside>
 <section class="viewer"><div class="tools"><button data-do="prev" id="prev" aria-label="이전 쪽">‹</button>
 <select id="page" aria-label="원문 페이지">${pages.map((_,i)=>`<option value="${i}">${i+1} / ${pages.length}쪽</option>`).join('')}</select>
 <button data-do="next" id="next" aria-label="다음 쪽">›</button><button data-do="zoom" aria-label="원문 확대">${glass}</button></div>
 <div id="canvas"></div><div id="mini"></div></section>
 <section class="panel"><div class="paneltitle"><b>추출 항목　${fields.length}</b><small id="state"></small></div>
 <div id="issues"></div>
 <div class="fields">${fields.map((f,i)=>`<div class="field"><label for="val${i}">${f.label}</label>
 <input id="val${i}" data-index="${i}" maxlength="120" autocomplete="off" value="${esc(f.value)}" placeholder="직접 입력">
 ${f.options.length?`<button data-do="source" data-n="${i}" aria-label="${f.label} 원문">${f.options[0].page+1}쪽</button>`:'<span>—</span>'}
 <small id="why${i}">${esc(f.value!==f.original?'직접 수정':f.reason)}</small>${f.options.length>1?`<div class="candidates">${f.options.map((o,j)=>`<button data-do="source" data-n="${i}" data-j="${j}">${esc(o.value)} · ${o.page+1}쪽</button>`).join('')}</div>`:''}</div>`).join('')}
 ${fields.length?'':'문서 종류를 지정하면 항목을 다시 추출합니다.'}</div>
 <div class="decide"><button data-do="hold">보류</button><button class="primary" id="done" data-do="done">${markIcon} 검수 완료</button></div>
 <div id="notice" role="status"></div><details><summary>현재 쪽 판독 줄 보기</summary><div class="lines" id="lines"></div></details>
 <button data-act="pair" id="split"></button>${undo?'<button data-act="undo">되돌리기</button>':''}</section></div></div>`;
 paint();reviewState();
}
function drawLink(){
 const svg=$('link'),m=$('canvas')?.querySelector('.mark'),target=stage.querySelector('.field.active');
 if(!svg)return;
 const path=svg.firstElementChild;
 if(!m||!target||innerWidth<=820){path.removeAttribute('d');return}
 const ref=svg.getBoundingClientRect(),a=m.getBoundingClientRect(),b=target.getBoundingClientRect();
 const x=$('canvas').getBoundingClientRect().right-ref.left,y=a.top+a.height/2-ref.top;
 const x2=b.left-ref.left,y2=b.top+b.height/2-ref.top,mid=(x+x2)/2;
 path.setAttribute('d','M'+x+' '+y+' C'+mid+' '+y+' '+mid+' '+y2+' '+x2+' '+y2);
}
window.addEventListener('resize',drawLink);
window.addEventListener('scroll',drawLink,{passive:true});
document.fonts.ready.then(drawLink);
function paint(){
 const p=pages[num],d=current();
 requestAnimationFrame(drawLink);
 $('page').value=num;$('prev').disabled=num===0;$('next').disabled=num===pages.length-1;
 $('canvas').innerHTML=pageCard(num,focus?mark(focus.box):'');
 $('lines').innerHTML=p.lines.map((l,i)=>`<button data-do="line" data-n="${i}">${esc(l.text)}</button>`).join('')||'<p>저장된 판독 줄이 없습니다.</p>';
 $('split').hidden=pages.length<2;
 $('split').textContent=num?num+'·'+(num+1)+'쪽 경계 대조':'1·2쪽 경계 대조';
 $('split').dataset.n=Math.max(1,num);
 $('near').innerHTML=num?`<div class="near"><b>앞쪽 원문　·　${num}쪽</b>${crop(num-1,evidence(num-1).line,info.stored)}<button data-act="pair" data-n="${num}">두 쪽 대조</button></div>`:'';
 const title=focus?num+1+'쪽　'+focus.source:'이 쪽에 선택된 근거가 없습니다.';
 $('quote').textContent=title;
 $('mini').innerHTML=`<button data-act="large" data-n="${num}">${esc(title)}</button>`;
 document.querySelectorAll('.field').forEach((el,i)=>el.classList.toggle('active',d.fields[i].options.includes(focus)));
}
function reviewState(){
 const d=current(),issues=issueList(d);
 $('issues').textContent=issues.length?'확인 필요 · '+issues.join(' / '):'추출값을 원문과 대조해 주세요.';
 requestAnimationFrame(drawLink);
 $('state').textContent=labels[d.status];$('done').disabled=d.kind===5;
}
function reveal(item){
 if(!item)return;
 num=item.page;focus=item;paint();
 if(!matchMedia('(max-width: 820px)').matches)$('canvas').querySelector('.mark')?.scrollIntoView({block:'nearest'});
 else{
   const panel=document.querySelector('.panel'),active=panel.querySelector('.active');
   if(active&&active.getBoundingClientRect().top<document.querySelector('.viewer').getBoundingClientRect().bottom)
     active.scrollIntoView({block:'center'});
 }
}
$('views').onclick=e=>{const b=e.target.closest('button');if(b)switchView(b.dataset.view)};
$('menu').onclick=$('home').onclick=showMenu;
$('close').onclick=closePop;
popup.addEventListener('cancel',closePop);
$('pick').onclick=()=>modal('PDF 분석',`<div class="menu"><label><input id="force" type="checkbox"> 모든 쪽 OCR로 읽기 · 글자가 깨질 때</label><button data-do="pick" class="primary">내 PDF 선택</button><button data-do="sample">예제 직접 분석</button><button data-act="stored">저장 예제 열기</button></div><p>암호 없는 PDF 1개 · 최대 25 MiB · 20쪽<br>분석 중에는 PDF가 외부로 전송되지 않습니다.</p>`);
stage.addEventListener('change',e=>{if(e.target.id==='boundary')switchView('pair',+e.target.value)});
stage.addEventListener('focusin',e=>{
 if(e.target.matches('[data-index]')){
   const item=current().fields[+e.target.dataset.index].options[0];
   if(item){num=item.page;focus=item;paint()}
   else{focus=null;paint()}
 }
});
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-act]');if(!b)return;
 const a=b.dataset.act,n=Number(b.dataset.n??num);
 if(a==='open')$('pick').click();
 if(a==='model')modelDialog();
 if(a==='empty'&&(!dirty()||confirm('검수 기록을 비울까요?')))landing();
 if(a==='stored')stored();
 if(a==='inspect')move(n);
 if(a==='pair')switchView('pair',n);
 if(a==='back'||a==='forward')switchView('pair',num+(a==='back'?-1:1));
 if(a==='large'){
   const line=evidence(n).line;
   enlarge(n,view==='field'&&focus?.page===n?focus:line?{page:n,box:[line.x,line.y,line.w,line.h]}:null);
 }
 if(a==='magnify'){popup.querySelector('.full').classList.toggle('big');centerMark()}
 if(['hold','split','join'].includes(a))decide(n,a);
 if(a==='undo')revert();
});
if(!localQwen&&/^#(application|business|closing|tax|statement|financial|account)$/.test(location.hash))
 location.replace('examples.html'+location.hash);
else if(location.search.includes('upload')||localQwen)landing();
else stored();
