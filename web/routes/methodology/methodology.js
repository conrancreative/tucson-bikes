(async()=>{
  const el=id=>document.getElementById(id),query=new URLSearchParams(location.search),run=query.get('run');
  try{
    const response=await fetch('/api/route-methodology'+(run?'?run='+encodeURIComponent(run):''));if(!response.ok)throw Error();const data=await response.json(),m=data.model,p=data.policy;
    el('version').textContent=m.version+(data.evaluation?' · Saved evaluation: '+data.evaluation:'');
    el('model-status').textContent=m.status==='experimental_uncalibrated'?'In testing':m.status.replaceAll('_',' ');
    el('speed').textContent=p.average_cycling_speed_mph;
    if(location.hostname==='beta.thomaspconran.com'){
      const date=data.deployment?.deployed_at;
      el('deployment-date').textContent=date?'Deployed '+new Date(date).toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'}):'Deployed · date unavailable';
    }
    const names={shared_use_path:'Shared-use path',separated_bike_lane:'Separated / protected lane',enhanced_bike_route:'Enhanced bike route',bike_boulevard:'Bike boulevard',bike_lane:'Painted bike lane / striped shoulder / frontage-road lane',signed_bike_route:'Signed/shared-road route',ordinary_below_30:'Ordinary road below 30 mph',ordinary_30_to_40:'Ordinary road at 30–40 mph',ordinary_unknown_speed:'Ordinary road with unknown speed',last_resort:'Ordinary road above 40 mph or with more than 5 lanes'};
    if(m.engine==='osrm'){names.bike_lane='Painted bike lane below 35 mph';names.bike_lane_high='Painted bike lane 35+ mph or unknown speed';}
    const orderedKeys=Object.keys(names).sort((a,b)=>m.multipliers[a]-m.multipliers[b]);
    orderedKeys.forEach(key=>{const value=m.multipliers[key];const row=document.createElement('tr'),label=document.createElement('td'),factor=document.createElement('td');label.textContent=names[key]||key;factor.textContent='×'+value.toFixed(2);row.append(label,factor);el('weights').append(row);});
    const bands=m.unprotected_lane_speed_penalties,items=[
      `For painted lanes, enhanced and signed routes, add ${bands.above_30_below_40_mph.toFixed(2)} above 30 and below 40 mph, or ${bands['40_or_more_mph'].toFixed(2)} at 40 mph and above.`,
      `Add ${bands.five_or_more_lanes.toFixed(2)} on those routes when there are at least five vehicle lanes.`,
      `Add ${m.unknown_speed_penalty_multiplier.toFixed(2)} when speed is unknown, except on shared-use paths, separated lanes and verified bike boulevards.`,
      `Add ${m.unknown_lane_penalty_multiplier.toFixed(2)} when the lane count is unknown and there is no physical bike lane or path, except on a verified bike boulevard.`,
      `Verified bike boulevards keep the same base multiplier through their crossings, roundabouts and confirmed connecting sections, including sections with incomplete tags.`,
      `Ordinary roads above 40 mph or with more than five vehicle lanes get the last-resort weight.`];
    if(m.engine==='osrm')items.splice(0,items.length,'The route must use the lowest required infrastructure tier that can connect the trip. Ordinary roads are considered only after every bike-infrastructure tier fails to connect it.','Within that tier, minimize distance × stress multiplier plus crossing costs. Travel time cannot promote a higher-stress tier.','Left turns onto streets above 35 mph are prohibited, including at signals. Unknown-speed left turns are allowed with a warning.','Painted lanes below 35 mph rank ahead of painted lanes at 35 mph or above. Unknown-speed painted lanes use the higher tier.','Start/end approaches are limited to 150m and are shown separately; they are not mapped rides.');
    items.forEach(text=>{const li=document.createElement('li');li.textContent=text;el('modifiers').append(li);});
    el('crossing').textContent=`A verified crossing matched to the route adds no cost, whether it has a traffic signal or a push button. A crossing within the same verified bike boulevard keeps the boulevard score even when its control is unverified; this does not confirm that a signal exists. Other unverified major crossings or turns add ${(m.unverified_major_crossing_penalty_seconds/60).toFixed(2)} preference minutes. A modeled U-turn adds 0.75 minutes; immediate out-and-back moves are excluded.`;
    if(m.signalized_turn_unknown_protection_penalty_seconds!==undefined)el('crossing').textContent+=` Outside the same verified bike boulevard, if a signal is confirmed at a turn but bicycle turn protection is unknown, the planner adds ${(m.signalized_turn_unknown_protection_penalty_seconds/60).toFixed(2)} minutes instead. These are preference costs, not estimates of waiting time.`;
    const pathTime=60/p.average_cycling_speed_mph,laneTime=pathTime/2,pathWeight=m.multipliers.shared_use_path,laneWeight=m.multipliers.bike_lane+bands.above_30_below_40_mph,crossingCost=m.unverified_major_crossing_penalty_seconds/60;
    el('worked-example').textContent=`${pathTime.toFixed(2)} × ${pathWeight.toFixed(2)} + ${laneTime.toFixed(2)} × ${laneWeight.toFixed(2)} + ${crossingCost.toFixed(2)} = ${(pathTime*pathWeight+laneTime*laneWeight+crossingCost).toFixed(2)} preference minutes. Riding time: ${(pathTime+laneTime).toFixed(1)} minutes before stops. Streets without bike infrastructure between the start and destination approaches: 0 miles (the whole main route uses bike infrastructure).`;
    if(m.engine==='osrm'){el('worked-example').textContent='A connected tier-4 trip (painted lanes below 35 mph or better) wins over every tier-5/6/7 trip, regardless of travel time. Within tier 4, lower total distance × multiplier plus crossing costs wins. ETA at 9 mph is displayed separately.';el('crossing').textContent='Verified traffic signals and push-button crossings add no crossing preference cost. Unknown controls retain the existing crossing penalty, except within the same verified boulevard corridor. A protected crossing never exempts the ban on left turns onto roads above 35 mph.';}
    const json=JSON.stringify(data,null,2);
    el('model-json').textContent=json;
    const copy=el('copy-model');copy.disabled=false;
    copy.addEventListener('click',async()=>{
      const table=['| Facility | Base weight |','| --- | --- |',...orderedKeys.map(key=>'| '+names[key]+' | ×'+m.multipliers[key].toFixed(2)+' |')].join('\n');
      const text=m.version+'\n\n'+table+'\n\nFull model configuration\n'+json;
      try{
        if(navigator.clipboard&&window.isSecureContext)await navigator.clipboard.writeText(text);
        else{
          const area=document.createElement('textarea');area.value=text;area.style.position='fixed';area.style.opacity='0';document.body.append(area);area.select();
          try{if(!document.execCommand('copy'))throw Error();}finally{area.remove();}
        }
        el('copy-model-status').textContent='Copied table and model JSON.';
      }catch{el('copy-model-status').textContent='Copy unavailable. Select and copy the table and JSON manually.';}
    });
    const detail=document.querySelector('.model-details');
    detail.addEventListener('toggle',()=>{detail.querySelector('summary').textContent=detail.open?'Hide model details':'Show model details';});
  }catch{el('version').textContent='The model settings couldn’t be loaded. Please refresh and try again.';}
})();
