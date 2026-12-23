// Trip state stays in session storage; research requests, usage and feedback are recorded separately.
function initRoutePlanner(map,onFocus) {
  const el=id=>document.getElementById(id), labels=[el('plan-start-label'),el('plan-finish-label')];
  const panel=el('ride-panel');
  document.querySelectorAll('.ride-footnote a[target="_blank"]').forEach(markExternalTabLink);
  let points=[null,null],result=null,active=0,busy=false,target=null,routeLayer,selectedGeometry;
  let feedbackToken=null,feedbackRequestId=null,preference=null,preferenceBusy=false;
  const tripStorageKey='tucson-bikes-active-trip-valhalla-v1';
  function rememberTrip(){
    try{
      if(!points.some(Boolean)){sessionStorage.removeItem(tripStorageKey);return;}
      const state={version:1,page:location.pathname+location.search,savedAt:Date.now(),points,result,active,feedbackToken,feedbackRequestId,preference};
      try{sessionStorage.setItem(tripStorageKey,JSON.stringify(state));}
      catch{sessionStorage.setItem(tripStorageKey,JSON.stringify({...state,result:null,feedbackToken:null}));}
    }catch{/* The planner still works when browser storage is unavailable. */}
  }
  function restoreTrip(){
    try{
      const raw=sessionStorage.getItem(tripStorageKey);if(!raw)return false;
      const state=JSON.parse(raw);
      if(state.version!==1||Date.now()-state.savedAt>30*60*1000){sessionStorage.removeItem(tripStorageKey);return false;}
      if(location.search&&state.page!==location.pathname+location.search)return false;
      if(!Array.isArray(state.points)||state.points.length!==2||state.points.some(p=>p&&(!Array.isArray(p.coordinates)||p.coordinates.length!==2||!p.coordinates.every(Number.isFinite))))return false;
      preference=state.preference||null;points=state.points;pointLabels();drawPins();feedbackToken=state.feedbackToken||null;feedbackRequestId=state.feedbackRequestId||state.result?.request_id||null;
      if(state.result?.routes?.length&&points.every(Boolean)){
        result=state.result;active=Number.isInteger(state.active)&&state.active>=0&&state.active<result.routes.length?state.active:0;feedbackToken=state.feedbackToken||null;feedbackRequestId=state.feedbackRequestId||state.result?.request_id||null;render();
        status('Your previous trip and selected route have been restored.','success');
      }else status('Your trip points have been restored. Find bike routes when ready.');
      return true;
    }catch{try{sessionStorage.removeItem(tripStorageKey);}catch{}return false;}
  }
  window.addEventListener('pagehide',rememberTrip);
  const markers=L.layerGroup().addTo(map);
  if(!map.getPane('planned-route')){map.createPane('planned-route');map.getPane('planned-route').style.zIndex=470;}
  function sheet(open=true){panel.classList.toggle('is-collapsed',!open);el('planner-toggle').innerHTML=`<span>${open?'More map':result?'Show route details':'Show planner'}</span><svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="${open?'m4 6 4 4 4-4':'m4 10 4-4 4 4'}"/></svg>`;el('planner-toggle').setAttribute('aria-expanded',String(open));el('planner-handle').setAttribute('aria-expanded',String(open));el('planner-handle').setAttribute('aria-label',open?'Collapse route panel':'Expand route panel');setTimeout(()=>{map.invalidateSize();if(result&&selectedGeometry)fitRoute(selectedGeometry);},0);}
  panel.addEventListener('transitionend',event=>{if(event.target===panel&&event.propertyName==='max-height'&&result&&selectedGeometry)fitRoute(selectedGeometry);});
  function userSheet(open,method,wasCollapsed=panel.classList.contains('is-collapsed')){sheet(open);if(open===wasCollapsed)trackProductEvent('route_panel_changed',{state:open?'expanded':'collapsed',method});}
  el('planner-toggle').onclick=()=>userSheet(panel.classList.contains('is-collapsed'),'button');
  let sheetDrag=null;
  const handle=el('planner-handle');
  function clearSheetDrag(){panel.classList.remove('is-dragging');panel.style.removeProperty('height');panel.style.removeProperty('max-height');}
  handle.onclick=event=>{if(event.detail===0)userSheet(panel.classList.contains('is-collapsed'),'handle');};
  handle.onpointerdown=event=>{
    if(event.button!==0)return;
    const collapsed=panel.classList.contains('is-collapsed'),startHeight=panel.getBoundingClientRect().height;
    panel.classList.add('is-dragging');panel.classList.remove('is-collapsed');
    const expanded=panel.getBoundingClientRect().height;
    const minimum=Math.min(90,expanded);
    sheetDrag={y:event.clientY,startHeight,height:startHeight,expanded,minimum,collapsed,moved:false};
    panel.classList.add('is-dragging');panel.style.maxHeight=`${expanded}px`;panel.style.height=`${startHeight}px`;
    handle.setPointerCapture(event.pointerId);
  };
  handle.onpointermove=event=>{
    if(!sheetDrag)return;
    const delta=sheetDrag.y-event.clientY;
    sheetDrag.moved ||= Math.abs(delta)>5;
    sheetDrag.height=Math.max(sheetDrag.minimum,Math.min(sheetDrag.expanded,sheetDrag.startHeight+delta));
    panel.style.height=`${sheetDrag.height}px`;
  };
  handle.onpointerup=()=>{
    if(!sheetDrag)return;const drag=sheetDrag;sheetDrag=null;clearSheetDrag();
    userSheet(drag.moved?drag.height>(drag.expanded+drag.minimum)/2:drag.collapsed,drag.moved?'drag':'handle',drag.collapsed);
  };
  handle.onpointercancel=()=>{if(!sheetDrag)return;const wasCollapsed=sheetDrag.collapsed;sheetDrag=null;clearSheetDrag();sheet(!wasCollapsed);};
  sheet();
  function status(text,tone='info'){setAppNotice(el('plan-status'),text,tone);}
  function drawPins(){markers.clearLayers();points.forEach((p,i)=>{if(p)L.marker([p.coordinates[1],p.coordinates[0]],{title:i?'Destination':'Start',icon:L.divIcon({className:'trip-pin '+(i?'trip-pin-b':'trip-pin-a'),html:i?'B':'A',iconSize:[30,30],iconAnchor:[15,30]})}).addTo(markers);});}
  function discard(){preference=null;setProductRouteRequest(null);panel.classList.remove('has-results');el('trip-summary').hidden=true;el('planner-title').textContent='Plan your ride';result=null;feedbackToken=null;feedbackRequestId=null;el('plan-options').replaceChildren();el('plan-detail').replaceChildren();if(routeLayer)map.removeLayer(routeLayer);routeLayer=null;onFocus(false);rememberTrip();}
  function pointLabels(){el('plan-copy-coordinates').disabled=points.some(p=>!p);labels.forEach((label,n)=>{label.textContent=points[n]?'✓ '+points[n].label:'Not selected';});}
  function setPoint(index,place){points[index]=place;pointLabels();discard();drawPins();}
  function fitRoute(layer){map.invalidateSize({pan:false});if(!layer.getBounds().isValid())return;const mobile=matchMedia('(max-width: 760px)').matches;map.fitBounds(layer.getBounds(),{paddingTopLeft:[22,mobile?85:40],paddingBottomRight:[22,mobile?Math.min(panel.getBoundingClientRect().height+15,map.getSize().y*.68):25],maxZoom:16});}
  function render(){
    if(routeLayer)map.removeLayer(routeLayer);el('plan-options').replaceChildren();el('plan-detail').replaceChildren();
    if(!result?.routes?.length)return;
    setProductRouteRequest(result.request_id);feedbackRequestId=result.request_id||null;
    panel.classList.add('has-results');el('trip-summary').hidden=false;el('trip-summary-start').textContent=points[0].label;el('trip-summary-finish').textContent=points[1].label;el('planner-title').textContent='Your ride';panel.scrollTop=0;
    result.routes.forEach((r,i)=>{
      const card=document.createElement('div');card.className='ride-card';card.classList.toggle('is-selected',i===active);
      const b=document.createElement('button');b.type='button';b.className='ride-choice';b.setAttribute('aria-pressed',String(i===active));
      b.innerHTML=`<span class="choice-heading">${routeOptionLabel(i)}<strong>${Math.round(r.riding_minutes)} <small>min</small></strong></span><span class="choice-meta">${r.miles.toFixed(1)} miles${r.unverified_major_crossings_or_turns?' · Check crossings':''}</span><span class="choice-via">${esc(r.via||'Bicycle-focused route')}</span>`;
      b.onclick=()=>{trackProductEvent('route_option_selected',{option_index:i});active=i;render();};card.append(b);
      const score=document.createElement('details');score.className='route-score';score.addEventListener('toggle',()=>{if(score.open)trackProductEvent('score_opened',{option_index:i});});
      const summary=document.createElement('summary');summary.innerHTML='Route Score <svg viewBox="0 0 16 16" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="m4 6 4 4 4-4"/></svg>';score.append(summary);
      if(r.maneuvers){
        summary.textContent='Turn-by-turn directions';
        const steps=document.createElement('ol');
        for(const step of r.maneuvers){
          const li=document.createElement('li');
          li.textContent=step.instruction+(step.length?' · '+Math.round(step.length*1000)+' m':'');
          steps.append(li);
        }
        score.append(steps);
      }else{
      const explanation=document.createElement('p');explanation.textContent=`Main-route ordinary road: ${r.ranking_cost.ordinary_distance_meters.toFixed(1)} m. Cost score: ${r.score_breakdown.total_minutes.toFixed(2)} preference minutes (lower is better when ordinary-road distance ties).`;
      if(r.infrastructure_tier!==undefined)explanation.textContent=`Infrastructure tier ${r.infrastructure_tier+1}: ${r.tier_name.replaceAll('_',' ')}. Weighted exposure: ${r.osrm_weight.toFixed(1)}. Lower required tier wins regardless of ETA.`;
      const formula=document.createElement('p');formula.textContent=`${r.score_breakdown.segment_minutes.toFixed(2)} weighted riding + ${r.score_breakdown.crossing_minutes.toFixed(2)} crossing penalties = ${r.score_breakdown.total_minutes.toFixed(2)}. This is not an ETA or a safety rating.`;if(r.infrastructure_tier!==undefined)formula.textContent='First minimize the highest required infrastructure tier; then minimize distance × stress multiplier plus crossing costs. Journey time does not rank routes.';score.append(explanation,formula);
      const streets=document.createElement('details'),heading=document.createElement('summary');heading.textContent='Street-by-street calculation';streets.append(heading);
      const list=document.createElement('ol');r.calculations.forEach(c=>{const li=document.createElement('li');li.textContent=`${c.street} (${c.category.replaceAll('_',' ')}, ${c.route_role.replaceAll('_',' ')}; ${c.speed_mph??'unknown'} mph; ${c.lanes??'unknown'} lanes): ${(c.riding_seconds/60).toFixed(3)} riding min × ${c.factor.toFixed(2)} + ${(c.crossing_penalty_seconds/60).toFixed(2)} crossing = ${((c.segment_preference_seconds+c.crossing_penalty_seconds)/60).toFixed(3)}.`;list.append(li);});streets.append(list);score.append(streets);
      }
      const link=document.createElement('a');link.href=result.methodology_url||'/routes/methodology/';link.target='_blank';link.rel='noopener';link.textContent='How routes are chosen';markExternalTabLink(link);score.append(link);card.append(score);el('plan-options').append(card);
    });
    const preferenceBox=document.createElement('section');preferenceBox.className='route-preference';
    const question=document.createElement('h2');question.textContent='Would you ride this route?';
    const routeCaption=document.createElement('p');routeCaption.textContent=routeOptionLabel(active)+' · Based on what you see on the map.';
    const actions=document.createElement('div');actions.className='route-preference-actions';
    const confirmation=document.createElement('p');confirmation.className='subtle';confirmation.setAttribute('role','status');
    const requestId=result.request_id,option=active,key=String(option);
    if(preference?.requestId!==requestId)preference={requestId,reactions:{}};
    preference.reactions ||= {};
    const saved=preference.reactions[key];
    const followup=document.createElement('details');followup.className='reaction-followup';
    const detailHeading=document.createElement('summary');detailHeading.textContent=saved?.reaction==='needs_work'?'Help improve this route (optional)':'What worked well? (optional)';followup.append(detailHeading);
    followup.hidden=!saved;followup.open=saved?.reaction==='needs_work';
    const form=document.createElement('form');form.className='reaction-form';
    function selectField(labelText,items){const label=document.createElement('label'),select=document.createElement('select');label.append(document.createTextNode(labelText),select);items.forEach(([value,text])=>select.add(new Option(text,value)));form.append(label);return select;}
    const issue=selectField('What’s the main issue?',[['','Choose an issue'],['missed_infrastructure','Missing bike infrastructure'],['busy_road','Uncomfortable road'],['uncontrolled_crossing','Uncomfortable crossing or turn'],['detour','Unnecessary detour'],['wrong_direction','Incorrect direction or access'],['other','Other']]);
    const impact=selectField('How much does it affect the ride?',[['','Choose the impact'],['minor','A small inconvenience'],['workaround','I would need a different way'],['blocked','I could not use this route']]);
    const best=selectField('Is another option better? (optional)',[['','Haven’t compared / no preference'],...result.routes.map((r,i)=>[String(i),routeOptionLabel(i)]),['-1','None of these']]);
    const experience=selectField('How familiar are you with this ride?',[['map_review','Only reviewing the map'],['know_area','I know these roads'],['ridden_part','I rode part of this route'],['ridden_all','I rode the whole route']]);
    const commentLabel=document.createElement('label');commentLabel.textContent='Anything else? (optional)';const comment=document.createElement('textarea');comment.maxLength=4000;comment.rows=3;commentLabel.append(comment);form.append(commentLabel);
    const send=document.createElement('button');send.type='submit';send.className='text-button';send.textContent='Send details';form.append(send);followup.append(form);
    preference.drafts ||= {};
    const draft=preference.drafts[key] ||= {submission:randomSessionId()};
    for(const [name,control] of Object.entries({issue,impact,best,experience,comment}))if(draft[name]!==undefined)control.value=draft[name];
    form.addEventListener('input',()=>{for(const [name,control] of Object.entries({issue,impact,best,experience,comment}))draft[name]=control.value;rememberTrip();});
    let submission=draft.submission;
    function updateReaction(){const current=preference.reactions[key];const negative=current?.reaction==='needs_work';issue.parentElement.hidden=impact.parentElement.hidden=!negative;issue.required=impact.required=negative;followup.hidden=!current;detailHeading.textContent=negative?'Help improve this route (optional)':'What worked well? (optional)';actions.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.reaction===current?.reaction)));}
    for(const [reaction,label] of [['would_ride','👍 Would ride'],['needs_work','👎 Needs work']]){
      const button=document.createElement('button');button.type='button';button.className='quiet-button';button.dataset.reaction=reaction;button.textContent=label;
      button.onclick=async()=>{
        if(preferenceBusy)return;preferenceBusy=true;actions.querySelectorAll('button').forEach(b=>b.disabled=true);confirmation.textContent='Saving your reaction…';
        try{await submitRouteReaction(option,reaction,requestId);if(result?.request_id===requestId){preference.reactions[key]={reaction};rememberTrip();confirmation.textContent='Reaction saved ✓ You can change your answer.';updateReaction();followup.open=reaction==='needs_work';}}
        catch(error){confirmation.textContent=error.message;}
        finally{preferenceBusy=false;actions.querySelectorAll('button').forEach(b=>b.disabled=false);if(!preferenceBox.isConnected&&result?.request_id===requestId)render();}
      };actions.append(button);
    }
    form.onsubmit=async event=>{
      event.preventDefault();if(preferenceBusy)return;const negative=preference.reactions[key]?.reaction==='needs_work';
      if(negative&&issue.value==='other'&&comment.value.trim().length<10){confirmation.textContent='Tell me a little about what went wrong.';comment.focus();return;}
      preferenceBusy=true;send.disabled=true;confirmation.textContent='Sending your details…';
      try{
        const crossing=negative&&issue.value==='uncontrolled_crossing';
        const response=await fetch('/api/product-feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({submission_id:submission,anonymous_visitor_id:productVisitorId(),anonymous_session_id:productSessionId(),route_request_id:requestId,selected_option:option,category:crossing?'crossing':'route',issue_code:negative?issue.value:'worked_well',impact:negative?impact.value:'no_problem',ride_experience:experience.value,message:comment.value})});
        const body=await response.json();if(!response.ok)throw Error(body.error||'Could not save your details. Please try again.');
        if(best.value!=='')await submitRoutePreference(Number(best.value),'unspecified',requestId);
        confirmation.textContent='Thank you. Your details are saved.';submission=randomSessionId();draft.submission=submission;rememberTrip();followup.open=false;
      }catch(error){confirmation.textContent=error.message;}
      finally{preferenceBusy=false;send.disabled=false;}
    };
    if(saved)confirmation.textContent='Reaction saved ✓ You can change your answer.';
    updateReaction();preferenceBox.append(question,routeCaption,actions,confirmation,followup);el('plan-options').append(preferenceBox);
    routeLayer=L.layerGroup().addTo(map);let chosen;
    result.routes.forEach((r,i)=>{
      const selected=i===active, layer=L.geoJSON(r.geojson,{pane:'planned-route',style:f=>({color:selected?(f.properties.last_resort?'#b54728':'#145b68'):'#7f9da8',weight:5,opacity:selected ? 0.68 : 0.48,dashArray:selected&&f.properties.category.startsWith('ordinary_')?'9 5':null}),onEachFeature:(f,l)=>{
        if(selected)l.bindPopup(bikewayPopup(f.properties.street,ROUTE_INFRA_LABELS[f.properties.category]||f.properties.category.replaceAll('_',' ')),{className:'bikeway-popup-shell',maxWidth:240});
        else l.on('click',()=>{if(target===null){trackProductEvent('route_option_selected',{option_index:i});active=i;render();}});
      }}).addTo(routeLayer);if(selected)chosen=layer;
    });
    chosen.bringToFront();selectedGeometry=chosen;const r=result.routes[active];
    const note=document.createElement('p');note.className='ride-time-note';note.textContent=r.maneuvers?'Estimated by Valhalla. Check crossings, trail access and closures before riding.':'Riding time at 9 mph. Allow extra time for lights and stops.';el('plan-detail').append(note);
    const annotations=r.presentation||{verified_crossings:[],cautions:[]};
    annotations.verified_crossings.forEach(crossing=>L.marker([crossing.coordinates[1],crossing.coordinates[0]],{title:crossing.location,icon:L.divIcon({className:'route-signal',html:'<span aria-hidden="true">🚦</span>',iconSize:[26,26],iconAnchor:[13,13]})}).bindPopup(`<strong>${esc(crossing.kind==='Traffic Signal'?'Traffic signal':crossing.kind==='Push Button Crossings'?'Push-button crossing':'Verified controlled crossing')}</strong><p>${esc(crossing.location)}</p><small>Signal matched to this junction; bicycle turn protection may be unknown.</small>`).addTo(routeLayer));
    const visibleCautions=annotations.cautions.filter(c=>c.kind!=='entrance'||(c.location.startsWith('Start')?result.start_access_meters:result.finish_access_meters)>100);
    if(visibleCautions.length){const box=document.createElement('div');box.className='ride-caution app-notice';box.dataset.tone='warning';const title=document.createElement('strong');title.textContent='Before you ride';box.append(title);visibleCautions.forEach(c=>{const p=document.createElement('p');p.textContent=c.message;box.append(p);});el('plan-detail').append(box);}
    const details=document.createElement('details');details.className='ride-road-list';details.addEventListener('toggle',()=>{if(details.open)trackProductEvent('infrastructure_mix_opened');});const summary=document.createElement('summary');summary.innerHTML='Infrastructure mix <svg class="mix-chevron" viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path d="m4 6 4 4 4-4"/></svg>';details.append(summary);
    const composition=new Map();r.geojson.features.forEach(f=>{const category=f.properties.category;composition.set(category,(composition.get(category)||0)+f.properties.meters);});
    const total=[...composition.values()].reduce((a,b)=>a+b,0),list=document.createElement('ul');
    [...composition].sort((a,b)=>b[1]-a[1]).forEach(([category,meters])=>{const li=document.createElement('li');const name=ROUTE_INFRA_LABELS[category]||category.replaceAll('_',' '),swatch=document.createElement('span');swatch.className='layer-swatch';swatch.style.background=BIKE_INFRA_COLORS[name]||'#64748b';swatch.setAttribute('aria-hidden','true');li.append(swatch,document.createTextNode(`${name} · ${total?(100*meters/total).toFixed(1):'0.0'}%`));list.append(li);});details.append(list);if(!r.maneuvers)el('plan-detail').append(details);
    onFocus(true);fitRoute(chosen);rememberTrip();
  }
  map.on('resize',()=>{if(result&&selectedGeometry)fitRoute(selectedGeometry);});
  function stopPicking(){target=null;el('map-pick-notice').hidden=true;map.getContainer().style.cursor='';map.getContainer().classList.remove('is-picking');}
  function pick(index){target=index;sheet(false);el('map-pick-notice').hidden=false;el('map-pick-text').textContent=`Tap the map to set your ${index?'destination':'start'}.`;map.getContainer().style.cursor='crosshair';map.getContainer().classList.add('is-picking');}
  el('plan-pick-start').onclick=()=>pick(0);el('plan-pick-finish').onclick=()=>pick(1);el('cancel-map-pick').onclick=()=>{stopPicking();sheet();};
  map.on('click',e=>{if(target===null||busy)return;const index=target;trackProductEvent('map_point_selected',{point:index===0?'start':'destination'});setPoint(index,{label:'Selected on map',coordinates:[e.latlng.lng,e.latlng.lat]});if(index===0){pick(1);el('map-pick-text').textContent='Start selected. Tap the map to set your destination.';}else if(!points[0])pick(0);else{stopPicking();sheet();status('Both points selected. Find your bike routes.','success');}});
  el('plan-edit').onclick=()=>{panel.classList.remove('has-results');el('trip-summary').hidden=true;el('planner-title').textContent='Plan your ride';sheet();el('plan-pick-start').focus();};
  el('plan-copy-coordinates').onclick=async()=>{
    if(points.some(p=>!p)){status('Choose a start and destination on the map first.');return;}
    const coordinateText=points.map((point,index)=>`${index?'Destination':'Start'}: ${point.coordinates[1].toFixed(7)}, ${point.coordinates[0].toFixed(7)}`).join('\n');
    try{await navigator.clipboard.writeText(coordinateText);status('Copied trip coordinates.','success');}
    catch{status('Clipboard access was blocked. Allow clipboard access for localhost and try again.','error');}
  };
  el('plan-swap').onclick=()=>{if(busy)return;trackProductEvent('trip_swapped');points.reverse();pointLabels();discard();drawPins();status('Start and destination swapped.','success');};
  el('plan-clear').onclick=()=>{if(busy)return;trackProductEvent('trip_cleared');stopPicking();points=[null,null];pointLabels();discard();drawPins();sheet();status('Choose your start and destination on the map.');};
  el('route-plan-form').onsubmit=async e=>{
    e.preventDefault();if(busy)return;if(points.some(p=>!p)){status('Choose a start and destination on the map first.');pick(points[0]?1:0);return;}
    const requestStarted=performance.now(),requestId=randomSessionId();
    busy=true;stopPicking();discard();feedbackRequestId=requestId;setProductRouteRequest(requestId);trackProductEvent('route_requested');sheet();const controls=[...document.querySelectorAll('#route-plan-form input,#route-plan-form button,#plan-example,#plan-clear')];controls.forEach(c=>c.disabled=true);status('Finding bicycle-focused routes…');
    try{const response=await fetch('/api/plan-route',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({start:points[0].coordinates,finish:points[1].coordinates,request_id:requestId,anonymous_visitor_id:productVisitorId(),anonymous_session_id:productSessionId()})});const data=await response.json();trackProductEvent('route_result',{outcome:response.ok?'success':'error',option_count:data.routes?.length||0,duration_ms:Math.min(300000,Math.round(performance.now()-requestStarted))});feedbackToken=data.feedback_token||null;
      if(!response.ok){status(`${data.error||'No route found.'} Try a nearby public entrance. You can flag this with feedback.`,'warning');return;}
      result=data;active=0;render();status(`${result.routes.length} ride${result.routes.length===1?'':'s'} to compare. Select one to see it on the map.`,'success');
    }catch{trackProductEvent('route_result',{outcome:'error',option_count:0,duration_ms:Math.min(300000,Math.round(performance.now()-requestStarted))});status('Couldn’t reach the route planner. Your selected points are still here. Please try again.','error');}
    finally{busy=false;controls.forEach(c=>c.disabled=false);}
  };
  el('plan-example').onclick=()=>{setPoint(0,{label:'Tucson Hop Shop',coordinates:[-110.9135474,32.2658946]});setPoint(1,{label:'Café Passe',coordinates:[-110.9656672,32.2266999]});el('route-plan-form').requestSubmit();};
  initProductFeedback(()=>(feedbackToken||feedbackRequestId)?{token:feedbackToken,requestId:feedbackRequestId,selected:result?.routes?.length?active:null,routes:result?.routes||[]}:null);
  if(restoreTrip())return;
  const query=new URLSearchParams(location.search),benchmark=query.get('benchmark');
  if(benchmark&&/^journey-\d{3}$/.test(benchmark)){
    fetch(`/api/routing-benchmark/case/${benchmark}`).then(async response=>{const saved=await response.json();if(!response.ok)throw Error(saved.error);setPoint(0,{label:saved.start_place.name,coordinates:saved.start_place.coordinates});setPoint(1,{label:saved.finish_place.name,coordinates:saved.finish_place.coordinates});feedbackToken=saved.feedback_token||null;if(saved.result.routes?.length){result=saved.result;active=0;render();}status(`Saved test ride. ${saved.summary.error||'Select an option or pick new map points.'}`);}).catch(error=>status(error.message));
  }else if(query.get('plan')==='hop-shop')el('plan-example').click();
}
