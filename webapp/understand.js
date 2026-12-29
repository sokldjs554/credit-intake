// The reader receives only lines and normalized page coordinates, never the demo records.
(function(scope){
'use strict';
const kinds=['여신 신청서','사업자등록증','재무제표','납세증명서','거래내역서','미분류'];
const rules=[
 [/여신신청서|대출신청서|여신거래신청|융자신청서|대출거래신청서|대출금신청서/,['신청인현황','여신신청내용','신청금액','대출금액','상환방법','대출신청금액']],
 [/사업자등록증|사업자등록증명/,['법인사업자','개업연월일','사업의종류','사업장소재지','사업자단위과세']],
 [/재무제표|재무상태표|손익계산서|현금흐름표|대차대조표/,['결산일','당기순이익','매출액','자산총계','결산명세','영업이익','부채총계']],
 [/납세증명서|납세사실증명|국세완납증명|지방세납세증명/,['체납액','물적납세의무','국세증명','유효기간','납부기한','세목']],
 [/거래내역서|거래명세표|입출금거래내역|예금거래내역|거래내역조회|거래내역명세/,['예금주','거래후잔액','입금액','출금액','조회기간','거래일시','계좌번호']]
];
const fields=[
 ['상호','대표자','기업번호','신청일','신청금액'],
 ['상호','대표자','사업자등록번호','개업일','기업번호'],
 ['상호','결산일','매출액','자산총계','당기순이익'],
 ['상호','발급일','만료일'],
 ['예금주','시작일','종료일','조회 전 잔액','최종 잔액'],
 []
];
const aliases={
 '상호':'법인명\\(단체명\\)|법인명|회사명|업체명|기업명|상호명?|신청기업명',
 '대표자':'대표이사|대표자명?|성명\\(대표자\\)', '기업번호':'기업번호',
 '신청일':'신청일자?', '신청금액':'신청금액|대출금액|신청액|신청금|융자금액',
 '사업자등록번호':'사업자등록번호|등록번호','개업일':'개업연월일|개업일자?',
 '매출액':'매출액','자산총계':'자산총계','당기순이익':'당기순이익','결산일':'결산일자?',
 '예금주':'예금주명?|고객명', '발급일':'발급일자?', '만료일':'만료일|유효기간|유효기한|유효일',
 '시작일':'시작일|조회시작일','종료일':'종료일|조회종료일',
 '조회 전 잔액':'기초잔액|조회전잔액|전일잔액','최종 잔액':'최종잔액|기말잔액|최종거래후잔액'
};
const clean=s=>s.normalize('NFKC').replace(/\s+/g,'');
const date=/^(\d{4})[.년/-](\d{1,2})[.월/-](\d{1,2})일?/;
function day(s){
 const m=s.match(date);
 if(!m)return '';
 const dt=new Date(Date.UTC(+m[1],+m[2]-1,+m[3]));
 return dt.getUTCMonth()+1===+m[2]&&dt.getUTCDate()===+m[3]?dt.toISOString().slice(0,10):'';
}
function classify(lines){
 const s=lines.map(l=>clean(l.text)),all=s.join('|');
 const top=s.filter((_,i)=>lines[i].y<.32||i<3).join('|');
 const footer=lines.filter(l=>l.y>.79).map(l=>clean(l.text)).join('').match(/(\d{1,2})\/(\d{1,2})(?:쪽)?$/);
 const num=footer&&+footer[1]<=+footer[2]?+footer[1]:0;
 const scores=rules.map(([title,terms],kind)=>{
   const heading=top.match(title)?.[0],hits=terms.filter(x=>all.includes(x));
   return {kind,heading,score:(heading?6:0)+hits.length,hits};
 }).sort((a,b)=>b.score-a.score);
 const best=scores[0];
 const kind=best.score>=3&&best.score>scores[1].score?best.kind:5;
 const start=kind===0? /신청인현황|여신신청내용/.test(all)||!!best.heading:
     kind===2?/재무제표|결산명세/.test(top):kind===4?/거래내역서|거래내역조회/.test(top):kind!==5;
 const reason=kind===5?'분류 단서 부족':[best.heading,...best.hits].filter(Boolean).slice(0,3).join(' · ');
 return {kind,reason,num,total:num?+footer[2]:0,start,empty:!all};
}
function boundaries(pages){
 return pages.map((p,i)=>{
   const prev=pages[i-1], a=p.hint,b=prev?.hint;
   if(!i)return '첫 페이지';
   if(a.empty||b.empty)return '판독 불가 페이지 분리';
   if(a.num===1)return '쪽 번호가 1로 시작';
   if(b.num&&b.num===b.total)return '앞 문서 마지막 쪽';
   if(a.kind!==5&&b.kind!==5&&a.kind!==b.kind)return '서류 종류 변경';
   if(a.num>1&&a.num===b.num+1&&a.total===b.total)return '';
   if(a.start)return '새 서식의 제목 또는 항목';
   if(a.kind===5&&b.kind===5&&!a.num)return '불명확한 경계';
   return '';
 });
}
function parse(key,tail,unit){
 if(key.endsWith('일'))return day(tail);
 if(key==='기업번호')return tail.match(/^\d{6}(?!\d)/)?.[0]||'';
 if(key==='사업자등록번호')return tail.match(/^\d{3}-?\d{2}-?\d{5}(?!\d)/)?.[0]||'';
 if(['상호','예금주','대표자'].includes(key)){
   const v=tail.split(/대표자|업종|업력|개업|사업장|등록번호|사업자등록|신청일|기업번호|조회구분|법인등록|주소|주민등록|업태|연락처|\(서명|생년월일|계좌번호|발급일|사업의종류|단위|결산일|[|]/)[0];
   return /[가-힣A-Za-z]{2}/.test(v)&&v.length<=32&&!/^\d|[<>_=]|^(?:정보|현황|명칭|없음|기재)/.test(v)?v:'';
 }
 const m=tail.match(/^(?:금|₩)?(-?(?:\d{1,3}(?:,\d{3})+|\d+))(?![\d.,])(백만원|억원|만원|천원|원)?/);
 if(!m)return '';
 const u=m[2]||unit;
 if(!u||(!m[2]&&/[억만천]/.test(tail.slice(m[0].length, m[0].length+1))))return '';
 return m[1]+u;
}
function extract(kind,pages){
 const out=fields[kind].map(label=>({label,options:[],value:'',reason:'근거 없음'}));
 function add(f,value,p,l){
   if(!value||f.options.some(o=>o.value===value))return;
   f.options.push({value,page:p.index,box:[l.x,l.y,l.w,l.h],source:l.text,confidence:l.conf??null});
 }
 for(const p of pages){
  const lines=p.lines;
  const all=lines.map(l=>clean(l.text)).join('|');
  const unit=lines.map(l=>clean(l.text).match(/단위[:(]?(백만원|억원|만원|천원|원)/)?.[1]).find(Boolean);
  for(const l of lines){
   const s=clean(l.text);
   for(const f of out){
    const k=f.label;
    if(kind===4&&['시작일','종료일'].includes(k)&&/조회기간|거래기간/.test(s)){
      const dates=s.match(/\d{4}[.년/-]\d{1,2}[.월/-]\d{1,2}/g);
      if(dates?.length===2)add(f,day(dates[k==='시작일'?0:1]),p,l);
    }
    if(k==='사업자등록번호'&&s.includes('법인등록번호'))continue;
    const m=s.match(new RegExp('(?:'+aliases[k]+')[·:_\\-]*'));
    if(!m)continue;
    if(k==='상호'&&/상호변경|상호대조|회사명칭/.test(s))continue;
    if(['당기순이익','자산총계','매출액'].includes(k)&&m.index>6)continue;
    let tail=s.slice(m.index+m[0].length);
    // No inferring a monetary unit or choosing a random column from a multi-period row.
    if(kind===2&&['당기순이익','자산총계','매출액'].includes(k)){
      if(/계정과목/.test(all)&&/코드/.test(all))continue;
      const tokens=l.text.match(/[\d,]+(?:백만원|천원|원)?/g)||[];
      if(tokens.length>1){
        if(!lines.some(x=>clean(x.text).includes('당기')||/제\d+기/.test(clean(x.text))))continue;
        tail=tokens[0];
      }
    }
    const val=parse(k,tail,unit);
    if(val){
      // A saved row retains the human-readable spacing of the printed name.
      const row=p.rows?.find(r=>r.slot===k&&r.value&&clean(r.value)===val);
      add(f,row&&['상호','대표자','예금주'].includes(k)?row.value:val,p,l);
    }
   }
  }
 }
 for(const f of out){
   if(f.options.length===1){f.value=f.options[0].value;f.reason=f.options[0].confidence!==null&&f.options[0].confidence<60?'OCR 신뢰도 낮음':''}
   else if(f.options.length>1)f.reason='값 충돌';
   f.original=f.value;
 }
 return out;
}
function group(pages,cuts){
 const result=[];
 pages.forEach((p,i)=>{
   if(!i||cuts[i])result.push({start:i,end:i,reason:cuts[i],pages:[]});
   const d=result.at(-1);d.end=i;d.pages.push(p);
 });
 return result.map(d=>{
   const hint=d.pages.find(p=>p.hint.kind!==5)?.hint||d.pages[0].hint;
   d.kind=d.initialKind=hint.kind;d.basis=hint.reason;d.fields=extract(d.kind,d.pages);
   d.status='pending';
   return d;
 });
}
function flags(doc,docs){
 const errors=[];
 if(doc.kind===5)errors.push('문서 종류 미확정');
 if(doc.pages.some(p=>p.hint.empty))errors.push('읽지 못한 쪽');
 if(doc.pages.some((p,i)=>p.hint.num&&(p.hint.num!==i+1||p.hint.total!==doc.pages.length)))errors.push('쪽 번호 불일치');
 if(doc.kind!==5&&docs.some(d=>d!==doc&&d.kind===doc.kind))errors.push('동일 유형 복수 접수');
 for(const f of doc.fields){
   if(!f.value){errors.push(f.label+' '+(f.reason||'미입력'));continue}
   if(f.reason==='OCR 신뢰도 낮음'&&f.value===f.original)errors.push(f.label+' 재확인');
   if(f.label.endsWith('일')&&(!day(f.value)||!/^\d{4}[.-]\d{1,2}[.-]\d{1,2}$/.test(f.value)))errors.push(f.label+' 날짜 확인');
   if(/금액|잔액|총계|이익|매출액/.test(f.label)&&!/^(-?(?:\d{1,3}(?:,\d{3})+|\d+))(?:백만원|억원|만원|천원|원)$/.test(clean(f.value)))errors.push(f.label+' 금액 또는 단위 확인');
   if(f.label==='기업번호'&&!/^\d{6}$/.test(f.value))errors.push('기업번호 형식 확인');
   if(f.label==='사업자등록번호'&&!/^\d{3}-?\d{2}-?\d{5}$/.test(f.value))errors.push('등록번호 형식 확인');
   if(['상호','기업번호','예금주','대표자'].includes(f.label)){
     const label=f.label==='예금주'?'상호':f.label;
     if(docs.some(d=>d!==doc&&d.fields.some(g=>(g.label==='예금주'?'상호':g.label)===label&&g.value&&clean(g.value)!==clean(f.value))))
       errors.push(f.label+' 불일치');
   }
 }
 const val=label=>doc.fields.find(f=>f.label===label)?.value;
 if(doc.kind===3&&docs.some(d=>d.kind===0&&d.fields.some(f=>f.label==='신청일'&&day(f.value)>day(val('만료일')||'')&&val('만료일'))))errors.push('신청일 이전 만료');
 for(const [a,b] of [['시작일','종료일'],['발급일','만료일']])if(val(a)&&val(b)&&day(val(a))>day(val(b)))errors.push('날짜 순서 확인');
 return [...new Set(errors)];
}
scope.Intake={kinds,classify,boundaries,group,extract,flags,day};
})(globalThis);
