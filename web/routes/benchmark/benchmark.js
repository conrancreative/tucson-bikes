(async () => {
  const el = id => document.getElementById(id);
  if (!["localhost","127.0.0.1","[::1]"].includes(location.hostname)) { el("run").textContent = "This benchmark is available only in the local preview."; return; }
  let summary, selected, active = 0, pageSize = 20;
  const outcome = status => ({routed:"Routes returned",integrity_failure:"Check route or loop",no_connected_route:"No connected route",endpoint_issue:"Endpoint pin issue",search_limit:"Search limit"}[status] || status);
  async function json(url, options) { const r = await fetch(url, options), data = await r.json(); if (!r.ok) throw new Error(data.error || "Could not load the local benchmark"); return data; }
  function list() {
    el("cases").replaceChildren();
    const query = el("search").value.toLowerCase(), filter = el("filter").value;
    const rows = summary.cases.filter(c => (filter !== "flagged" || c.needs_review) && (filter !== "unreviewed" || !c.review) && (filter !== "failures" || c.status !== "routed") && `${c.id} ${c.name} ${c.flags.join(" ")} ${c.group}`.toLowerCase().includes(query));
    el("count").textContent = `${Math.min(pageSize,rows.length)} of ${rows.length} journeys shown · ${summary.cases.filter(c => c.review).length} reviewed`;
    el("more").hidden=pageSize>=rows.length;
    rows.sort((a,b) => (a.status === "routed") - (b.status === "routed") || b.flags.length-a.flags.length || a.id.localeCompare(b.id));
    rows.slice(0,pageSize).forEach(c => {
      const button = document.createElement("button"); button.textContent = `${c.id}: ${c.start_name} (${c.start_region}) → ${c.finish_name} (${c.finish_region})`;
      const info = document.createElement("small"); info.textContent = `${outcome(c.status)} · ${c.options} options · ${c.flags.map(f=>f.replaceAll("_"," ")).join(", ") || "No issues flagged"}${c.review ? " · reviewed" : ""}`;
      button.append(info); button.onclick = () => loadCase(c.id); el("cases").append(button);
    });
  }
  function details() {
    const routes = selected.result.routes || []; el("choices").replaceChildren(); el("scores").replaceChildren();
    routes.forEach((r,i) => { const b = document.createElement("button"); b.textContent = `${i+1}. ${r.via} · ${r.miles} mi · score ${r.score_breakdown.total_minutes.toFixed(2)}`; b.setAttribute("aria-pressed", String(i === active)); b.onclick = () => { active=i; details(); }; el("choices").append(b); });
    const table = document.createElement("table"); table.className = "scores";
    const header = document.createElement("tr"); ["Metric",...routes.map((_,i) => `Option ${i+1}`)].forEach(t => { const th = document.createElement("th"); th.textContent=t; header.append(th); }); table.append(header);
    for (const [name,value] of [["Miles",r=>r.miles],["Riding minutes",r=>r.riding_minutes],["Weighted riding",r=>r.score_breakdown.segment_minutes.toFixed(2)],["Crossing cost",r=>r.score_breakdown.crossing_minutes.toFixed(2)],["Total score",r=>r.score_breakdown.total_minutes.toFixed(2)],["Main ordinary metres",r=>r.ranking_cost.ordinary_distance_meters.toFixed(1)],["Stress",r=>r.stress.level]]) {
      const tr=document.createElement("tr"), th=document.createElement("th"); th.textContent=name; tr.append(th); routes.forEach(r=>{const td=document.createElement("td");td.textContent=value(r);tr.append(td);});table.append(tr);
    }
    if (routes.length) el("scores").append(table);
    const r = routes[active];
    el("calculations").textContent = JSON.stringify({start:selected.start_place,finish:selected.finish_place,calculations:r?.calculations,error:selected.summary.error,integrity_errors:selected.summary.integrity_errors},null,2);
  }
  async function loadCase(id) {
    try {
      selected=await json(`/api/routing-benchmark/case/${id}`);active=0;
      el("title").textContent=selected.case.name;
      el("case-info").textContent=`${id} · ${selected.case.group.replaceAll("_"," ")} · ${outcome(selected.summary.status)} · ${selected.start_place.region} to ${selected.finish_place.region} · saved graph ${summary.graph_version}`;
      el("flags").textContent=[...selected.summary.flags.map(f=>f.replaceAll("_"," ")),selected.summary.error || ""].filter(Boolean).join(" · ");
      el("open-route").href=`/routes/?benchmark=${encodeURIComponent(id)}`;
      const review=summary.cases.find(c=>c.id===id)?.review;
      el("rating").value=review?.rating || "needs_investigation";el("issue").value=review?.issue_type || "none";
      el("location").value=review?.road_or_crossing || "";el("note").value=review?.note || "";el("review-status").textContent="";
      if (review?.preferred_option) active=review.preferred_option-1;
      details();
    } catch (e) { el("flags").textContent=e.message; }
  }
  el("review").onsubmit=async event=>{
    event.preventDefault();if(!selected)return;
    try {
      const saved=await json("/api/routing-benchmark/review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({run_id:summary.run_id,case_id:selected.case.id,rating:el("rating").value,issue_type:el("issue").value,road_or_crossing:el("location").value,note:el("note").value,preferred_option:selected.result.routes?.length ? active+1 : null})});
      summary.cases.find(c=>c.id===selected.case.id).review=saved;list();el("review-status").textContent="Review saved locally.";
    } catch(e){el("review-status").textContent=e.message;}
  };
  el("filter").onchange=()=>{pageSize=20;list();};el("search").oninput=()=>{pageSize=20;list();};
  el("more").onclick=()=>{pageSize+=20;list();};
  try {
    summary=await json("/api/routing-benchmark");
    el("run").textContent=`${summary.run_id} · ${summary.state} · ${summary.processed_cases}/${summary.total_cases} processed · ${summary.model_version}`;
    el("overview").textContent=`${summary.visible_cases} journeys available; ${summary.reserved_holdout_cases} held out${summary.holdout_revealed ? " (released)" : " (reserved)"}. ${summary.holdout_revealed ? "Combined" : "Development"} outcomes: ${Object.entries(summary.counts).map(([k,v])=>`${v} ${outcome(k).toLowerCase()}`).join(", ")}. ${summary.review_count} flagged for review. Input consistency: ${summary.input_consistency}.`;
    list();
    if(summary.cases.length)await loadCase(summary.cases.find(c=>c.needs_review)?.id || summary.cases[0].id);
  }catch(e){el("run").textContent=e.message;}
})();
