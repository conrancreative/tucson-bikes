"""180 days of detailed research; preserve identifier-free daily aggregates.

Defaults to dry-run. --apply aggregates and removes expired details in one transaction.
Uses the explicitly configured local or approved beta research database.
"""
import argparse,json,os
from pathlib import Path
import psycopg2
from dotenv import load_dotenv
import research_database

ROLLUPS=[
("events",'''select (received_at at time zone 'America/Phoenix')::date,environment,
 jsonb_build_object('event_name',event_name,'event_source',event_source,'event_version',event_version,
 'viewport_class',viewport_class,'input_type',input_type),
 jsonb_build_object('events',count(*),'daily_browsers',count(distinct anonymous_visitor_id),'daily_sessions',count(distinct anonymous_session_id))
 from product_events where received_at<%s group by 1,2,3'''),
("routes",'''select (requested_at at time zone 'America/Phoenix')::date,environment,
 jsonb_build_object('model_version',model_snapshot->>'version','outcome',outcome,'error_code',error_code),
 jsonb_build_object('requests',count(*),'daily_browsers',count(distinct anonymous_visitor_id),
 'duration_samples',count(duration_ms),'duration_sum_ms',coalesce(sum(duration_ms),0),
 'daily_median_ms',percentile_cont(.5) within group(order by duration_ms),
 'daily_p95_ms',percentile_cont(.95) within group(order by duration_ms))
 from route_research_requests where requested_at<%s group by 1,2,3'''),
("feedback",'''select (f.created_at at time zone 'America/Phoenix')::date,coalesce(r.environment,'local'),
 jsonb_build_object('category',category,'issue_code',issue_code,'impact',impact,'ride_experience',ride_experience,
 'review_status',review_status,'model_version',f.route_snapshot->'result'->>'model_version'),
 jsonb_build_object('submissions',count(*),'daily_browsers',count(distinct f.anonymous_visitor_id))
 from product_feedback f left join route_research_requests r on r.request_id=f.route_request_id
 where f.created_at<%s group by 1,2,3'''),
("route_options",'''select (r.requested_at at time zone 'America/Phoenix')::date,environment,
 jsonb_build_object('model_version',model_snapshot->>'version','option_index',o.ordinality-1),
 jsonb_build_object('options',count(*),'distance_miles_sum',sum((o.option->>'miles')::numeric),
 'riding_minutes_sum',sum((o.option->>'riding_minutes')::numeric),
 'cost_minutes_sum',sum((o.option->'score_breakdown'->>'total_minutes')::numeric))
 from route_research_requests r cross join lateral jsonb_array_elements(r.result_snapshot->'routes') with ordinality o(option,ordinality)
 where r.requested_at<%s and outcome='success' group by 1,2,3''')]

def run(connection,apply=False):
 with connection.cursor() as c:
  c.execute("select (((current_timestamp at time zone 'America/Phoenix')::date-interval '180 days') at time zone 'America/Phoenix')")
  cutoff=c.fetchone()[0]
  if apply:
   c.execute("select pg_advisory_xact_lock(hashtext('tucson-bikes-research-retention'))")
   c.execute('lock table product_events,product_feedback,route_research_requests in share row exclusive mode')
  counts={}
  for table,column in [('product_events','received_at'),('product_feedback','created_at'),('route_research_requests','requested_at')]:
   c.execute(f'select count(*) from {table} where {column}<%s',(cutoff,));counts[table]=c.fetchone()[0]
  report={'mode':'apply' if apply else 'dry-run','cutoff':cutoff.isoformat(),'timezone':'America/Phoenix','expired_details':counts,'aggregate_rows':0}
  if not apply:return report
  for dataset,select in ROLLUPS:
   # Conflicts deliberately abort: restored/backdated raw data needs reconciliation,
   # not a silent overwrite or double-count of previously anonymized history.
   c.execute('insert into research_retention_daily(dataset,day,environment,dimensions,metrics) select %s,x.* from ('+select+') x',(dataset,cutoff))
   report['aggregate_rows']+=c.rowcount
  c.execute('delete from product_feedback where created_at<%s',(cutoff,))
  c.execute('delete from product_events where received_at<%s',(cutoff,))
  # Preserve recent feedback answers, but remove evidence pointing to an expired trip.
  c.execute('''update product_feedback f set route_request_id=null,route_snapshot=null,
   selected_option=null,trip_sharing_consent=false from route_research_requests r
   where f.route_request_id=r.request_id and r.requested_at<%s''',(cutoff,))
  report['recent_feedback_evidence_removed']=c.rowcount
  c.execute('''update product_events e set route_request_id=null from route_research_requests r
   where e.route_request_id=r.request_id and r.requested_at<%s''',(cutoff,))
  c.execute('delete from route_research_requests where requested_at<%s',(cutoff,))
  return report

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
 load_dotenv(Path(__file__).resolve().parent/'.env')
 with research_database.connect() as connection:
  connection.set_session(readonly=not args.apply)
  report=run(connection,args.apply)
 print(json.dumps(report,indent=2))

if __name__=='__main__':main()
