'use strict';
// Pages and fields are owned by the reader. All three views operate on those same objects.
let view='field',reviews={},undo=null,boundaryIndex=1;
const popup=$('pop'),byPage=i=>docs.find(d=>d.start<=i&&d.end>=i);
const dirty=()=>!!info&&(docs.some(changed)||Object.keys(reviews).length||info.actions?.length||info.vlm);
const issueList=d=>flags(d,docs).concat(modelFlags(d),Object.entries(reviews).filter(([i,v])=>v==='hold'&&i>=d.start&&i<=d.end).map(([i])=>Number(i)+1+'쪽 경계 보류'));
const icon=path=>`<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${path}</svg>`;
const cut=icon('<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8 8l12 12M8 16 20 4"/>');
const join=icon('<path d="M5 4v4l7 7 7-7V4M12 15v6"/>');
const glass=icon('<circle cx="10" cy="10" r="6.6"/><path d="m15 15 5 5M7 10h6M10 7v6"/>');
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
function forgetUndo(){undo=null;stage.querySelectorAll('[data-act=undo]').forEach(b=>b.remove())}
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
 ${info?'<button data-act="model">분석 상세</button><button data-act="open">새 PDF 분석</button>':''}
 <button data-act="stored">저장 예제 열기</button>
 <button data-do="sample">15쪽 예제 직접 분석</button>
 <a download href="sample.pdf">예제 PDF 내려받기</a>
 ${localQwen?'':'<a href="examples.html" target="_blank" rel="noopener">기존 7개 예제 · 거래 대조 · 모의 등록</a><a href="ai/report.md" target="_blank" rel="noopener">국내 서식 평가 기록</a>'}
 ${info?'<button id="reset" data-act="empty">검수 기록 비우기</button>':''}
 </div><p>PDF는 브라우저에서 처리합니다. 결과 JSON에는 원문과 편집값이 포함됩니다. 실제 금융기관에 등록하지 않습니다.</p>`)
}
function modelDialog(){
 const d=current();
 modal('분석 상세',`<div id="models"><b>${esc(info.name)}</b> · ${info.stored?'저장 예제':'직접 분석'}
 <p>${range(d)} · ${kinds[d.kind]}<br>${esc(d.reason)} · ${esc(d.basis)}</p>${modelPanel()}
 ${localQwen?'':'<details><summary>별도 실험 · 국내 서식 3기관</summary><p>현재 PDF와 다른 평가 자료입니다. 경계 10곳에서 규칙은 6곳, CNN은 9곳, Qwen과 보조 판정은 6곳을 맞혔습니다. Qwen은 2곳을 보류했습니다. 3·4쪽은 규칙만 올바르게 분리했습니다.</p><a href="ai/report.md" target="_blank" rel="noopener">평가 기준과 경계별 결과 열기 ↗</a></details>'}</div>`);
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
 $('analysis').hidden=false;
 boundaryIndex=info.stored?3:(info.pairs.find(needsReview)?.right??2)-1;
 const priority=docs.find(d=>d.fields.some(f=>f.options.length>1))||docs.find(d=>d.fields.some(f=>f.reason))||docs[0];
 openDoc(priority);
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
function openDoc(d){
 const f=d.fields.find(f=>f.options.length>1)||d.fields.find(f=>f.reason&&f.options.length);
 move(f?.options[0].page??d.start);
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
 const collision=pendingPair(i);
 const reason=sample?'신청금액은 같지만 <b>상호가 다르고</b> 쪽 번호가 다시 시작됩니다.':
   collision?'경계 판정에 추가 확인이 필요합니다. 두 쪽의 원문을 대조하세요.':
   p.hint.num===1?'뒤쪽의 인쇄된 쪽 번호가 1부터 시작합니다.':prev.hint.num&&prev.hint.num===prev.hint.total?'앞쪽은 인쇄된 마지막 페이지입니다.':'제목, 신청인과 쪽 번호가 이어지는지 확인하세요.';
 const label={split:'분리 확인',join:'연결 확인',hold:'판단 보류'}[reviews[i]];
 stage.innerHTML=`<div class="work pair">
 <div class="heading"><div class="pairnav"><button data-act="back" aria-label="이전 경계" ${i===1?'disabled':''}>‹</button><select id="boundary" aria-label="대조할 페이지">${pages.slice(1).map((_,j)=>`<option ${j+1===i?'selected':''} value="${j+1}">${j+1} · ${j+2}쪽${reviews[j+1]==='hold'?' 보류':reviews[j+1]?' ✓':info.pairs[j]&&needsReview(info.pairs[j])?' !':''}</option>`).join('')}</select><button data-act="forward" aria-label="다음 경계" ${i===pages.length-1?'disabled':''}>›</button></div>
 <h1>${i}·${i+1}쪽은 현재 ${cuts[i]?'분리되어':'이어져'} 있습니다</h1><p>${reason}</p></div>
 <div class="spread">${pairSide(i-1)}<div class="seam">${cuts[i]?cut:join}</div>${pairSide(i)}</div>
 <div class="pairmeta"><button data-act="inspect" data-n="${i}">← 서류 검수로 돌아가기</button><span>${sample?'계획 합계와 신청금액　5,500만 원':esc(info.name)+' · '+pages.length+'쪽'}</span></div>
 <footer><div><b role="status">${label||'현재 '+(cuts[i]?'분리':'연결')}</b>${undo?'<button data-act="undo">되돌리기</button>':''}${label?'<button data-act="inspect" data-n="'+i+'">원문 검수</button>':''}</div>
 <div class="decisions"><button class="plain" data-act="hold">보류</button><button data-act="join">${join} ${cuts[i]?'이어 붙이기':'연결 유지'}</button><button class="primary" data-act="split">${cut} ${cuts[i]?'분리 유지':(i+1)+'쪽부터 분리'}</button></div></footer></div>`;
}
function drawGroups(){
 stage.innerHTML=`<div class="work groups"><div class="grouphead"><div><span>${info.stored?'저장 예제':'직접 분석'}　 /　 총 ${pages.length}쪽</span><h1>서류 구성</h1></div>
 <div>${undo?'<button data-act="undo">되돌리기</button>':''}</div></div>
 <p>서류 ${docs.length}건 중 ${docs.filter(d=>d.status==='checked').length}건 검수 완료　·　쪽 번호를 눌러 앞뒤 원문을 대조할 수 있습니다.</p>
 <div class="gallery">${docs.map(d=>{
 const company=d.fields.find(f=>['상호','예금주'].includes(f.label))?.value;
 return `<section class="group"><div class="groupcap"><button data-act="inspect" data-n="${d.start}">${kinds[d.kind]}<small>${esc(company)}</small></button><small>${range(d)} · ${labels[d.status]}${d.status==='pending'&&issueList(d).length?' · 확인 필요':''}</small></div>
 <div class="sheets">${d.pages.map(p=>`<div>${pageCard(p.index,'','inspect')}<div class="paperBar"><b>${p.index+1}쪽</b>${p.index?`<button data-act="pair" data-n="${p.index}" class="${pendingPair(p.index)?'flagged':''}">${pendingPair(p.index)?'! ':''}${p.index}·${p.index+1} 대조</button>`:''}</div>
 </div>`).join('')}</div></section>`}).join('')}</div></div>`;
}

function draw(){
 document.body.dataset.view=view;
 for(const b of $('views').children)b.setAttribute('aria-pressed',b.dataset.view===(view==='pair'?'groups':view));
 $('docCount').textContent=docs.length;
 if(view==='pair')return drawPair();
 if(view==='groups')return drawGroups();
 drawField();
}
const leftIcon=icon('<path d="m15 6-6 6 6 6"/>'),rightIcon=icon('<path d="m9 6 6 6-6 6"/>');
const warningIcon=icon('<circle cx="12" cy="12" r="9"/><path d="M12 7v6m0 3v.5"/>');
const fileIcon=icon('<path d="M5 3h9l5 5v13H5zM14 3v6h5M9 13h6M9 17h5"/>');
const playIcon=icon('<path d="M6 4v16l13-8z"/>');
const pendingPair=i=>reviews[i]==='hold'||(!reviews[i]&&info.pairs[i-1]&&needsReview(info.pairs[i-1]));
const blocking=d=>d.kind===5||d.fields.some(f=>f.options.length>1&&!f.value)||
 issueList(d).some(t=>/형식 확인|날짜 확인|금액 또는 단위 확인|날짜 순서 확인|경계 보류/.test(t));
const blankHint=f=>f.options.length>1?'선택 또는 직접 입력':'직접 입력';
let activeIndex=-1;
function fieldRow(f,i){
 const conflict=f.options.length>1;
 const separate=conflict&&f.options.some(o=>o.page!==f.options[0].page||o.box.join()!==f.options[0].box.join());
 return `<div class="field ${conflict?'conflict':''}">
 <div class="entry"><label for="val${i}">${f.label}</label>
 <input id="val${i}" data-index="${i}" maxlength="120" autocomplete="off" value="${esc(f.value)}" placeholder="${blankHint(f)}" aria-describedby="why${i}">
 ${f.options.length?`<button data-do="source" data-n="${i}" aria-label="${f.label} 원문">${f.options[0].page+1}쪽 ${rightIcon}</button>`:'<span>—</span>'}</div>
 <small id="why${i}"></small>
 ${conflict?`<div class="candidates">${f.options.map((o,j)=>`<button data-act="choose" data-n="${i}" data-j="${j}" aria-pressed="false"><i></i>${esc(o.value)}</button>${separate?`<button class="proof" data-act="evidence" data-n="${i}" data-j="${j}">${o.page+1}쪽 근거</button>`:''}`).join('')}</div>`:''}</div>`
}
function drawField(){
 const d=current(),fields=d.fields,k=docs.indexOf(d);
 const candidates=fields.filter(f=>f.options.some(o=>o.page===num));
 const first=candidates.find(f=>f.options.length>1&&!f.value)||candidates.find(f=>f.reason&&!f.value)||candidates[0];
 activeIndex=fields.indexOf(first);
 focus=first?.options.find(o=>o.page===num&&o.value===first.value)||first?.options.find(o=>o.page===num)||null;
 const choices=docs.map((doc,j)=>{
   const name=doc.fields.find(f=>['상호','예금주'].includes(f.label))?.value;
   return `<option value="${j}" ${k===j?'selected':''}>${esc(name||kinds[doc.kind])} · ${range(doc)}</option>`;
 }).join('');
 stage.innerHTML=`<div class="work fieldview">
 <section class="viewer" aria-label="원문"><div class="tools">
 <span class="origin">${fileIcon} ${info.stored?'저장 예제':'직접 분석'}${info.stored?`<button data-act="rerun" aria-label="예제 직접 분석">${playIcon}직접 분석</button>`:''}</span>
 <div class="paging"><button data-do="prev" id="prev" aria-label="이전 쪽">${leftIcon}</button>
 <select id="page" aria-label="원문 페이지">${pages.map((_,i)=>`<option value="${i}">${i+1} / ${pages.length}쪽</option>`).join('')}</select>
 <button data-do="next" id="next" aria-label="다음 쪽">${rightIcon}</button></div>
 <div class="viewtools"><button data-act="fit" aria-label="전체 페이지 맞춤" title="전체 페이지 맞춤">${icon('<path d="M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5"/>')}</button><button data-do="zoom" aria-label="원문 확대">${glass}</button></div></div>
 <div id="canvas"></div></section>
 <section class="panel" aria-label="추출 항목">
 <div class="switcher"><select id="doc" aria-label="검수할 서류">${choices}</select>
 <span>${k+1} / ${docs.length}건</span><button data-do="doc" data-n="${k-1}" aria-label="이전 서류" ${k?'':'disabled'}>${leftIcon}</button><button data-do="doc" data-n="${k+1}" aria-label="다음 서류" ${k===docs.length-1?'disabled':''}>${rightIcon}</button></div>
 <div class="paneltitle"><h1><span aria-hidden="true">${kinds[d.kind]}${icon('<path d="m6 9 6 6 6-6"/>')}</span><select id="type" aria-label="문서 종류">${kinds.map((name,i)=>`<option value="${i}" ${i===d.kind?'selected':''}>${name}</option>`).join('')}</select></h1><span id="state"></span></div>
 <div class="fields">${fields.map(fieldRow).join('')||'<p>제목을 확인하고 문서 종류를 지정하면 항목을 다시 추출합니다.</p>'}</div>
 <div id="issues"></div>
 <div class="decide"><button data-do="hold">보류</button><button class="primary" id="done" data-do="done">${markIcon} 검수 완료</button></div>
 <div id="notice" role="status"></div>
 <div class="secondary"><button data-act="pair" id="split"></button><button id="part" data-do="pdf">분할 PDF 저장</button>${undo?'<button data-act="undo">되돌리기</button>':''}</div>
 <details><summary>현재 쪽 판독 줄 보기</summary><div class="lines" id="lines"></div></details>
 </section></div>`;
 paint();reviewState();
}
function alignMark(){
 const v=$('canvas'),sheet=v?.querySelector('.sheet');
 if(!sheet||v.classList.contains('fit'))return;
 const m=sheet.querySelector('.mark');
 const compact=innerWidth<=820;
 const [x,,w]=focus?.box||[0,0,1];
 // Keep a small field readable, even on narrow screens. Include its label where space permits.
 const width=compact?Math.max(1,Math.min(1.43,.86/Math.max(.01,w))):1;
 sheet.style.width=100*width+'%';
 const keepLabel=(x+w)*sheet.offsetWidth < v.clientWidth*.94;
 v.scrollLeft=m&&!keepLabel?Math.max(0,(x+w/2)*sheet.offsetWidth-v.clientWidth*.53):0;
 v.scrollTop=m?Math.max(0,m.offsetTop+m.offsetHeight/2-v.clientHeight*(compact ? .64 : .46)):0;
}
window.addEventListener('resize',alignMark);
document.fonts.ready.then(alignMark);
function paint(){
 const p=pages[num];
 $('page').value=num;$('prev').disabled=num===0;$('next').disabled=num===pages.length-1;
 const canvas=$('canvas');
 canvas.classList.remove('fit');
 canvas.innerHTML=pageCard(num,focus?mark(focus.box):'');
 const img=canvas.querySelector('img');
 img.style.aspectRatio=p.width+'/'+p.height;
 img.onload=alignMark;
 alignMark();
 $('lines').innerHTML=p.lines.map((l,i)=>`<button data-do="line" data-n="${i}">${esc(l.text)}</button>`).join('')||'<p>저장된 판독 줄이 없습니다.</p>';
 $('split').hidden=pages.length<2;
 $('split').textContent=num?num+'·'+(num+1)+'쪽 대조':'1·2쪽 대조';
 $('split').dataset.n=Math.max(1,num);
 stage.querySelectorAll('.field').forEach((el,i)=>el.classList.toggle('active',activeIndex===i));
}
function reviewState(){
 const d=current(),issues=issueList(d);
 const other=issues.filter(t=>!d.fields.some(f=>!f.value&&t===f.label+' '+(f.reason||'미입력')));
 const comparison=t=>{
   const label=t.split(' ')[0];
   const field=d.fields.find(f=>f.label===label);
   if(!t.endsWith(' 불일치')||!field)return esc(t);
   const sameKey=f=>(f.label==='예금주'?'상호':f.label)===(label==='예금주'?'상호':label);
   const ref=docs.find(doc=>doc!==d&&doc.fields.some(f=>sameKey(f)&&f.value&&f.value.replace(/\s/g,'')!==field.value.replace(/\s/g,'')));
   if(!ref)return esc(t);
   const item=ref.fields.find(sameKey);
   return esc(t)+' · '+esc(item.value)+` <button data-act="compare" data-n="${docs.indexOf(ref)}" data-key="${ref.fields.indexOf(item)}">${range(ref)} 확인 ›</button>`;
 };
 const warnings=info.pairs.filter(p=>pendingPair(p.right-1)&&p.right-1>=d.start&&p.right-1<=d.end);
 const open=$('issues').querySelector('details')?.open;
 $('issues').innerHTML=(other.length?`<details ${open?'open':''}><summary>${warningIcon} ${other.some(t=>t.endsWith(' 불일치'))?'서류 간 차이와 확인 사항':'추가 확인 항목'} · ${other.length}건</summary><ul>${other.map(t=>'<li>'+comparison(t)+'</li>').join('')}</ul></details>`:'')+
 warnings.map(p=>`<button data-act="pair" data-n="${p.right-1}">${p.right-1}·${p.right}쪽 경계 확인 ${rightIcon}</button>`).join('');
 d.fields.forEach((f,i)=>{
   const row=$('val'+i).closest('.field'),why=$('why'+i);
   row.classList.toggle('missing',!f.value);
   if(!f.value&&f.options.length>1)why.innerHTML=warningIcon+'값 충돌 · 원문에 맞는 값을 선택하거나 입력하세요.';
   else why.textContent=!f.value?'원문 확인 필요 · '+(f.reason||'미입력'):f.value!==f.original?(f.options.some(o=>o.value===f.value)?'직접 선택':'직접 수정'):f.reason;
   row.querySelectorAll('[data-act=choose]').forEach(b=>b.setAttribute('aria-pressed',f.options[+b.dataset.j].value===f.value));
   const source=row.querySelector('[data-do=source]');
   if(source)source.firstChild.textContent=((f.options.find(o=>o.value===f.value)||f.options[0]).page+1)+'쪽 ';
 });
 $('state').textContent=d.status==='pending'&&issues.length?'확인 필요':labels[d.status];
 $('state').className=d.status==='pending'&&issues.length?'warning':'';
 $('done').disabled=blocking(d)||d.status==='checked';stage.querySelector('[data-do=hold]').disabled=d.status==='hold';
}
function reveal(item,index=-1){
 activeIndex=index;focus=item||null;
 if(item)num=item.page;
 paint();
}
function selectField(i){
 const f=current().fields[i];
 reveal(f.options.find(o=>o.value===f.value)||f.options[0],i);
}
function choose(i,j){
 const option=current().fields[i].options[j],el=$('val'+i);
 el.value=option.value;
 el.dispatchEvent(new Event('input',{bubbles:true}));
 reveal(option,i);
}
$('views').onclick=e=>{const b=e.target.closest('button');if(b)switchView(b.dataset.view)};
$('menu').onclick=$('home').onclick=showMenu;
$('close').onclick=closePop;
popup.addEventListener('cancel',closePop);
$('pick').onclick=()=>modal('PDF 분석',`<div class="menu"><label><input id="force" type="checkbox"> 모든 쪽 OCR로 읽기 · 글자가 깨질 때</label><button data-do="pick" class="primary">내 PDF 선택</button><button data-do="sample">예제 직접 분석</button><button data-act="stored">저장 예제 열기</button></div><p>암호 없는 PDF 1개 · 최대 25 MiB · 20쪽<br>분석 중에는 PDF가 외부로 전송되지 않습니다.</p>`);
stage.addEventListener('change',e=>{
 if(e.target.id==='boundary')switchView('pair',+e.target.value);
 if(e.target.id==='doc')openDoc(docs[+e.target.value]);
});
stage.addEventListener('focusin',e=>{
 if(e.target.matches('[data-index]'))selectField(+e.target.dataset.index);
});
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-act]');if(!b)return;
 const a=b.dataset.act,n=Number(b.dataset.n??num);
 if(a==='compare'){openDoc(docs[n]);selectField(+b.dataset.key)}
 if(a==='choose')choose(n,+b.dataset.j);
 if(a==='fit'){
   const v=$('canvas');
   if(v.classList.toggle('fit')){v.scrollTop=v.scrollLeft=0}
   else alignMark();
 }
 if(a==='evidence')reveal(current().fields[n].options[+b.dataset.j],n);
 if(a==='rerun'&&(!dirty()||confirm('검수 기록을 지우고 예제를 분석할까요?')))start();
 if(a==='open')$('pick').click();
 if(a==='model'&&info)modelDialog();
 if(a==='empty'&&(!dirty()||confirm('검수 기록을 비울까요?')))landing();
 if(a==='stored')stored();
 if(a==='inspect')move(n);
 if(a==='pair')switchView('pair',n);
 if(a==='back'||a==='forward')switchView('pair',num+(a==='back'?-1:1));
 if(a==='large'){
   const line=evidence(n).line;
   enlarge(n,view==='field'?focus:line?{page:n,box:[line.x,line.y,line.w,line.h]}:null);
 }
 if(a==='magnify'){popup.querySelector('.full').classList.toggle('big');centerMark()}
 if(['hold','split','join'].includes(a))decide(n,a);
 if(a==='undo')revert();
});
if(!localQwen&&/^#(application|business|closing|tax|statement|financial|account)$/.test(location.hash))
 location.replace('examples.html'+location.hash);
else if(location.search.includes('upload')||localQwen)landing();
else stored();
