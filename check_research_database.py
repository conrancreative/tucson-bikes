"""Verify destination and write paths without retaining synthetic research rows."""
import json
import uuid
from pathlib import Path
from dotenv import load_dotenv
import research_database
import product_events
import product_feedback
import route_research

def main():
    load_dotenv(Path(__file__).resolve().parent / ".env")
    connection = research_database.connect()
    try:
        environment = research_database.environment()
        visitor, session, request_id = (str(uuid.uuid4()) for _ in range(3))
        request = route_research.identify({
            "request_id":request_id, "anonymous_visitor_id":visitor,
            "anonymous_session_id":session,
            "start":[-110.95,32.23], "finish":[-110.96,32.24]})
        route_research.begin(connection,request,{"version":"connection-check"},{},None,environment=environment)
        route_research.finish(connection,request_id,{"routes":[{"calculations":[]}],"model_version":"connection-check"},1,None)
        product_events.save_batch(connection,{"events":[{
            "event_id":str(uuid.uuid4()),"anonymous_visitor_id":visitor,
            "anonymous_session_id":session,"route_request_id":request_id,
            "event_name":"page_view","properties":{"page":"routes"}}]},environment=environment)
        payload = {"submission_id":str(uuid.uuid4()),"anonymous_visitor_id":visitor,
                   "anonymous_session_id":session,"route_request_id":request_id,
                   "selected_option":0,"category":"route","issue_code":"detour",
                   "impact":"workaround","ride_experience":"know_area","message":""}
        product_feedback.save(connection,payload,environment=environment)
        product_feedback.save(connection,payload,environment=environment)
        with connection.cursor() as cursor:
            cursor.execute("select count(*) from product_events where anonymous_visitor_id=%s and environment=%s",(visitor,environment))
            assert cursor.fetchone()[0] == 2, "Expected page-view and deduplicated feedback-success event."
            cursor.execute("select count(*) from product_feedback where route_request_id=%s",(request_id,))
            assert cursor.fetchone()[0] == 1
            cursor.execute("select environment from route_research_requests where request_id=%s",(request_id,))
            assert cursor.fetchone()[0] == environment
        print(json.dumps({"environment":environment,"route_write":"passed","event_write":"passed",
                          "feedback_write_and_retry":"passed","synthetic_records":"rolled back"}))
    finally:
        connection.rollback()
        connection.close()

if __name__ == "__main__":
    main()
