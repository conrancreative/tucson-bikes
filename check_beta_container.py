"""Local-only Linux container smoke test; no deployment or retained test research."""
import json,os,secrets,subprocess,time,urllib.request,urllib.error
from pathlib import Path
from dotenv import dotenv_values

def main():
 root=Path(__file__).resolve().parent
 values=dotenv_values(root/'.env')
 env={**os.environ,'PATH':str(Path.home()/'.docker/bin')+os.pathsep+os.environ['PATH'],
      'RESEARCH_ENVIRONMENT':'beta','RESEARCH_DATABASE_URL':values['RESEARCH_DATABASE_URL'],
      'BACKEND_TOKEN':secrets.token_urlsafe(48)}
 container=subprocess.check_output(['docker','run','--detach','--platform','linux/amd64',
   '--memory','4g','--cpus','0.5','--publish','127.0.0.1:18080:8080','--env','RESEARCH_ENVIRONMENT',
   '--env','RESEARCH_DATABASE_URL','--env','BACKEND_TOKEN','tucson-bikes-beta:local'],env=env,text=True).strip()
 def get(path,headers):
  try:
   with urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:18080'+path,headers=headers),timeout=5) as response:return response.status
  except urllib.error.HTTPError as error:return error.code
 try:
  headers={'X-Backend-Token':env['BACKEND_TOKEN']};started=time.monotonic()
  for _ in range(120):
   try:
    if get('/health',headers)==200:break
   except OSError:pass
   state=subprocess.check_output(['docker','inspect','--format','{{.State.Status}}',container],env=env,text=True).strip()
   if state=='exited':
    logs=subprocess.check_output(['docker','logs',container],env=env,stderr=subprocess.STDOUT,text=True)
    raise RuntimeError(logs.replace(values['RESEARCH_DATABASE_URL'],'[redacted]'))
   time.sleep(.25)
  else:raise RuntimeError('Container did not become ready.')
  print(json.dumps({'http_readiness_seconds':round(time.monotonic()-started,2)}),flush=True)
  assert get('/routes/',{})==403
  assert get('/routes/',headers)==200
  assert get('/research/',headers)==403
  assert get('/research/',{**headers,'X-Research-Owner':'verified'})==200
  print('Backend and dashboard access checks passed.',flush=True)
  subprocess.run(['docker','exec',container,'python','check_research_database.py'],env=env,check=True,timeout=45)
  code="""import json,time,resource,uuid
from beta_server import PackagedRouter
r=PackagedRouter();started=time.monotonic()
x=r.plan({'request_id':str(uuid.uuid4()),'start':[-110.9135474,32.2658946],'finish':[-110.9656672,32.2266999]})
print(json.dumps({'example':'Hop Shop to Cafe Passe','options':len(x['routes']),'elapsed_seconds':round(time.monotonic()-started,2),'peak_rss_mib':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),'model':x['model_version']}))
started=time.monotonic();y=r.plan({'request_id':str(uuid.uuid4()),'start':[-110.9135474,32.2658946],'finish':[-110.9656672,32.2266999]})
assert x['request_id']!=y['request_id'] and x['feedback_token']!=y['feedback_token']
print(json.dumps({'repeat_search_seconds':round(time.monotonic()-started,3),'options':len(y['routes']),'request_isolation':'passed'}))
"""
  subprocess.run(['docker','exec',container,'python','-c',code],env=env,check=True,timeout=90)
 finally:
  subprocess.run(['docker','rm','--force',container],env=env,stdout=subprocess.DEVNULL,check=False)
  print('Removed the local test container.',flush=True)

if __name__=='__main__':main()
