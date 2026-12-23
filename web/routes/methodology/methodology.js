(async()=>{
  const el=id=>document.getElementById(id),query=new URLSearchParams(location.search),run=query.get('run');
  try{
    const response=await fetch('/api/route-methodology'+(run?'?run='+encodeURIComponent(run):''));if(!response.ok)throw Error();const data=await response.json(),m=data.model;
    el('version').textContent=m.version+(data.evaluation?' · Saved evaluation: '+data.evaluation:'');
    el('model-status').textContent=m.status==='experimental_uncalibrated'?'In testing':m.status.replaceAll('_',' ');

    if(['beta.thomaspconran.com','swahveh.com','www.swahveh.com','swah-veh.com','www.swah-veh.com'].includes(location.hostname)){
      const date=data.deployment?.deployed_at;
      el('deployment-date').textContent=date?'Deployed '+new Date(date).toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'}):'Deployed · date unavailable';
    }
    const json=JSON.stringify(data,null,2);
    el('model-json').textContent=json;
    const copy=el('copy-model');copy.disabled=false;
    copy.addEventListener('click',async()=>{
      const text=json;
      try{
        if(navigator.clipboard&&window.isSecureContext)await navigator.clipboard.writeText(text);
        else{
          const area=document.createElement('textarea');area.value=text;area.style.position='fixed';area.style.opacity='0';document.body.append(area);area.select();
          try{if(!document.execCommand('copy'))throw Error();}finally{area.remove();}
        }
        el('copy-model-status').textContent='Copied model JSON.';
      }catch{el('copy-model-status').textContent='Copy unavailable. Select and copy the JSON manually.';}
    });
    const detail=document.querySelector('.model-details');
    detail.addEventListener('toggle',()=>{detail.querySelector('summary').textContent=detail.open?'Hide model details':'Show model details';});
  }catch{el('version').textContent='The model settings couldn’t be loaded. Please refresh and try again.';}
})();
