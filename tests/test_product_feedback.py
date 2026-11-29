import json,os,time,unittest,uuid
from unittest.mock import patch
import product_feedback as feedback


def payload(**changes):
    return {'submission_id':str(uuid.uuid4()),'anonymous_session_id':str(uuid.uuid4()),'category':'route',
            'issue_code':'detour','impact':'workaround','ride_experience':'know_area',
            'message':'','share_trip':False,**changes}

class FeedbackValidationTests(unittest.TestCase):
    def test_routing_criterion_suggestion_allows_no_problem_and_requires_description(self):
        data=feedback.validate(payload(category='idea',issue_code='routing_criterion',
                                       impact='no_problem',message='Consider pavement quality in the score.'))
        self.assertEqual(data['issue_code'],'routing_criterion')
        with self.assertRaises(ValueError):
            feedback.validate(payload(category='idea',issue_code='routing_criterion',impact='no_problem'))

    def test_structured_submission_needs_no_freeform_comment(self):
        self.assertEqual(feedback.validate(payload())['rating'],'problem')
        for changes in ({'issue_code':'missing_place'},{'impact':'whatever'},{'ride_experience':''},
                        {'issue_code':'worked_well'},{'issue_code':[]},{'share_trip':'yes'}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):feedback.validate(payload(**changes))
        with self.assertRaises(ValueError):feedback.validate(payload(issue_code='other'))

    def test_contact_redaction_and_automatic_server_trip_evidence(self):
        data=feedback.validate(payload(message='Email rider@example.com or call (520) 555-0123',route_token='should-not-be-kept',selected_option=0,route_snapshot={'private':True}))
        self.assertNotIn('rider@example.com',data['message']);self.assertNotIn('555',data['message'])
        self.assertTrue(data['redaction_applied']);self.assertTrue(data['share_trip']);self.assertEqual(data['route_token'],'should-not-be-kept');self.assertNotIn('route_snapshot',data)

    def test_route_evidence_is_immutable_bounded_and_expiring(self):
        cache=feedback.RouteEvidenceCache(ttl=10,limit=1);result={'routes':[{'calculations':[{'factor':1.25}]}]}
        with patch('product_feedback.time.monotonic',return_value=100):token=cache.remember([1,2],[3,4],result)
        result['routes'][0]['calculations'][0]['factor']=99
        with patch('product_feedback.time.monotonic',return_value=105):self.assertEqual(cache.get(token)['result']['routes'][0]['calculations'][0]['factor'],1.25)
        with patch('product_feedback.time.monotonic',return_value=111),self.assertRaises(ValueError):cache.get(token)
        with patch('product_feedback.time.monotonic',return_value=105):cache.remember([0,0],[1,1],result)
        with self.assertRaises(ValueError):cache.get(token)

@unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Explicit local integration test; transaction rolled back')
class FeedbackDatabaseTests(unittest.TestCase):
    def setUp(self):
        import psycopg2
        from dotenv import load_dotenv
        from import_osm_network import verify_local
        load_dotenv('.env');self.con=psycopg2.connect(os.environ['DATABASE_URL'])
        with self.con.cursor() as c:verify_local(c)
    def tearDown(self):self.con.rollback();self.con.close()
    def test_saved_snapshot_consent_redaction_and_retry(self):
        p=payload(message='Contact rider@example.com')
        receipt=feedback.save(self.con,p);self.assertEqual(feedback.save(self.con,p)['feedback_id'],receipt['feedback_id'])
        with self.con.cursor() as c:
            c.execute('select route_snapshot,trip_sharing_consent,message,issue_code from product_feedback where feedback_id=%s',(receipt['feedback_id'],));snapshot,consent,message,issue=c.fetchone()
            self.assertIsNone(snapshot);self.assertFalse(consent);self.assertNotIn('@',message);self.assertEqual(issue,'detour')
        result={'routes':[{'calculations':[{'factor':1.25,'crossing_penalty_seconds':240}]}]}
        token=feedback.EVIDENCE.remember([-110.9,32.2],[-110.8,32.3],result,'test-graph')
        shared=feedback.save(self.con,payload(share_trip=True,route_token=token,selected_option=0))
        with self.con.cursor() as c:
            c.execute('select route_snapshot from product_feedback where feedback_id=%s',(shared['feedback_id'],));saved=c.fetchone()[0]
            self.assertEqual(saved['requested_start'],[-110.9,32.2]);self.assertEqual(saved['result']['routes'][0]['calculations'][0]['factor'],1.25)
        with self.assertRaises(ValueError):feedback.save(self.con,{**p,'message':'Different request'})
    def test_failed_route_snapshot_and_private_grants(self):
        token=feedback.EVIDENCE.remember([1,2],[3,4],{'routes':[],'error':'No route'})
        receipt=feedback.save(self.con,payload(share_trip=True,route_token=token,selected_option=None))
        self.assertTrue(receipt['trip_shared'])
        with self.con.cursor() as c:
            c.execute("select relrowsecurity from pg_class where oid='product_feedback'::regclass");self.assertTrue(c.fetchone()[0])
            c.execute("select count(*) from pg_class c cross join lateral aclexplode(c.relacl) a where c.oid='product_feedback'::regclass and a.grantee=0")
            self.assertEqual(c.fetchone()[0],0)
            c.execute("select rolname from pg_roles where rolname in ('anon','authenticated')")
            for (role,) in c.fetchall():
                c.execute("select has_table_privilege(%s,'product_feedback','SELECT,INSERT,UPDATE,DELETE')",(role,));self.assertFalse(c.fetchone()[0])

@unittest.skipUnless(os.getenv('RUN_LOCAL_FEEDBACK_DB_TESTS')=='1','Explicit local HTTP integration; test inserts rolled back')
class FeedbackHTTPTests(unittest.TestCase):
    def test_http_submission_and_failure_evidence_without_retained_test_rows(self):
        import threading,urllib.request,urllib.error
        from http.server import ThreadingHTTPServer
        from functools import partial
        from pathlib import Path
        import preview_server,psycopg2
        def rollback_save(con,data,environment="local"):
            with con.cursor() as c:c.execute('savepoint feedback_test')
            result=feedback.save(con,data,environment=environment)
            with con.cursor() as c:c.execute('rollback to savepoint feedback_test')
            return result
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(preview_server.PreviewHandler,directory=str(Path.cwd()/'web')))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def request(path,data,origin='http://localhost:8000'):
            req=urllib.request.Request(f'http://127.0.0.1:{server.server_port}'+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':origin})
            try:
                with urllib.request.urlopen(req) as response:return response.status,json.load(response)
            except urllib.error.HTTPError as error:return error.code,json.load(error)
        try:
            p=payload()
            with patch.object(preview_server,'save_product_feedback',rollback_save):
                code,body=request('/api/product-feedback',p);self.assertEqual(code,200);self.assertTrue(body['saved'])
            with psycopg2.connect(os.environ['DATABASE_URL']) as con:
                with con.cursor() as c:
                    c.execute('select count(*) from product_feedback where submission_id=%s',(p['submission_id'],));self.assertEqual(c.fetchone()[0],0)
            self.assertEqual(request('/api/product-feedback',p,'https://other.example')[0],400)
            self.assertEqual(request('/api/product-feedback',[])[0],400)
            # Exercise real input/study-area validation without retaining research fixtures.
            with patch.object(preview_server.route_research,'begin',return_value=None),patch.object(preview_server.route_research,'finish'):
                code,body=request('/api/plan-route',{'start':[0,0],'finish':[.1,.1]})
            self.assertEqual(code,400)
            self.assertEqual(feedback.EVIDENCE.get(body['feedback_token'])['requested_start'],[0,0])
        finally:server.shutdown();server.server_close();thread.join()
