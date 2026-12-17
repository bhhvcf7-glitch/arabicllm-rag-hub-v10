"use strict";
const $=id=>document.getElementById(id);
let apiKey="", health=null, documents=[], lastAnswer=null, toastTimer;
let busy=false;
function element(tag,text,cls){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el}
function toast(message){const el=$("toast");el.textContent=message;el.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.hidden=true,4500)}
async function request(path, options={}){
 const headers=new Headers(options.headers||{});
 if(apiKey)headers.set("X-API-Key",apiKey);
 const r=await fetch(path,{...options,headers});
 if(!r.ok){let message="لم تكتمل العملية ("+r.status+")";try{const d=await r.json();if(typeof d.detail==="string")message=d.detail}catch{}throw new Error(message)}
 return r;
}
async function json(path,options={}){return (await request(path,options)).json()}
function post(path,body){return json(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)})}
function view(name){document.querySelectorAll(".view").forEach(x=>x.hidden=x.id!=="view-"+name);document.querySelectorAll(".nav").forEach(x=>x.classList.toggle("active",x.dataset.view===name));$("crumb").textContent={search:"البحث الذكي",docs:"مكتبة الوثائق",analytics:"التحليلات"}[name];if(name==="analytics")refreshStats().catch(e=>toast(e.message))}
function number(n){return Number(n).toLocaleString("ar-SA",{maximumFractionDigits:1})}
function locationLabel(s){return (s.unit==="page"?"صفحة ":"قسم ")+number(s.location)}
function renderDocs(){
 const scope=$("scope"),selected=scope.value;scope.replaceChildren(new Option("جميع الوثائق",""));
 documents.forEach(d=>scope.append(new Option(d.name,d.id)));
 if(documents.some(d=>d.id===selected))scope.value=selected;
 const body=$("doc-rows");body.replaceChildren();
 if(!documents.length){const tr=element("tr"),td=element("td","لا توجد وثائق بعد. أضف ملفات أو حمّل الوثائق التجريبية.");td.colSpan=5;tr.append(td);body.append(tr);return}
 for(const d of documents){
  const tr=element("tr");tr.append(element("td",d.name),element("td",number(d.locations)+(d.unit==="page"?" صفحة":" قسم")),element("td",number(d.chunks)),element("td",new Date(d.created*1000).toLocaleDateString("ar-SA")));
  const td=element("td"), del=element("button","حذف","danger");del.onclick=async()=>{if(!confirm("حذف "+d.name+" ومقاطعها؟"))return;try{await json("/api/documents/"+encodeURIComponent(d.id),{method:"DELETE"});lastAnswer=null;clearAnswer();await refresh();toast("تم حذف الوثيقة")}catch(e){toast(e.message)}};td.append(del);tr.append(td);body.append(tr)
 }
}
function clearAnswer(){const panel=$("answer-area");panel.classList.remove("has-result");panel.replaceChildren(element("div","✧","empty-mark"),element("h3","إجابتك تظهر هنا"),element("p","اسأل عن محتوى الوثائق المفهرسة."));$("sources").replaceChildren(element("div","المصادر تظهر بعد البحث","sources-empty"));$("source-count").textContent="0"}
async function refreshStats(){
 const s=await json("/api/stats");
 $("m-docs").textContent=number(s.documents);$("m-chunks").textContent=number(s.chunks);$("m-queries").textContent=number(s.queries);$("m-latency").textContent=number(s.avg_ms);
 const pct=s.queries?Math.round(100*s.answered/s.queries):0;$("coverage").textContent=s.queries?number(pct)+"٪":"—";$("donut").style.setProperty("--pct",pct+"%");
 const chart=$("chart");chart.replaceChildren();if(!s.history.length)chart.append(element("p","لا يوجد نشاط بعد","subtle"));
 const max=Math.max(1,...s.history.map(d=>d.total));for(const d of s.history){const wrap=element("div",undefined,"bar-wrap"),bar=element("div",undefined,"bar");bar.style.height=(d.total/max*85)+"%";bar.title=d.day+": "+d.total+" / "+d.answered;const ok=element("div",undefined,"bar-ok"),no=element("div",undefined,"bar-no");ok.style.height=(d.answered/d.total*100)+"%";no.style.height=((d.total-d.answered)/d.total*100)+"%";bar.append(ok,no);wrap.append(element("span",number(d.total),"subtle"),bar,element("span",d.day.slice(5),"bar-label"));chart.append(wrap)}
 $("recommendations").replaceChildren(...s.recommendations.map(x=>element("li",x)));
}
async function refresh(){documents=await json("/api/documents");renderDocs();await refreshStats()}
async function loadDemo(){if(busy)return;busy=true;try{await post("/api/demo",{});await refresh();toast("الوثائق التجريبية جاهزة للبحث")}catch(e){toast(e.message)}finally{busy=false}}
function openSource(s){$("dialog-title").textContent=s.name;$("dialog-meta").textContent=s.id+" · "+locationLabel(s)+" · المقطع المستخرج من المصدر";$("dialog-text").textContent=s.context;$("source-dialog").showModal()}
function renderAnswer(result){
 lastAnswer=result;const answer=$("answer-area");answer.classList.add("has-result");answer.replaceChildren();
 const head=element("div",undefined,"answer-head");head.append(element("h3",result.status==="answered"?"الإجابة المسترجعة":"أدلة غير كافية"));
 if(result.sources.length){const exp=element("button","↓ تصدير","secondary");exp.onclick=()=>download("/api/export/answer","evidence-report.json",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:result.question,answer:result.answer,sources:result.sources})});head.append(exp)}
 answer.append(head,element("div",result.answer,"answer-text"),element("div",(result.answer_mode==="generated_unverified"?"صياغة مولّدة؛ تحقق من صحة الادعاءات.":"إجابة اقتباسية من النص الأصلي.")+" · "+number(result.latency_ms)+" ms","answer-note"));
 $("source-count").textContent=number(result.sources.length);const sources=$("sources");sources.replaceChildren();
 if(!result.sources.length)sources.append(element("div","لا توجد مقتطفات تجتاز بوابة الاسترجاع.","sources-empty"));
 for(const s of result.sources){const card=element("div",undefined,"source-card"),top=element("div",undefined,"source-top");top.append(element("b",s.name),element("span",s.id,"pill"));const meta=element("div",undefined,"source-meta");const btn=element("button","عرض النص الكامل ←","link-button");btn.onclick=()=>openSource(s);meta.append(element("span",locationLabel(s)+" · تشابه "+s.similarity.toFixed(2)),btn);card.append(top,element("p",s.quote),meta);sources.append(card)}
}
async function download(path,name,options){try{const blob=await(await request(path,options)).blob();const url=URL.createObjectURL(blob);const a=element("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){toast(e.message)}}
document.querySelectorAll(".nav").forEach(x=>x.addEventListener("click",()=>view(x.dataset.view)));
["top-upload","library-upload"].forEach(id=>$(id).onclick=()=>$("files").click());
$("files").addEventListener("change",async()=>{if(busy)return;busy=true;const files=Array.from($("files").files);let added=0;const failures=[];try{for(const file of files){const fd=new FormData();fd.append("file",file);try{const d=await json("/api/documents",{method:"POST",body:fd});if(!d.duplicate)added++}catch(e){failures.push(file.name+": "+e.message)}}await refresh();view("docs");toast(failures.length?failures.join(" | "):"تمت إضافة "+number(added)+" وثيقة")}catch(e){toast(e.message)}finally{busy=false;$("files").value=""}});
$("demo").onclick=loadDemo;$("demo-library").onclick=loadDemo;
document.querySelectorAll(".chip").forEach(b=>b.onclick=()=>{$("question").value=b.dataset.question;$("question").focus()});
$("ask-form").addEventListener("submit",async e=>{e.preventDefault();if(busy)return;busy=true;const btn=$("ask-button");btn.disabled=true;btn.textContent="جاري الاسترجاع…";try{let q=$("question").value.trim();const result=await post("/api/ask",{question:q,doc_ids:$("scope").value?[$("scope").value]:null,top_k:Number($("top-k").value),generate:$("generation").checked});renderAnswer(result);await refreshStats()}catch(err){toast(err.message)}finally{busy=false;btn.disabled=false;btn.textContent="بحث وتحليل ←"}});
$("close-dialog").onclick=()=>$("source-dialog").close();$("export-stats").onclick=()=>download("/api/export/analytics","analytics.csv");
$("api-key").onclick=async()=>{const k=prompt("أدخل مفتاح API لهذه الجلسة فقط");if(k===null)return;apiKey=k;try{await refresh();toast("تم الاتصال")}catch(e){toast(e.message)}};
(async()=>{try{health=await json("/health");$("engine-label").textContent=health.embedding==="semantic"?"E5 + FAISS":"محرك محلي";$("engine-detail").textContent=health.embedding==="semantic"?"استرجاع دلالي عصبي":"BM25 + متجهات لغوية";$("generation-wrap").hidden=!health.generation_configured;$("api-key").hidden=!health.authentication;if(!health.authentication)await refresh();else toast("أدخل مفتاح API للبدء")}catch(e){$("engine-label").textContent="غير متصل";toast(e.message)}})();
