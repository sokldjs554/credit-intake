'use strict';
const $=id=>document.getElementById(id),stage=$('stage');
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const {kinds,boundaries,classify,group,extract,flags}=Intake;
let pages=[],cuts=[],docs=[],num=0,focus=null,zoom=1,session=null,info=null,revision=0;
const current=()=>docs.find(d=>num>=d.start&&num<=d.end);
const range=d=>(d.start===d.end?d.start+1:(d.start+1)+'–'+(d.end+1))+'쪽';
function reset(){
 clearModels();
 for(const p of pages)URL.revokeObjectURL(p.url);
 pages=[];cuts=[];docs=[];focus=null;num=0;zoom=1;info=null;revision++;
 $('reset').hidden=$('pick').hidden=$('save').hidden=true;
}
function landing(error=''){
 reset();
 stage.innerHTML='<section class="landing"><div class="intro"><div><span class="badge">브라우저에서 직접 분석</span>'+
 '<h1>한 파일에 담긴 서류를<br>한 건씩 검수하세요.</h1>'+
 '<p class="lead">여신 신청서, 사업자등록증, 재무제표, 납세증명서, 거래내역서를 구분하고 추출한 값과 원문을 함께 보여줍니다.</p>'+
 '<div class="steps">CNN 경계 검토<i></i>유형 분류<i></i>정보 추출<i></i>원문 검수</div></div>'+
 '<div class="drop" id="drop"><span class="stack"></span><h2>PDF를 여기에 놓으세요</h2><small>최대 25 MiB · 20쪽 · 암호 없는 PDF</small>'+
 (error?'<p role="alert" class="error">'+esc(error)+'</p>':'')+
 '<label class="note"><input type="checkbox" id="force"> 모든 쪽 OCR로 읽기 · 글자가 깨질 때</label><button data-do="pick" class="primary">내 PDF 선택</button><button data-do="sample">15쪽 예제 직접 분석</button>'+
 '<small>PDF는 이 기기에서 처리합니다.<br>공용 기기에서는 사용 후 비우기를 눌러 주세요.</small></div></div></section>';
 const drop=$('drop');
 drop.ondragover=e=>{e.preventDefault();drop.classList.add('drag')};
 drop.ondragleave=()=>drop.classList.remove('drag');
 drop.ondrop=e=>{e.preventDefault();if(e.dataTransfer.files.length===1)start(e.dataTransfer.files[0]);else landing('PDF를 한 번에 한 개씩 선택하세요.')};
}
const libs=new Map();
function script(url){
 if(!libs.has(url))libs.set(url,new Promise((ok,bad)=>{
   const s=document.createElement('script');s.src=url;s.onload=ok;
   s.onerror=()=>{libs.delete(url);bad(new Error('load'))};document.head.append(s);
 }));
 return libs.get(url);
}
function status(job,label,fraction,detail=''){
 if(session!==job)return;
 $('activity').textContent=label;$('meter').value=fraction;$('detail').textContent=detail;
}
function check(job){if(job!==session)throw new Error('cancelled')}
function stop(job){
 job.abort.abort();job.worker?.terminate();job.task?.destroy().catch(()=>{});
}
function textLines(items,view){
 const tokens=[];
 for(const item of items){
  if(!item.str?.trim())continue;
  const [x,y]=view.convertToViewportPoint(item.transform[4],item.transform[5]);
  const h=Math.hypot(item.transform[2],item.transform[3])*view.scale;
  if(h<2||x< -1||y<0||x>view.width||y>view.height+1)continue;
  tokens.push({x,y:y-h*.85,w:item.width*view.scale,h,text:item.str.trim()});
 }
 const rows=[];
 for(const t of tokens.sort((a,b)=>a.y-b.y)){
  const row=rows.at(-1);
  if(row&&Math.abs(row[0].y-t.y)<Math.max(3,Math.min(t.h,row[0].h)*.65))row.push(t);
  else rows.push([t]);
 }
 return rows.map(r=>{
   r.sort((a,b)=>a.x-b.x);
   const a=r[0].x,b=Math.min(...r.map(t=>t.y));
   return {text:r.map(t=>t.text).join(' '),x:a/view.width,y:b/view.height,
     w:(Math.max(...r.map(t=>t.x+t.w))-a)/view.width,h:(Math.max(...r.map(t=>t.y+t.h))-b)/view.height};
 });
}
function prepare(ctx,w,h){
 const image=ctx.getImageData(0,0,w,h),a=image.data;
 for(let i=0;i<a.length;i+=4)a[i]=a[i+1]=a[i+2]=(a[i]+a[i+1]+a[i+2])>390?255:0;
 // Suppress long table rules on the OCR copy only.
 for(const [len,count,step,stride] of [[w,h,4,4*w],[h,w,4*w,4]]){
  for(let j=0;j<count;j++){
   let run=0;
   for(let k=0;k<=len;k++){
    if(k<len&&!a[j*stride+k*step])run++;
    else{
     if(run>len*.08)for(let z=k-run;z<k;z++){
       const x=j*stride+z*step;a[x]=a[x+1]=a[x+2]=255;
     }
     run=0;
    }
   }
  }
 }
 ctx.putImageData(image,0,0);
}
function ocrLines(tsv,w,h){
 const rows=[];
 for(const line of tsv.split('\n')){
  const s=line.split('\t');
  if(s[0]==='4')rows.push({x:+s[6]/w,y:+s[7]/h,w:+s[8]/w,h:+s[9]/h,words:[],scores:[]});
  if(s[0]==='5'&&rows.length&&s[11]){
    rows.at(-1).words.push(s[11]);rows.at(-1).scores.push(+s[10]);
  }
 }
 return rows.filter(r=>r.words.length).map(({words,scores,...r})=>({...r,text:words.join(' '),conf:Math.round(scores.reduce((a,b)=>a+b,0)/scores.length)}));
}
async function limited(promise){
 let timer;
 try{return await Promise.race([promise,new Promise((_,fail)=>{timer=setTimeout(()=>fail(Error('timeout')),90000)})])}
 finally{clearTimeout(timer)}
}
async function recognize(job,canvas){
 if(!job.worker){
   job.problem='한글 OCR 파일을 불러오지 못했습니다. 네트워크와 브라우저의 WebAssembly 지원을 확인하세요.';
   status(job,'한글 OCR 준비 중',job.i/job.n,'첫 실행에는 인식 엔진과 언어 파일을 받습니다.');
   await script('reader/tesseract.min.js');check(job);
   const base=new URL('reader/',location.href).href;
   let fail;
   const failed=new Promise((_,reject)=>{fail=reject});
   const worker=Tesseract.createWorker('kor',1,{langPath:base,workerPath:base+'worker.min.js',workerBlobURL:false,
    corePath:base+'core.js',cacheMethod:'none',errorHandler:fail,
    logger:m=>{
      if(m.status==='recognizing text')status(job,(job.i+1)+' / '+job.n+'쪽 · 한글 OCR',(job.i+m.progress*.97)/job.n,'스캔한 페이지에서 글자와 위치를 읽고 있습니다.');
    }});
   worker.then(w=>{if(session!==job)w.terminate()},()=>{});
   job.worker=await limited(Promise.race([worker,failed]));
   check(job);await job.worker.setParameters({tessedit_pageseg_mode:'6'});
 }
 job.problem='OCR 처리 중 문제가 발생했습니다. 해상도를 낮춰 다시 시도해 주세요.';
 const ctx=canvas.getContext('2d');
 prepare(ctx,canvas.width,canvas.height);
 const {data}=await limited(job.worker.recognize(canvas,{},{tsv:true,text:true}));
 return ocrLines(data.tsv,canvas.width,canvas.height);
}
async function start(file){
 if(session)return;
 const force=$('force')?.checked||false;
 reset();
 const job=session={abort:new AbortController(),problem:'PDF를 열 수 없습니다. 손상 여부와 파일 형식을 확인하세요.'};
 stage.innerHTML='<section class="landing"><div class="drop wait"><span class="badge">기기 안에서 처리 중</span><h2 id="activity" role="status">PDF 준비 중</h2><progress id="meter" max="1" value="0"></progress><p id="detail" class="note">원본은 외부로 전송되지 않습니다.</p><button data-do="cancel">분석 취소</button></div></section>';
 const begin=performance.now();
 try{
   if(!file){
     job.problem='예제 PDF를 내려받지 못했습니다. 다시 시도해 주세요.';
     const res=await fetch('sample.pdf',{signal:job.abort.signal});
     if(!res.ok)throw Error();
     file=new File([await res.blob()],'여신 서류 예제.pdf',{type:'application/pdf'});
   }
   check(job);
   if(file.size>25*1024**2){job.problem='25 MiB를 초과했습니다. PDF를 나눠서 선택하세요.';throw Error()}
   if(!file.size||!(await file.slice(0,1024).text()).includes('%PDF-')){job.problem='유효한 PDF 파일을 선택하세요.';throw Error()}
   job.problem='PDF 판독기를 준비할 수 없습니다. 최신 브라우저로 다시 시도하세요.';
   const pdf=await import('./reader/pdf.min.js');
   pdf.GlobalWorkerOptions.workerSrc='./reader/pdf.worker.min.js';
   const bytes=new Uint8Array(await file.arrayBuffer());check(job);
   const sha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
   check(job);
   job.problem='PDF를 읽을 수 없습니다. 파일 손상 여부를 확인하세요.';
   const base=new URL('reader/',location.href).href;
   job.task=pdf.getDocument({data:bytes,isEvalSupported:false,maxImageSize:32000000,enableXfa:false,
     cMapUrl:base+'cmaps/',cMapPacked:true,standardFontDataUrl:base+'standard_fonts/',wasmUrl:base+'wasm/'});
   const doc=await limited(job.task.promise);check(job);
   job.n=doc.numPages;
   if(job.n>20||!job.n){job.problem='한 번에 1~20쪽까지 처리할 수 있습니다.';throw Error()}
   for(job.i=0;job.i<job.n;job.i++){
     check(job);
     const i=job.i;
     job.problem=(i+1)+'쪽을 렌더링하지 못했습니다. 일반 PDF로 다시 저장해 주세요.';
     status(job,(i+1)+' / '+job.n+'쪽 · 원문 읽는 중',i/job.n*.9);
     const page=await doc.getPage(i+1),native=page.getViewport({scale:1});
     const longest=Math.max(native.width,native.height);
     if(!Number.isFinite(longest)||Math.min(native.width,native.height)<longest/12)throw Error('page size');
     const viewport=page.getViewport({scale:Math.min(1750/longest,Math.max(1,1410/longest))});
     const canvas=document.createElement('canvas');
     canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
     const ctx=canvas.getContext('2d',{willReadFrequently:true});
     await page.render({canvas,canvasContext:ctx,viewport}).promise;
     const thumb=feature(canvas);
     const blob=await new Promise(ok=>canvas.toBlob(ok,'image/jpeg',.94));
     let lines=textLines((await page.getTextContent().catch(()=>({items:[]}))).items,viewport);
     const sparse=force||lines.map(l=>l.text).join('').replace(/[\s\uFFFD]/g,'').length<16||!lines.some(l=>/[가-힣A-Za-z]/.test(l.text));
     if(sparse){check(job);lines=await recognize(job,canvas)}
     check(job);
     pages.push({thumb,index:i,lines,hint:classify(lines),mode:sparse?'OCR':'PDF 텍스트',url:URL.createObjectURL(blob),
       width:native.width,height:native.height});
     page.cleanup();canvas.width=canvas.height=0;
   }
   check(job);cuts=boundaries(pages);docs=group(pages,cuts);
   const pairs=await analyzePairs(job);check(job);
   if(localQwen)sourcePDF=file;
   info={sha256,pairs,name:file.name,elapsedMs:Math.round(performance.now()-begin),ocr:pages.filter(p=>p.mode==='OCR').length};
   $('reset').hidden=$('pick').hidden=$('save').hidden=false;
   draw();
 }catch(e){
   if(job===session)landing(e?.name==='PasswordException'?'암호가 설정된 PDF입니다. 암호가 없는 사본을 선택하세요.':job.problem);
 }finally{stop(job);if(session===job)session=null}
}

const labels={pending:'미검수',hold:'보류',checked:'검수 완료'};
function tabs(){
 $('counts').textContent=pages.length+'쪽 · '+docs.length+'건 · 검수 완료 '+docs.filter(d=>d.status==='checked').length+'건';
 $('tabs').innerHTML=docs.map((d,i)=>'<button data-do="doc" data-n="'+i+'" aria-pressed="'+(d===current())+'">'+
 kinds[d.kind]+'<small>'+range(d)+' · '+labels[d.status]+'</small></button>').join('');
 const tab=$('tabs').querySelector('[aria-pressed=true]');
 $('tabs').scrollLeft=tab.offsetLeft-$('tabs').offsetLeft-20;
}
function paint(){
 const p=pages[num],container=$('canvas'),doc=current();
 $('page').value=num;
 $('prev').disabled=num===0;$('next').disabled=num===pages.length-1;
 $('split').disabled=num===0;
 $('split').textContent=!num?'첫 쪽':cuts[num]?'앞 문서와 병합':'여기서 분할';
 const expanded=$('explain')?.open;
 $('models').innerHTML=modelPanel();
 if(expanded&&$('explain'))$('explain').open=true;
 $('method').textContent=p.mode;
 $('move').textContent=range(doc)+' · '+doc.reason+' · '+doc.basis;
 const pct=n=>Math.max(0,Math.min(1,n))*100+'%';
 let marker='';
 if(focus?.page===num){
   const [x,y,w,h]=focus.box;
   marker='<div class="mark" style="left:'+pct(x-.006)+';top:'+pct(y-.006)+';width:'+pct(Math.min(w+.012,1-x))+';height:'+pct(h+.012)+'"></div>';
 }
 container.innerHTML='<div class="paper" style="width:'+zoom*92+'%;max-width:'+(zoom*880)+'px;aspect-ratio:'+p.width+'/'+p.height+'"><img alt="'+(num+1)+'쪽 원문" src="'+p.url+'">'+marker+'</div>';
 const paper=container.firstElementChild;
 const mark=paper.querySelector('.mark');
 container.scrollTop=mark?mark.offsetTop-container.clientHeight*.4:0;
 container.scrollLeft=mark?mark.offsetLeft+mark.offsetWidth/2-container.clientWidth/2:0;
 $('zoom').textContent=zoom===1?'확대':'맞춤';
 $('lines').innerHTML=p.lines.map((l,i)=>'<button data-do="line" data-n="'+i+'">'+esc(l.text)+'</button>').join('')||'<p>읽을 수 있는 글자가 없습니다.</p>';
 $('quote').textContent=focus?.page===num?(num+1)+'쪽 근거　'+focus.source:'값 옆의 쪽 번호를 누르면 해당 원문이 강조됩니다.';
 document.querySelectorAll('.field').forEach((el,i)=>el.classList.toggle('active',doc.fields[i].options.includes(focus)));
}
function reviewState(){
 const d=current(),issues=flags(d,docs).concat(modelFlags(d));
 $('issues').textContent=issues.length?'확인 필요 · '+issues.join(' / '):'자동 점검에서 충돌을 찾지 못했습니다. 원문과 값을 대조하세요.';
 $('state').textContent=labels[d.status];
 $('done').disabled=d.kind===5;
 tabs();
}
function draw(){
 const d=current();
 focus=d.fields.flatMap(f=>f.options).find(o=>o.page===num)||null;
 stage.innerHTML='<div class="work"><section class="strip"><span class="note" id="counts"></span><div class="tabs" id="tabs"></div></section>'+
 '<div class="desk"><section class="viewer"><div class="tool"><div class="row"><button id="prev" aria-label="이전 쪽" data-do="prev">‹</button>'+
 '<select id="page" aria-label="원문 페이지">'+pages.map((p,i)=>'<option value="'+i+'">'+(i+1)+' / '+pages.length+'쪽</option>').join('')+'</select>'+
 '<button id="next" aria-label="다음 쪽" data-do="next">›</button></div><button id="split" data-do="split"></button><button id="zoom" data-do="zoom"></button></div>'+
 '<div class="canvas" id="canvas"></div></section>'+
 '<section class="panel"><div><div class="row"><span class="badge">직접 분석 · <span id="method"></span></span><small id="state"></small></div>'+
 '<div class="row" style="margin-top:12px"><select id="type" aria-label="문서 종류">'+kinds.map((k,i)=>'<option value="'+i+'" '+(d.kind===i?'selected':'')+'>'+k+'</option>').join('')+
 '</select><button data-do="pdf" id="part">분할 PDF 저장</button></div><p id="move" class="note"></p>'+
 '<div id="models"></div><div class="tip" id="issues" role="status"></div><div class="fields">'+
 d.fields.map((f,i)=>'<div class="field"><label for="val'+i+'">'+f.label+'</label><input id="val'+i+'" data-index="'+i+'" maxlength="120" autocomplete="off" value="'+esc(f.value)+'" placeholder="직접 입력">'+
 (f.options.length?'<button data-do="source" data-n="'+i+'" aria-label="'+f.label+' 원문">'+(f.options[0].page+1)+'쪽</button>':'<span>—</span>')+
 '<small id="why'+i+'">'+esc(f.value!==f.original?'직접 수정':f.reason)+'</small>'+
 (f.options.length>1?'<div class="candidates">'+f.options.map((o,j)=>'<button data-do="source" data-n="'+i+'" data-j="'+j+'">'+esc(o.value)+' · '+(o.page+1)+'쪽</button>').join('')+'</div>':'')+'</div>').join('')+
 (d.fields.length?'':'<p class="note">위에서 문서 종류를 지정하면 현재 쪽 묶음에서 해당 항목을 다시 찾습니다.</p>')+
 '</div><p class="quote" id="quote"></p><details><summary>현재 쪽 판독 줄 보기</summary><div id="lines" class="lines"></div></details>'+
 '<div class="decide"><button data-do="hold">보류</button><button class="primary" id="done" data-do="done">검수 완료</button></div>'+
 '<p id="notice" role="status" class="note"></p><p class="endnote">분할 PDF는 선택 문서를 이미지로 다시 저장합니다. 결과 JSON에는 원문 근거와 최종 수정값이 포함됩니다. 실제 전산 등록은 하지 않습니다.</p>'+
 '<p class="note">'+esc(info.name)+' · 텍스트 '+(pages.length-info.ocr)+'쪽 · OCR '+info.ocr+'쪽 · '+(info.elapsedMs/1000).toFixed(1)+'초</p></div></section></div></div>';
 paint();reviewState();
}
function reveal(item){
 num=item.page;focus=item;paint();
 const v=stage.querySelector('.viewer');
 if(v.getBoundingClientRect().top<0)v.scrollIntoView({block:'start'});
}
function move(to){
 if(!pages[to])return;
 num=to;draw();window.scrollTo(0,0);
}
function warningSnapshot(){
 return new Map(docs.filter(d=>d.status==='checked').map(d=>[d,flags(d,docs).concat(modelFlags(d)).join('|')]));
}
function invalidate(snapshot){
 for(const d of docs)if(snapshot.has(d)&&flags(d,docs).concat(modelFlags(d)).join('|')!==snapshot.get(d))d.status='pending';
}
function recut(){
 if(num===0)return;
 const previous=docs,snapshot=warningSnapshot();
 const merged=!!cuts[num];
 const affected=merged?[docs.find(d=>d.end===num-1),current()]:[current()];
 if(affected.some(changed)&&!confirm('경계를 바꾸면 관련 문서의 편집값과 검수 상태가 초기화됩니다. 계속할까요?'))return;
 cuts[num]=merged?'':'직접 분할';
 docs=group(pages,cuts).map(d=>previous.find(p=>p.start===d.start&&p.end===d.end)||d);
 invalidate(snapshot);draw();
}
function changed(d){return d.status!=='pending'||d.kind!==d.initialKind||d.fields.some(f=>f.value!==f.original)}
function download(blob,name){
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;
 document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
async function part(){
 const d=current(),id=revision,button=$('part');
 button.disabled=true;button.textContent='PDF 생성 중';
 try{
   await script('reader/pdf-lib.js');
   const pdf=await PDFLib.PDFDocument.create();
   for(const p of d.pages){
     if(id!==revision)return;
     const img=await pdf.embedJpg(await (await fetch(p.url)).arrayBuffer());
     const width=Math.min(1440,p.width),height=width*p.height/p.width;
     pdf.addPage([width,height]).drawImage(img,{x:0,y:0,width,height});
   }
   const bytes=await pdf.save();
   if(id===revision)download(new Blob([bytes],{type:'application/pdf'}),'document-'+(d.start+1)+'-'+(d.end+1)+'.pdf');
 }catch{if(id===revision)$('notice').textContent='분할 PDF를 만들지 못했습니다. 다시 시도하세요.'}
 finally{button.disabled=false;button.textContent='분할 PDF 저장'}
}
function save(){
 const output={version:1,mode:'browser',source:info,generatedAt:new Date().toISOString(),
   pages:pages.map(p=>({page:p.index+1,method:p.mode,kind:kinds[p.hint.kind],basis:p.hint.reason,split:cuts[p.index]})),
   documents:docs.map(d=>({first:d.start+1,last:d.end+1,kind:kinds[d.kind],initialKind:kinds[d.initialKind],status:d.status,
    warnings:flags(d,docs).concat(modelFlags(d)),fields:d.fields.map(f=>({...f,edited:f.value!==f.original,options:f.options.map(o=>({...o,page:o.page+1}))}))}))};
 download(new Blob([JSON.stringify(output,null,2)],{type:'application/json'}),'review.json');
}
$('save').onclick=save;
$('pick').onclick=()=>$('file').click();
$('reset').onclick=()=>{if(!docs.some(changed)||confirm('분석한 문서와 검수 기록을 비울까요?'))landing()};
$('file').onchange=()=>{
 const file=$('file').files[0];$('file').value='';
 if(file&&(!docs.some(changed)||confirm('새 문서를 열면 현재 검수 기록이 지워집니다. 계속할까요?')))start(file);
};
stage.addEventListener('input',e=>{
 const el=e.target;
 if(!el.matches('[data-index]'))return;
 const d=current(),i=Number(el.dataset.index),f=d.fields[i];
 const snapshot=warningSnapshot();
 f.value=el.value.trim();d.status='pending';$('notice').textContent='';
 $('why'+i).textContent=f.original===f.value?f.reason:'직접 수정';
 invalidate(snapshot);reviewState();
});
stage.addEventListener('change',e=>{
 const d=current();
 if(e.target.id==='page')move(Number(e.target.value));
 if(e.target.id==='type'){
   if(changed(d)&&!confirm('유형을 바꾸면 현재 문서를 다시 추출합니다. 계속할까요?')){e.target.value=d.kind;return}
   const snapshot=warningSnapshot();
   d.kind=Number(e.target.value);d.fields=extract(d.kind,d.pages);d.status='pending';invalidate(snapshot);draw();
 }
});
$('vlm').onchange=()=>{
 const file=$('vlm').files[0];$('vlm').value='';
 if(file&&info)attachVLM('JSON 연결',async()=>{
   if(file.size>64000)throw Error('size');
   return JSON.parse(await file.text());
 });
};
stage.addEventListener('click',e=>{
 const b=e.target.closest('[data-do]');if(!b)return;
 const a=b.dataset.do,n=Number(b.dataset.n),d=current();
 if(a==='apply')applyPlan(b.dataset.src);
 if(a==='boundary')move(n);
 if(a==='import')$('vlm').click();
 if(a==='run'&&localQwen&&sourcePDF)attachVLM('PC 직접 실행',signal=>getResult('/infer',{
   method:'POST',headers:{'Content-Type':'application/pdf','X-Reader':'121'},body:sourcePDF,signal
 }));
 if(a==='pick')$('file').click();
 if(a==='sample')start();
 if(a==='cancel'&&session){const old=session;session=null;stop(old);landing()}
 if(a==='doc')move(docs[n].start);
 if(a==='prev'||a==='next')move(num+(a==='next'?1:-1));
 if(a==='split'){info.message='';recut()}
 if(a==='zoom'){zoom=zoom===1?2:1;paint()}
 if(a==='source')reveal(d.fields[n].options[Number(b.dataset.j||0)]);
 if(a==='line'){
   const l=pages[num].lines[n];reveal({page:num,box:[l.x,l.y,l.w,l.h],source:l.text});
 }
 if(a==='pdf')part();
 if(a==='done'||a==='hold'){
   if(a==='done'&&flags(d,docs).concat(modelFlags(d)).length&&!confirm('확인 항목이 남아 있습니다. 경고를 기록에 남기고 검수를 완료할까요?'))return;
   d.status=a==='done'?'checked':'hold';reviewState();
   $('notice').textContent=range(d)+' '+labels[d.status]+'로 기록했습니다.';
 }
});
landing();
