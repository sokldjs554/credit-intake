'use strict';
// Features remain in this tab. Only an explicitly started, same-origin loopback
// companion can receive a PDF, on a separate user action.
const localQwen=location.origin==='http://127.0.0.1:8765';
let engine=null,sourcePDF=null,pendingVLM=null;
function clearModels(){
 pendingVLM?.abort();pendingVLM=null;sourcePDF=null;
}
function feature(canvas){
 const tiny=document.createElement('canvas');
 tiny.width=192;tiny.height=256;
 const ctx=tiny.getContext('2d');
 ctx.imageSmoothingQuality='high';
 ctx.drawImage(canvas,0,0,192,256);
 const rgb=ctx.getImageData(0,0,192,256).data;
 const y=new Uint8Array(192*256);
 for(let i=0;i<y.length;i++)y[i]=Math.round(.299*rgb[i*4]+.587*rgb[i*4+1]+.114*rgb[i*4+2]);
 return y;
}
async function loadCNN(){
 await script('ai/ort.wasm.min.js');
 const file=async url=>{
   const resp=await fetch('ai/'+url);
   if(!resp.ok)throw Error('asset');
   return new Uint8Array(await resp.arrayBuffer());
 };
 const [compressed,weights]=await Promise.all([file('ort-wasm-simd.wasm.gz'),file('pair.onnx')]);
 const raw=compressed[0]===31?await new Response(new Blob([compressed]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():compressed;
 const url=URL.createObjectURL(new Blob([raw],{type:'application/wasm'}));
 try{
  ort.env.wasm.numThreads=1;
  ort.env.wasm.simd=true;
  ort.env.wasm.wasmPaths={'ort-wasm-simd.wasm':url};
  return await ort.InferenceSession.create(weights,{executionProviders:['wasm']});
 }finally{URL.revokeObjectURL(url)}
}
async function analyzePairs(job){
 const pairs=cuts.map((cut,i)=>({right:i+1,rule:Number(Boolean(cut)),cnn:null})).slice(1);
 if(!pairs.length)return pairs;
 status(job,'문서 분할 모델 준비 중',.9,'MobileNetV3 · 첫 실행 시 모델과 추론 엔진 약 7 MB를 받습니다.');
 const inputs=pages.map(p=>p.thumb);
 try{
  engine??=loadCNN().catch(e=>{engine=null;throw e});
  const net=await limited(engine);
  for(const pair of pairs){
   check(job);
   status(job,'경계 확인 중 · '+(pair.right-1)+' / '+pairs.length,.9+.1*(pair.right-2)/pairs.length,'이웃한 두 쪽을 비교합니다.');
   const input=new Float32Array(2*192*256);
   input.set(inputs[pair.right-2]);input.set(inputs[pair.right-1],192*256);
   for(let j=0;j<input.length;j++)input[j]/=255;
   const t=performance.now();
   const result=await limited(net.run({pages:new ort.Tensor('float32',input,[2,1,256,192])}));
   const s=result.score.data[0];
   if(!Number.isFinite(s)||s<0||s>1)throw Error('invalid inference');
   pair.cnn=s;pair.ms=Math.round((performance.now()-t)*100)/100;
  }
 }catch(e){check(job)} // A missing score is an explicit review, never a zero.
 check(job);
 return pairs;
}
function readVLM(data){
 const fail=()=>{throw Error('VLM 버전이나 판정 형식이 맞지 않습니다. 실행 키트로 다시 분석하세요.')};
 if(!info.sha256||data?.sha256!==info.sha256||data.pages!==pages.length)throw Error('현재 PDF와 일치하지 않습니다. 같은 파일의 결과를 선택하세요.');
 if(data.version!=='qwen25-3b-121-v1'||data.revision!=='66285546d2b821cf421d4f5eb2576359d3770cd3'||!Array.isArray(data.rows)||data.rows.length!==info.pairs.length||
    !['cpu','cuda'].includes(data.device)||data.precision!==(data.device==='cpu'?'torch.bfloat16':'torch.float16'))fail();
 return data.rows.map((r,i)=>{
   if(!r||r.right!==i+2||!Number.isFinite(r.ms)||r.ms<0||
    ![r.ridge,r.adapted_top].every(v=>Array.isArray(v)&&v.length===2)||
    !r.ridge.every(Number.isFinite)||!r.adapted_top.every(x=>['A','B','other'].includes(x)))fail();
   const [a,b]=r.ridge,token=r.adapted_top.join('');
   const decision=token==='AB'?1:token==='BA'?0:Math.min(Math.abs(a),Math.abs(b))>=.45&&a*b>0?Number(a>0):null;
   if(r.decision!==decision)fail();
   return {decision,ms:r.ms,adapted_top:r.adapted_top,ridge:r.ridge};
 });
}
function needsReview(p){
 return p.cnn===null||Number(p.cnn>=.5)!==p.rule||!!p.vlm&&p.vlm.decision!==p.rule;
}
function modelFlags(d){
 if(info.stored)return [];
 return info.pairs.filter(p=>!reviews[p.right-1]&&needsReview(p)&&p.right-1>=d.start&&p.right-1<=d.end)
   .map(p=>(p.right-1)+'–'+p.right+'쪽 경계 '+(p.cnn===null?'분석 미완료':p.vlm?.decision===null?'추가 판독 보류':'판정 불일치'));
}
const decisionLabel=v=>v===null?'보류':v?'분할':'연결';
function modelPanel(){
 const pairs=info.pairs;
 if(info.stored)return `<p>저장한 분할·분류·추출 결과입니다. 이번에는 PDF를 다시 읽거나 CNN·VLM을 실행하지 않았습니다.</p>
 <button data-do="sample" class="primary">예제 직접 분석</button>`;
 const method=`<dl><dt>글자 인식</dt><dd>PDF 텍스트 ${pages.length-info.ocr}쪽 · 한글 OCR ${info.ocr}쪽</dd>
 <dt>분류 · 추출</dt><dd>제목과 항목명, 단위에 따른 규칙</dd>
 <dt>전체 처리</dt><dd>${(info.elapsedMs/1000).toFixed(2)}초 · 첫 분석 완료까지</dd></dl>`;
 if(!pairs.length)return method+'<p>한 쪽짜리 PDF이므로 페이지 경계 모델은 실행하지 않았습니다.</p>';
 const p=pairs[Math.max(0,num-1)],warn=pairs.filter(x=>pendingPair(x.right-1)),target=warn.find(x=>x.right-1>num)||warn[0];
 const tag=info.vlm?.via;
 const n=pairs.filter(x=>x.cnn!==null).length;
 return method+`<div class="judge"><div class="judgehead"><b>${p.right-1}·${p.right}쪽 경계</b>
 ${target?`<button data-do="boundary" data-n="${target.right-1}">경계 확인 ${warn.length}곳 ›</button>`:'<small>추가 확인 없음</small>'}</div>
 <div class="votes"><span>규칙 <b>${decisionLabel(p.rule)}</b></span><span>CNN <b>${p.cnn===null?'실행 실패':decisionLabel(p.cnn>=.5)}</b></span><span>VLM <b>${p.vlm?decisionLabel(p.vlm.decision):'미연결'}</b></span></div>
 <p>현재 ${decisionLabel(!!cuts[p.right-1])} · 최초 분할은 규칙을 따르며 모델과 다르면 확인을 요청합니다.</p>
 <p><b>CNN · MobileNetV3</b>　PyTorch → ONNX Runtime Web<br>경계 ${pairs.length}곳 중 ${n}곳 실행 · ${p.cnn===null?'이 경계는 실행에 실패했습니다.':'분할 점수 '+p.cnn.toFixed(4)+' (기준 0.5) · '+p.ms+' ms'}</p>
 <p><b>VLM · Qwen2.5-VL-3B</b>　${p.vlm?esc(tag)+' · '+info.vlm.device+' · '+p.vlm.ms+' ms · 응답 '+p.vlm.adapted_top.join(' / '):'미실행'}</p>
 <details id="connect"><summary>VLM 결과 연결 및 실행 방법</summary>
 <p>앞뒤 두 쪽의 상단 이미지와 글을 사용합니다. 파일 지문과 응답 구조를 검사합니다. 결과의 출처는 직접 확인하세요.</p>
 ${localQwen?'<button class="primary" data-do="run" '+(pendingVLM?'disabled':'')+'>이 PC에서 VLM 실행</button>':
 '<p>웹에서는 같은 PDF로 외부에서 실행한 결과를 불러옵니다. 민감한 문서는 개인 PC에서만 처리하세요.</p><p><a download href="ai/credit-local.zip">PC 실행 키트 ↓</a>　<a download href="ai/credit-gpu.zip">Kaggle GPU 키트 ↓</a></p>'}
 <button data-do="import" ${pendingVLM?'disabled':''}>VLM 결과 연결</button></details>
 <div role="status" id="feedback">${esc(info.message||'')}</div>
 <details id="explain"><summary>전체 PDF 분할안 변경</summary>
 <p>수동으로 판정한 경계와 모델이 보류한 경계는 유지합니다. 범위가 달라진 서류는 다시 추출합니다.</p>
 <div class="propose">${['rule','cnn','vlm'].map((source,i)=>{
   const size=changes(source).length;
   if(source==='vlm'&&!info.vlm)return '';
   return '<button data-do="apply" data-src="'+source+'" '+(size?'':'disabled')+'>'+['규칙','CNN','VLM'][i]+' 적용 · '+size+'곳</button>';
 }).join('')}</div></details></div>`;
}
async function attachVLM(via,fetchResult){
 if(pendingVLM)return;
 const id=revision, controller=pendingVLM=new AbortController();
 info.message=via==='PC 직접 실행'?'이 PC에서 Qwen 판독 중 · 처음에는 가중치 약 7.1 GiB를 내려받습니다.':'PDF 지문과 응답을 확인합니다.';
 if($('feedback'))$('feedback').textContent=info.message;
 try{
  const data=await fetchResult(controller.signal);
  if(id!==revision)return;
  const rows=readVLM(data);
  if(docs.some(d=>d.status==='checked')&&!confirm('새 판정으로 완료한 서류가 미검수로 돌아갑니다. 계속할까요?')){info.message='판정을 그대로 유지했습니다.';return}
  undo=null;info.pairs.forEach((p,i)=>p.vlm=rows[i]);
  info.vlm={via,device:data.device,precision:data.precision,revision:data.revision,version:data.version};
  docs.forEach(d=>{if(d.status==='checked')d.status='pending'});
  info.message=via+' · '+rows.length+'곳 확인 · 보류 '+rows.filter(r=>r.decision===null).length+'곳';
 }catch(e){
  if(id===revision)info.message=/^(현재 PDF|VLM 버전)/.test(e.message)?e.message:'판정을 연결하지 못했습니다. 파일 또는 PC 실행 로그를 확인하세요.';
 }finally{
  if(id===revision){pendingVLM=null;draw();if($('pop').open&&$('feedback'))modelDialog()}
 }
}
async function getResult(url,options){
 const response=await fetch(url,options);
 if(!response.ok)throw Error('server');
 return response.json();
}
function changes(source){
 const proposed=[];
 for(const p of info.pairs){
  const value=source==='rule'?p.rule:source==='cnn'?(p.cnn===null?null:Number(p.cnn>=.5)):p.vlm?.decision;
  if(!reviews[p.right-1]&&value!=null&&!!value!==!!cuts[p.right-1])proposed.push([p.right-1,value]);
 }
 return proposed;
}
function applyPlan(source){
 const diff=changes(source);
 if(!diff.length)return;
 const summary=diff.map(([i,value])=>(i+1)+'쪽 '+decisionLabel(value)).join(', ');
 const name={rule:'규칙',cnn:'CNN',vlm:'VLM'}[source];
 if(!confirm(name+' 분할안을 적용할까요?\n'+summary+'\n범위가 달라진 문서는 편집 내용과 검수 상태를 초기화하고 다시 추출합니다.'))return;
 remember();const prior=docs,snapshot=warningSnapshot();
 for(const [i,value] of diff){delete reviews[i];cuts[i]=value?name+' 분할안 적용':''}
 docs=group(pages,cuts).map(d=>prior.find(p=>p.start===d.start&&p.end===d.end)||d);
 invalidate(snapshot);
 info.message=name+' 분할안 적용 · '+diff.length+'곳 변경 · 전체 판정은 원래 규칙 기준입니다.';
 info.actions??=[];
 info.actions.push({source,diff:diff.map(([i,v])=>({right:i+1,split:!!v}))});
 switchView('pair',diff[0][0]);
}
