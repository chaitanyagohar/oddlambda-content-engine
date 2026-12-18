// Exercise dashboard logic with a synthetic DOM. No browser, CRM, or other network access.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const el = {}, events = {}, store = {}
const market = 'Interior Designers · Delhi'
const fixture = {
  date:'2026-12-18',week:'2026-W52',audit:{date:'2026-12-14'}, sales:{waiting_for_review:638,viewed:6},
  markets:[{label:market, offer:'Portfolio to consultation', weak:24,checked:38,no_website:18,businesses:60,gap:42}],
  queue:[],shortlist:[],media:{formats:[]},drafts:[{market,keyword:'ROOM2',format:'carousel'}],
  trends:[],watch:[],warnings:[],studio:false
}
const source = fs.readFileSync(process.argv[2] || 'studio/static/business.html','utf8')
const script = source.split('<script>')[1].split('</script>')[0].replace('__ODD_DATA__',JSON.stringify(fixture))
const ctx = vm.createContext({
  document:{getElementById(id){return el[id]??={}},addEventListener(k,f){events[k]=f}},
  FormData:class {constructor(f){return Object.entries(f.data)}},
  window:{scrollTo(){}},localStorage:{getItem(k){return store[k]},setItem(k,v){store[k]=v}},
  clearTimeout(){},setTimeout(){},confirm(){return true}
})
const run = code => vm.runInContext(code,ctx)
const submit = (id,data)=>events.submit({preventDefault(){}, target:{id,data}})
const click = action=>events.click({target:{closest(){return {dataset:{action}}}}})
run(script)
assert.match(el.view.innerHTML,/638/)
for (const page of ['Today','Markets','Campaigns','Sales','Research']){
  run("go('"+page+"')")
  assert(el.view.innerHTML.length>500)
  assert(!el.view.innerHTML.includes('Create drafts in Studio'))
}
const index=run("D.drafts.findIndex(d=>d.keyword==='ROOM2')")
click('new:'+index)
assert.match(el.view.innerHTML,/value="ROOM2"/)
run('S.cost=500')
submit('quote',{effort:'8',extra:'1000',margin:'20'})
assert.match(el.answer.textContent,/6,250/)
const deal={alias:'<hello>',stage:'Delivered',price:10000,paid:3000,expenses:250,hours:2,note:'Price seems high',next:'check',due:'2020-02-02',market,source:'room2'}
submit('deal',deal)
assert.equal(run("S.deals.length"),0)
assert.equal(el.quality.open,true)
submit('deal',{...deal,stage:'Won'})
assert.match(el.view.innerHTML,/7,000/)
assert.match(el.view.innerHTML,/1,750/)
assert(!el.view.innerHTML.includes('<hello>'))
assert(run('valid(S)'))
assert.equal(run('due().length'),1)
submit('test',{note:'Can we set a lower budget?',type:'Interview'})
run("go('Research')")
assert.match(el.view.innerHTML,/Pricing · 2 mentions/)
assert.equal(JSON.parse(store['oddlambda.business.v1']).deals.length,1)
click('edit:0')
submit('deal',{...deal,qa0:true,qa1:true,qa2:true,qa3:true,qa4:true,paid:10000})
assert.equal(run('due().length'),0)
assert(run('valid(S)'))
assert(!run('valid({...S, deals:[{...S.deals[0],paid:99999}]})'))
run("D.markets=[];D.sales=null;D.drafts=[];for(const k of Object.keys(pages))go(k)")
console.log('All five tabs, sales, quote, delivery, follow-ups, feedback and backup checks passed.')
const room = fs.readFileSync('studio/static/room-brief.html','utf8')
const inputs = {}
const roomContext = vm.createContext({document:{getElementById(id){return inputs[id]??={value:''}}}})
vm.runInContext(room.split('<script>')[1].split('</script>')[0],roomContext)
for(const [id,value] of Object.entries({room:'Bedroom',area:'Dwarka',priority:'More storage',budget:'Still deciding',start:'This month'}))inputs[id].value=value
inputs.choices.oninput()
assert.match(inputs.message.textContent,/bedroom in Dwarka/)
assert.match(inputs.message.textContent,/More storage/)
assert(!/https?:\/\/|fetch\(|localStorage|<form[^>]*action=|SUPABASE|638/.test(room))
if(process.argv[2]){
  run('chosen=0')
  assert(source.includes(Buffer.from(room).toString('base64')))
}
console.log('Room brief generation and separation passed.')
