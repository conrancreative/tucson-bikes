// A short, structured research questionnaire; available trip evidence accompanies submissions.
async function initProductFeedback(getTrip) {
  const el=id=>document.getElementById(id),dialog=el('feedback-dialog'),form=el('feedback-form');
  const session=productSessionId();
  let submission=randomSessionId(),reviewed=false,busy=false,trip;
  el('open-feedback').disabled=true;
  let q;try{const response=await fetch('../feedback-questions.json');if(!response.ok)throw Error();q=await response.json();}catch{el('open-feedback').textContent='Feedback unavailable';return;}
  function fill(select,items,placeholder){select.replaceChildren();if(placeholder)select.add(new Option(placeholder,''));Object.entries(items).forEach(([value,label])=>select.add(new Option(label,value)));}
  fill(el('feedback-category'),Object.fromEntries(Object.entries(q.topics).map(([k,v])=>[k,v.label])));
  fill(el('feedback-impact'),q.impacts,'Choose one');fill(el('feedback-experience'),q.experience,'Choose one');
  const redact=s=>s.replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi,'[email removed]').replace(/(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)/g,'[phone removed]');
  function edit(){reviewed=false;el('feedback-preview').hidden=true;el('feedback-edit').hidden=true;el('feedback-submit').textContent='Review feedback';}
  function topic(){const category=el('feedback-category').value;fill(el('feedback-issue'),q.topics[category].issues,'Choose one');const ride=['route','crossing'].includes(category);el('feedback-experience-field').hidden=!ride;el('feedback-experience').required=ride;edit();}
  el('feedback-category').onchange=topic;topic();
  el('feedback-issue').onchange=()=>{el('feedback-expected-label').textContent=el('feedback-issue').value==='cost_model'?'What routing settings would you change?':'What would you do differently?';if(el('feedback-issue').value==='worked_well')el('feedback-impact').value='no_problem';else if(el('feedback-impact').value==='no_problem')el('feedback-impact').value='';};
  el('open-feedback').disabled=false;
  el('open-feedback').onclick=()=>{
    trackProductEvent('feedback_opened');trip=getTrip();edit();setAppNotice(el('feedback-status'),'');
    el('feedback-trip-note').textContent=(trip?.token||trip?.requestId)?'Your feedback includes exact trip points, route options and directions. This helps me work out what happened.':'No route selected. Only your answers will be sent.';
    const routes=trip?.routes||[];el('feedback-option-field').hidden=!routes.length;el('feedback-option').replaceChildren();routes.forEach((r,i)=>el('feedback-option').add(new Option(`${routeOptionLabel(i)} · ${r.miles.toFixed(1)} mi`,String(i))));el('feedback-option').value=String(trip?.selected??0);
    dialog.showModal();
  };
  el('close-feedback').onclick=()=>{if(!busy)dialog.close();};dialog.addEventListener('cancel',event=>{if(busy)event.preventDefault();});el('feedback-edit').onclick=edit;
  form.addEventListener('input',()=>{if(reviewed)edit();});
  function payload(){return {submission_id:submission,anonymous_visitor_id:productVisitorId(),anonymous_session_id:session,category:el('feedback-category').value,
    issue_code:el('feedback-issue').value,impact:el('feedback-impact').value,ride_experience:el('feedback-experience').value,
    message:el('feedback-message').value,expected_outcome:el('feedback-expected').value,road_context:el('feedback-road').value,
    share_trip:Boolean(trip?.token||trip?.requestId),website:el('feedback-website').value,
    ...((trip?.token||trip?.requestId)?{route_token:trip?.token,route_request_id:trip?.requestId,selected_option:trip?.routes?.length?Number(el('feedback-option').value):null}: {})};}
  form.onsubmit=async event=>{
    event.preventDefault();if(busy)return;const data=payload();
    if(['other','feature_request','routing_criterion'].includes(data.issue_code)&&(data.message+data.expected_outcome).trim().length<10){setAppNotice(el('feedback-status'),'Add a short description so I understand what you mean.','warning');el('feedback-message').focus();return;}
    if(data.issue_code!=='routing_criterion'&&(data.issue_code==='worked_well')!==(data.impact==='no_problem')){setAppNotice(el('feedback-status'),'Choose an impact that fits your feedback.','warning');return;}
    if(!reviewed){
      const answers=[
        ['What’s this about?',q.topics[data.category].label],
        ['What happened?',q.topics[data.category].issues[data.issue_code]],
        ['How much did it get in the way?',q.impacts[data.impact]],
        ['How well do you know this ride?',['route','crossing'].includes(data.category)?q.experience[data.ride_experience]:''],
        ['Which route?',data.share_trip&&trip?.routes?.length?el('feedback-option').selectedOptions[0]?.textContent:''],
        ['Anything else to add?',redact(data.message)],
        [el('feedback-expected-label').textContent,redact(data.expected_outcome)],
        ['Road or crossing',redact(data.road_context)]
      ];
      const preview=el('feedback-preview-text');preview.replaceChildren();
      answers.forEach(([question,answer])=>{if(!answer)return;const label=document.createElement('dt'),value=document.createElement('dd');label.textContent=question;value.textContent=answer;preview.append(label,value);});
      el('feedback-preview-trip').textContent=data.share_trip?'You’re sharing exact trip points, route options and directions.':'Only your answers and comments will be sent.';
      el('feedback-preview').hidden=false;el('feedback-edit').hidden=false;el('feedback-submit').textContent='Submit feedback';reviewed=true;el('feedback-submit').focus();return;
    }
    busy=true;el('feedback-submit').disabled=true;el('close-feedback').disabled=true;
    try{const response=await fetch('/api/product-feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});const saved=await response.json();if(!response.ok)throw Error(saved.error||'Couldn’t save feedback. Your draft is still here.');mirrorProductAnalytics('feedback_submitted');form.reset();topic();setAppNotice(el('feedback-status'),`Thanks for the feedback. Saved as ${saved.feedback_id.slice(0,8)}.`,'success');submission=randomSessionId();}
    catch(error){setAppNotice(el('feedback-status'),error.message,'error');}
    finally{busy=false;el('feedback-submit').disabled=false;el('close-feedback').disabled=false;}
  };
}
