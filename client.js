const $=id=>document.getElementById(id), form=document.querySelector('form[action="/"]')
let rows=[], saved=[], historyMode=false, limit=30, loading=false
try{saved=JSON.parse(localStorage.getItem('jobs')||'[]')}catch{}
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
function fitCards(){
 document.querySelectorAll('#cards article p').forEach(p=>{
  const full=p.dataset.original ||= p.textContent.trim()
  const fits=t=>{p.textContent=t;return p.scrollHeight<=p.clientHeight+1}
  if(fits(full))return
  const focus=full.search(/\b(?:no|unable|without|cannot|can't|do not|will not|not able|ineligible|we can|we will|we offer|we provide|visa sponsorship|sponsorship)\b/i)
  const words=(focus>0?'… '+full.slice(focus):full).split(/\s+/)
  let n=words.length
  while(n>0){
   const t=words.slice(0,n--).join(' ').replace(/[ ,;:…]+$/,'')
   if(t && fits(t+(/[.!?]$/.test(t)?'':'…')))return
  }
  p.textContent='…'
 })
}
window.addEventListener('resize',fitCards)
function draw(){
 let q=$('query').value.toLowerCase().trim().split(/\s+/)
 let items=(historyMode?saved:rows).filter(j=>(!$('field').value||j.field===$('field').value)&&(!$('signal').value||j.label===$('signal').value)&&q.every(w=>[j.name,j.title,j.loc,j.field].join(' ').toLowerCase().includes(w)))
 $('count').textContent=(historyMode?'Saved history · ':'Live results · ')+items.length+' jobs'
 $('cards').innerHTML=items.slice(0,limit).map(j=>'<article><b class="'+esc(j.label)+'">'+esc(j.label)+'</b> · '+esc(j.field)+'<h2>'+esc(j.title)+'</h2>'+esc(j.name)+' · '+esc(j.loc)+"<br><small>"+esc(j.note||"")+"</small>"+'<p>'+esc(/[.!?…]$/.test(j.proof)?j.proof:j.proof.replace(/\s+\S+$/, '')+'…')+'</p><a target="_blank" rel="noopener noreferrer" href="'+esc(j.link)+'">Read full advert ↗</a></article>').join('')
 fitCards()
 $('more').hidden=items.length<=limit
}
$('more').onclick=()=>{limit+=30;draw()}
$('history').onclick=()=>{historyMode=!historyMode;$('history').textContent=historyMode?'Back to results':'Saved history';draw()}
form.oninput=()=>{limit=30;draw()}
form.onreset=()=>setTimeout(draw,0)
form.onsubmit=e=>{e.preventDefault();if(!loading)load()}
async function load(){
 loading=true;historyMode=false;$('history').textContent='Saved history';rows=[];limit=30
 let queue=boards.slice(),done=0,failed=0,seen=new Set()
 $('progress').textContent='Checking employer boards…';draw()
 async function next(){
 while(queue.length){
 let b=queue.shift()
 try{
 let res=await fetch('/jobs/'+encodeURIComponent(b),{signal:AbortSignal.timeout(16000)})
 if(!res.ok)throw Error()
 for(let j of await res.json())if(!seen.has(j.link)){seen.add(j.link);rows.push(j)}
 }catch{failed++}
 done++
 $('progress').textContent=done+' / '+boards.length+' boards checked · '+failed+' unavailable'
 if(done%5===0||done===1)draw()
 }}
 await Promise.all(Array.from({length:5},next))
 rows.sort((a,b)=>['Green','Yellow','Red'].indexOf(a.label)-['Green','Yellow','Red'].indexOf(b.label))
 saved=rows.concat(saved.filter(j=>!seen.has(j.link))).slice(0,2500)
 try{localStorage.setItem('jobs',JSON.stringify(saved))}catch{}
 if(!rows.length)$('progress').textContent+=' · No live jobs found. Try again or open saved history.'
 loading=false;draw()
}
load()
