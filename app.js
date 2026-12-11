const API_BASE = window.SUBTITLE_API_URL || "http://localhost:8000";
const tools = {
 reader:{title:"Subtitle Reader",crumb:"SUBTITLE READER",heading:"Extract subtitles from your video",description:"Find available subtitle tracks and export them as SRT or WebVTT.",accept:"video/*",button:"Extract subtitle tracks",endpoint:"/api/reader/extract"},
 generator:{title:"AI Subtitle Generator",crumb:"AI GENERATOR",heading:"Turn speech into subtitles",description:"Generate timed subtitles from spoken audio using open-source speech recognition.",accept:"video/*,audio/*",button:"Generate subtitles",endpoint:"/api/generator"},
 translator:{title:"Subtitle Translator",crumb:"TRANSLATOR",heading:"Translate while keeping timing",description:"Translate an SRT or VTT subtitle file and preserve its timestamps.",accept:".srt,.vtt",button:"Translate subtitles",endpoint:"/api/translate"},
 ocr:{title:"Video OCR",crumb:"VIDEO OCR",heading:"Recognize text burned into video",description:"Scan video frames and detect visible text with OCR.",accept:"video/*",button:"Recognize on-screen text",endpoint:"/api/ocr"},
 burner:{title:"Subtitle Burner",crumb:"SUBTITLE BURNER",heading:"Render subtitles into your video",description:"Permanently embed an SRT or VTT subtitle track into a video.",accept:"video/*",button:"Burn subtitles into video",endpoint:"/api/burn"}
};
let activeTool="reader";
const $=id=>document.getElementById(id);
const fileInput=$("media-file");
function renderOptions(){
 const optionSets={
  reader:'<label class="option-row">Output format<select name="format"><option value="srt">SRT</option><option value="vtt">WebVTT</option></select></label>',
  generator:'<label class="option-row">Language<select name="language"><option value="auto">Auto detect</option><option value="en">English</option><option value="km">Khmer</option><option value="zh">Chinese</option><option value="ja">Japanese</option></select></label><label class="option-row">Model size<select name="model"><option value="small">Small — faster</option><option value="medium">Medium — balanced</option><option value="large-v3">Large v3 — best accuracy</option></select></label>',
  translator:'<label class="option-row">Target language<select name="target_language"><option value="km">Khmer</option><option value="en">English</option><option value="zh">Chinese</option><option value="ja">Japanese</option><option value="fr">French</option><option value="es">Spanish</option></select></label>',
  ocr:'<label class="option-row">Frame scan interval<select name="interval"><option value="1">Every 1 second</option><option value="2" selected>Every 2 seconds</option><option value="5">Every 5 seconds</option></select></label>',
  burner:'<label class="option-row">Subtitle file<input type="file" id="subtitle-file" accept=".srt,.vtt,.ass,.ssa" /></label><label class="option-row">Subtitle position<select name="position"><option value="bottom">Bottom</option><option value="top">Top</option></select></label>'
 };
 $("tool-options").innerHTML=optionSets[activeTool]||"";
}
function selectTool(name){
 activeTool=name;const t=tools[name];$("page-title").textContent=t.title;$("crumb").textContent=t.crumb;$("tool-heading").textContent=t.heading;$("tool-description").textContent=t.description;$("run-button").innerHTML=t.button+' <span>→</span>';$("result-title").textContent="Your results appear here";
 fileInput.value="";fileInput.accept=t.accept;$("selected-file").textContent="No file selected";$("empty-state").hidden=false;$("result").hidden=true;$("result").textContent="";$("run-button").disabled=false;renderOptions();
 document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.tool===name));
}
document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>selectTool(b.dataset.tool)));
fileInput.addEventListener("change",()=>{$("selected-file").textContent=fileInput.files[0]?.name||"No file selected";});
const drop=$("dropzone");
drop.addEventListener("dragover",e=>{e.preventDefault();drop.classList.add("dragover")});
drop.addEventListener("dragleave",()=>drop.classList.remove("dragover"));
drop.addEventListener("drop",e=>{e.preventDefault();drop.classList.remove("dragover");if(e.dataTransfer.files.length){fileInput.files=e.dataTransfer.files;$("selected-file").textContent=fileInput.files[0].name}});
async function checkApi(){try{const r=await fetch(API_BASE+"/health",{signal:AbortSignal.timeout(3500)});$("api-status").textContent=r.ok?"Connected":"Unavailable"}catch{$("api-status").textContent="Offline"}}
function showResult(text,downloadName){
 $("empty-state").hidden=true;$("result").hidden=false;$("result").textContent=text;
 if(downloadName){const blob=new Blob([text],{type:"text/plain"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download=downloadName;a.textContent="Download output";const actions=document.createElement("div");actions.className="result-actions";actions.append(a);$("result").append(actions)}
}
$("run-button").addEventListener("click",async()=>{
 const file=fileInput.files[0];if(!file){$("selected-file").textContent="Please choose a file first.";return}
 const form=new FormData();form.append("file",file);
 const options=Object.fromEntries([...$("tool-options").querySelectorAll("select")].map(el=>[el.name,el.value]));
 Object.entries(options).forEach(([k,v])=>form.append(k,v));
 const sub=$("subtitle-file")?.files[0];if(sub)form.append("subtitle_file",sub);
 const button=$("run-button");button.disabled=true;button.textContent="Processing…";$("result-title").textContent="Working on your file";
 $("empty-state").hidden=false;$("empty-state").innerHTML="<strong>Processing your media</strong><p>This may take a while for large videos or AI models. Keep this tab open.</p>";
 try{
  const response=await fetch(API_BASE+tools[activeTool].endpoint,{method:"POST",body:form});
  const data=await response.json().catch(()=>({detail:"The server returned an unreadable response."}));
  if(!response.ok)throw new Error(data.detail||"Processing failed");
  const output=data.subtitle||data.text||data.message||JSON.stringify(data,null,2);
  showResult(output,data.filename||"subtitle-output.txt");$("result-title").textContent="Processing complete";
 }catch(err){$("empty-state").hidden=true;$("result").hidden=false;$("result").textContent="Could not process this file. "+err.message+"\n\nCheck that the backend is running and NEXT API URL is configured. See README for setup.";$("result-title").textContent="Processing error"}
 finally{button.disabled=false;button.innerHTML=tools[activeTool].button+' <span>→</span>'}
});
checkApi();selectTool("reader");