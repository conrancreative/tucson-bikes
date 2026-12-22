// Pointer capture keeps the handle responsive even when the pointer leaves it.
export function sheetControls(sheet,handle,onChange){
  const detents=['peek','half','full']
  let drag
  const current=()=>detents.indexOf(sheet.dataset.detent)
  function snap(detent){
    sheet.dataset.detent=detent
    sheet.style.removeProperty('height')
    sheet.classList.remove('dragging')
    handle.setAttribute('aria-label','Ride panel, '+detent+'. Drag or press to change height.')
    handle.setAttribute('aria-expanded',String(detent!=='peek'))
    onChange?.(detent)
  }
  handle.addEventListener('pointerdown',e=>{
    if(e.button!==0)return
    drag={y:e.clientY,height:sheet.offsetHeight,moved:false}
    handle.setPointerCapture(e.pointerId)
    sheet.classList.add('dragging')
  })
  handle.addEventListener('pointermove',e=>{
    if(!drag)return
    const delta=drag.y-e.clientY
    if(Math.abs(delta)>5)drag.moved=true
    if(drag.moved)sheet.style.height=Math.max(145,Math.min(innerHeight*.85,drag.height+delta))+'px'
  })
  function finish(e){
    if(!drag)return
    const delta=drag.y-e.clientY
    const next=drag.moved?Math.max(0,Math.min(2,current()+(delta>30?1:delta< -30?-1:0))):(current()+1)%3
    drag=null
    snap(detents[next])
  }
  handle.addEventListener('pointerup',finish)
  handle.addEventListener('pointercancel',()=>{drag=null;snap(sheet.dataset.detent)})
  handle.addEventListener('click',e=>{if(e.detail===0)snap(detents[(current()+1)%3])})
  handle.addEventListener('keydown',e=>{
    if(!['ArrowUp','ArrowDown','Home','End'].includes(e.key))return
    e.preventDefault()
    snap(detents[e.key==='Home'?0:e.key==='End'?2:Math.max(0,Math.min(2,current()+(e.key==='ArrowUp'?1:-1)))])
  })
  snap('half')
  return snap
}
