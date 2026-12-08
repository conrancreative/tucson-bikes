"""Owner-only aggregate dashboard served by the loopback preview, never the beta gate."""
import os,uuid
from contextlib import closing
import psycopg2
import research_database

def summary(days=7,visitor_id=None):
 if type(days) is not int or not 1<=days<=90:raise ValueError('Choose 1–90 days.')
 if visitor_id is not None:
  try:visitor_id=str(uuid.UUID(visitor_id))
  except (ValueError,TypeError,AttributeError):raise ValueError('Choose a valid browser ID.') from None
 with closing(research_database.connect()) as connection:
  connection.set_session(readonly=True)
  with connection.cursor() as c:
   def rows(sql):
    sql=sql.replace('%s','%(days)s')
    if visitor_id:
     for table in ('product_events','product_feedback','route_research_requests'):
      sql=sql.replace('from '+table+' ', 'from (select * from '+table+' where anonymous_visitor_id=%(visitor)s) '+table+' ')
    c.execute(sql,{'days':days,'visitor':visitor_id});names=[x.name for x in c.description]
    return [dict(zip(names,row)) for row in c.fetchall()]
   totals=rows('''select count(*) as events,count(distinct anonymous_visitor_id) as browsers,
     count(distinct anonymous_session_id) as sessions,
     count(*) filter(where event_name='page_view' and properties->>'page'='methodology') as methodology_views
     from product_events where received_at>=now()-(%s*interval '1 day')''')[0]
   routes=rows('''select count(*) as requests,count(*) filter(where outcome='success') as successes,
     count(*) filter(where outcome='error') as failures,count(*) filter(where outcome='pending') as pending,
     percentile_cont(.5) within group(order by duration_ms) as median_ms,
     percentile_cont(.95) within group(order by duration_ms) as p95_ms
     from route_research_requests where requested_at>=now()-(%s*interval '1 day')''')[0]
   returning=rows('''select count(*) as browsers from (select anonymous_visitor_id from product_events
     where anonymous_visitor_id is not null and received_at>=now()-(%s*interval '1 day')
     group by anonymous_visitor_id having count(distinct anonymous_session_id)>1) x''')[0]
   events=rows('''select event_name,event_source,count(*) as events from product_events
     where received_at>=now()-(%s*interval '1 day') group by 1,2 order by 3 desc''')
   funnel=rows('''with recent as (select * from product_events where received_at>=now()-(%s*interval '1 day'))
     select 'Planner viewed' as stage,count(distinct anonymous_session_id) as sessions from recent where event_name='page_view' and properties->>'page'='routes'
     union all select 'Start selected',count(distinct anonymous_session_id) from recent where event_name='map_point_selected' and properties->>'point'='start'
     union all select 'Destination selected',count(distinct anonymous_session_id) from recent where event_name='map_point_selected' and properties->>'point'='destination'
     union all select 'Route requested',count(distinct anonymous_session_id) from recent where event_name='route_requested'
     union all select 'Results received',count(distinct anonymous_session_id) from recent where event_name='route_result' and properties->>'outcome'='success'
     union all select 'Feedback saved',count(distinct anonymous_session_id) from recent where event_name='feedback_submitted' and event_source='server' ''')
   choices=rows('''select option_index,count(*) as requests from
     (select distinct on(route_request_id) route_request_id,(properties->>'option_index')::integer as option_index
      from product_events where route_request_id is not null and event_name='route_option_selected'
      and received_at>=now()-(%s*interval '1 day') order by route_request_id,received_at desc) x group by 1 order by 1''')
   reactions=rows("""with latest as (
     select distinct on(route_request_id,anonymous_visitor_id,properties->>'option_index') route_request_id,
       properties->>'option_index' as option_index,properties->>'reaction' as reaction
     from product_events where event_name='route_reaction_submitted'
       order by route_request_id,anonymous_visitor_id,properties->>'option_index',session_sequence desc nulls last,received_at desc,event_id desc
     ) select l.option_index,l.reaction,r.model_snapshot->>'version' as model_version,count(*) as responses
     from latest l join route_research_requests r on r.request_id=l.route_request_id
     where r.requested_at>=now()-(%s*interval '1 day') group by 1,2,3 order by 1,2""")
   preferences=rows("""with latest as (
     select distinct on(route_request_id,anonymous_visitor_id) route_request_id,
       (properties->>'option_index')::integer as option_index,properties->>'reason' as reason
     from product_events where event_name='route_preference_submitted'
       order by route_request_id,anonymous_visitor_id,session_sequence desc nulls last,received_at desc,event_id desc
     ) select l.option_index,l.reason,r.model_snapshot->>'version' as model_version,count(*) as requests
     from latest l join route_research_requests r on r.request_id=l.route_request_id
     where r.requested_at>=now()-(%s*interval '1 day') group by 1,2,3 order by 1,2,3""")
   preference_count=sum(row['requests'] for row in preferences)
   preference_metrics={'confirmed_requests':preference_count,
     'recommendation_chosen_percent':round(100*sum(row['requests'] for row in preferences if row['option_index']==0)/preference_count,1) if preference_count else None,
     'no_choice_requests':max(0,routes['successes']-preference_count)}
   feedback=rows('''select category,issue_code,impact,review_status,count(*) as submissions,
     count(distinct anonymous_visitor_id) as browsers from product_feedback
     where created_at>=now()-(%s*interval '1 day') group by 1,2,3,4 order by 5 desc''')
   models=rows('''select model_snapshot->>'version' as model_version,count(*) as requests,
     count(*) filter(where outcome='error') as failures from route_research_requests
     where requested_at>=now()-(%s*interval '1 day') group by 1 order by 2 desc''')
   c.execute('''with activity as (
     select anonymous_visitor_id as visitor_id,received_at as at,
       case when event_name='route_option_selected' then 1 else 0 end as selections,
       case when event_name='score_opened' then 1 else 0 end as score_views,
       0 as trips,0 as submissions from product_events
       where received_at>=now()-(%s*interval '1 day')
     union all select anonymous_visitor_id,requested_at,0,0,1,0 from route_research_requests
       where requested_at>=now()-(%s*interval '1 day')
     union all select anonymous_visitor_id,created_at,0,0,0,1 from product_feedback
       where created_at>=now()-(%s*interval '1 day'))
     select visitor_id::text as visitor_id,sum(trips) as trips,sum(submissions) as submissions,
       sum(selections) as selections,sum(score_views) as score_views,
       count(distinct (at at time zone 'America/Phoenix')::date) as active_days,
       max(at)::text as last_active
     from activity where visitor_id is not null group by visitor_id
     order by trips desc,submissions desc,last_active desc limit 20''',(days,days,days))
   names=[x.name for x in c.description];testers=[dict(zip(names,row)) for row in c.fetchall()]
   recent_feedback=rows('''select feedback_id::text,anonymous_visitor_id::text as visitor_id,
      created_at::text,category,issue_code,impact,message,expected_outcome,review_status,
      route_request_id::text from product_feedback where created_at>=now()-(%s*interval '1 day')
      order by created_at desc limit 30''')
   recent_trips=rows('''select request_id::text,anonymous_visitor_id::text as visitor_id,
      requested_at::text,outcome,error_code,result_snapshot->'performance' as performance,model_snapshot->>'version' as model_version,
      (select jsonb_agg(jsonb_build_object('miles',r->'miles','riding_minutes',r->'riding_minutes',
         'score',r->'score_breakdown'->'total_minutes','via',r->'via'))
       from jsonb_array_elements(coalesce(result_snapshot->'routes','[]'::jsonb)) r) as options
      from route_research_requests where requested_at>=now()-(%s*interval '1 day')
      order by requested_at desc limit 30''')
   return {'days':days,'environment':research_database.environment(),'totals':totals,'routes':routes,'returning_browsers':returning['browsers'],
           'selected_visitor':visitor_id,'testers':testers,'recent_feedback':recent_feedback,'recent_trips':recent_trips,
           'reactions':reactions,'events':events,'funnel':funnel,'choices':choices,'preferences':preferences,'preference_metrics':preference_metrics,'feedback':feedback,'models':models,
           'note':'Browser IDs identify browser storage, not verified people. Active days use Arizona time. Selections are inspection clicks. Preferences are stated choices, not proof of completed rides. Times use server receipt; client occurrence/sequence are available in raw events.'}
