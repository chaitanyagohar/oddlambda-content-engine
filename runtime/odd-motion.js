// Installed after scenes.js. This does not replace any existing scene.
(()=>{
 const R=window.OLR
 R.scenes.oddMachine=(spec,c)=>{
  const portrait=c.H>c.W*1.5,canvas=document.createElement('canvas'),g=canvas.getContext('2d')
  canvas.width=1080;canvas.height=portrait?1920:1350
  canvas.style.cssText='position:absolute;inset:0;width:100%;height:100%'
  const dark=spec.dark!==false,logo=new Image()
  logo.src=c.src('@brand/word-'+(dark?'light':'dark')+'.png')
  logo.style.display='none'
  c.el.append(logo,canvas)
  const state={v:0},paint=()=>{
    OddMotion.machine(g,portrait,String(spec.headline||'OddLambda'),spec.labels||[],spec.index||0,spec.total||1,state.v,logo.naturalWidth?logo:undefined,dark,spec.accent||'#ff632b',spec.pace||1,!!spec.film)
  }
  return {layout(){if(!logo.naturalWidth)throw Error('Missing OddLambda wordmark');paint()},
   anim(tl,t,d){tl.fromTo(state,{v:0},{v:1,duration:d,ease:'none',immediateRender:false,onUpdate:paint},t)}}
 }
})()
