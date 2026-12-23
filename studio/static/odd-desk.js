(()=>{
 const nav=document.querySelector('aside nav');if(!nav)return
 const a=document.createElement('a');a.href='/odd-team';a.target='_blank';a.rel='noreferrer';a.textContent='Team desk ↗';nav.prepend(a)
 const b=document.createElement('a');b.href='#';b.textContent='Sync drafts';nav.appendChild(b)
 let busy=false
 async function sync(){
  if(busy)return;busy=true
  try{
   const r=await fetch('/api/odd-team/sync',{method:'POST',headers:{'x-odd-studio':'1'}})
   if(!r.ok)throw Error()
   const x=await r.json()
   b.textContent=x.setup?'Connect desk':x.waiting?'No new draft':x.created?'Draft added · reload':'Draft synced'
   b.title=x.setup?'Run python -m oddteam.connect from your project':'Check for new work'
   if(x.created)b.onclick=evt=>{evt.preventDefault();location.reload()}
  }catch{b.textContent="Retry desk sync"}finally{busy=false}
 }
 b.onclick=evt=>{evt.preventDefault();sync()};sync();setInterval(()=>{if(!document.hidden)sync()},900000)
})()
