const API_BASE = (window.SUBTITLE_API_URL || "http://localhost:8000").replace(/\/$/, "");
const tools = {
 reader:{title:"Subtitle Reader",crumb:"SUBTITLE READER",heading:"Extract subtitles from your video",description:"Find available subtitle tracks and export them as SRT or WebVTT.",accept:"video/*",button:"Extract subtitle tracks",endpoint:"/api/reader/extract"},
 generator:{title:"AI Subtitle Generator",crumb:"AI GENERATOR",heading:"Turn speech into subtitles",description:"Generate timed subtitles from spoken audio using open-source speech recognition.",accept:"video/*,audio/*",button:"Generate subtitles",endpoint:"/api/generator"},
 translator:{title:"Subtitle Translator",crumb:"TRANSLATOR",heading:"Translate while keeping timing",description:"Translate SRT or VTT subtitle text while preserving sequence numbers and timestamps.",accept:".srt,.vtt",button:"Translate subtitles",endpoint:"/api/translate"},
 ocr:{title:"Video OCR",crumb:"VIDEO OCR",heading:"Recognize text burned into video",description:"Scan sampled video frames and create an approximate timed subtitle file.",accept:"video/*",button:"Recognize on-screen text",endpoint:"/api/ocr"},
 burner:{title:"Subtitle Burner",crumb:"SUBTITLE BURNER",heading:"Render subtitles into your video",description:"Permanently embed a subtitle file into an MP4 video.",accept:"video/*",button:"Burn subtitles into video",endpoint:"/api/burn"}
};
let activeTool="reader";
const $=id=>document.getElementById(id);
const fileInput=$("media-file");
function renderOptions(){
 const optionSets={
  reader:'<label class="option-row">Output format<select name="format"><option value="srt">SRT</option><option value="vtt">WebVTT</option></select></label>',
  generator:'<label class="option-row">Spoken language<select name="language"><option value="auto">Auto detect</option><option value="en">English</option><option value="km">Khmer</option><option value="zh">Chinese</option><option value="ja">Japanese</option></select></label><label class="option-row">AI model<select name="model"><option value="tiny">Tiny — lightest</option><option value="base">Base — fast</option><option value="small" selected>Small — balanced</option><option value="medium">Medium — higher accuracy</option><option value="large-v3">Large v3 — best accuracy, resource intensive</option></select></label>',
  translator:'<label class="option-row">Subtitle source language<select name="source_language"><option value="en">English</option><option value="km">Khmer</option><option value="zh">Chinese</option><option value="ja">Japanese</option><option value="fr">French</option><option value="es">Spanish</option><option value="de">German</option><option value="ru">Russian</option></select></label><label class="option-row">Translate to<select name="target_language"><option value="km">Khmer</option><option value="en">English</option><option value="zh">Chinese</option><option value="ja">Japanese</option><option value="fr">French</option><option value="es">Spanish</option><option value="de">German</option><option value="ru">Russian</option></select></label>',
  ocr:'<label class="option-row">Frame scan interval<select name="interval"><option value="1">Every 1 second — more accurate</option><option value="2" selected>Every 2 seconds — balanced</option><option value="5">Every 5 seconds — faster</option></select></label>',
  burner:'<label class="option-row">Subtitle file<input type="file" id="subtitle-file" accept=".srt,.vtt,.ass,.ssa" required /></label><label class="option-row">Subtitle position<select name="position"><option value="bottom">Bottom</option><option value="top">Top</option></select></label>'
 };
 $("tool-options").innerHTML=optionSets[activeTool]||"";
}
function selectTool(name){
 activeTool=name;const t=tools[name];$("page-title").textContent=t.title;$("crumb").textContent=t.crumb;$("tool-heading").textContent=t.heading;$("tool-description").textContent=t.description;$("run-button").innerHTML=t.button+' <span>→</span>';$("result-title").textContent="Your results appear here";
 fileInput.value="";fileInput.accept=t.accept;$("selected-file").textContent="No file selected";$("empty-state").hidden=false;$("result").hidden=true;$("result").replaceChildren();$("run-button").disabled=false;renderOptions();
 document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.tool===name));
}
document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>selectTool(b.dataset.tool)));
fileInput.addEventListener("change",()=>{$("selected-file").textContent=fileInput.files[0]?.name||"No file selected";});
// Drag-and-drop zone must have the matching id in index.html.
const drop=$("dropzone");
if(drop){
 drop.addEventListener("dragover",e=>{e.preventDefault();drop.classList.add("dragover")});
 drop.addEventListener("dragleave",()=>drop.classList.remove("dragover"));
 drop.addEventListener("drop",e=>{e.preventDefault();drop.classList.remove("dragover");if(e.dataTransfer.files.length){fileInput.files=e.dataTransfer.files;$("selected-file").textContent=fileInput.files[0].name}});
}
async function checkApi(){
 try{const r=await fetch(API_BASE+"/health",{signal:AbortSignal.timeout(5000)});$("api-status").textContent=r.ok?"Connected":"Unavailable"}
 catch{$("api-status").textContent="Not configured"}
}
function showResult(data){
 $("empty-state").hidden=true;$("result").hidden=false;$("result").replaceChildren();
 const message=document.createElement("p");message.textContent=data.message||"Task completed."; $("result").append(message);
 if(data.tracks?.length){
  const list=document.createElement("ul");
  for(const track of data.tracks){const li=document.createElement("li");li.textContent="Track "+track.track+" · "+track.codec+" · "+track.language;list.append(li)}
  $("result").append(list);
 }
 if(data.download_url){
  const actions=document.createElement("div");actions.className="result-actions";
  const a=document.createElement("a");a.href=API_BASE+data.download_url;a.textContent="Download "+(data.filename||"output file");a.setAttribute("download",data.filename||"output");a.style.color="#9db4ff";a.style.padding="8px 0";actions.append(a);$("result").append(actions);
 }
}
$("run-button").addEventListener("click",async()=>{
 const file=fileInput.files[0];if(!file){$("selected-file").textContent="Please choose a file first.";return}
 const subtitleInput=$("subtitle-file");if(activeTool==="burner"&&(!subtitleInput||!subtitleInput.files[0])){$("result-title").textContent="Subtitle file required";return}
 const form=new FormData();form.append("file",file);
 const options=Object.fromEntries([...$("tool-options").querySelectorAll("select")].map(el=>[el.name,el.value]));
 Object.entries(options).forEach(([k,v])=>form.append(k,v));
 const sub=subtitleInput?.files[0];if(sub)form.append("subtitle_file",sub);
 const button=$("run-button");button.disabled=true;button.textContent="Processing…";$("result-title").textContent="Working on your file";
 $("empty-state").hidden=false;$("empty-state").innerHTML="<strong>Processing your media</strong><p>Large videos and AI models may take several minutes. Keep this tab open.</p>";
 try{
  if(!API_BASE)throw new Error("Backend API URL is not configured yet. The public website needs a separately hosted Python API.");
  const response=await fetch(API_BASE+tools[activeTool].endpoint,{method:"POST",body:form});
  const data=await response.json().catch(()=>({detail:"The server returned an unreadable response."}));
  if(!response.ok)throw new Error(data.detail||"Processing failed");
  showResult(data);$("result-title").textContent="Processing complete";
 }catch(err){$("empty-state").hidden=true;$("result").hidden=false;$("result").textContent="Could not process this file. "+err.message;$("result-title").textContent="Processing error"}
 finally{button.disabled=false;button.innerHTML=tools[activeTool].button+' <span>→</span>'}
});
checkApi();selectTool("reader");