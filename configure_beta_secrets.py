"""Upload only approved beta secrets through stdin; never print their values."""
import json,os,secrets,subprocess
from pathlib import Path
from dotenv import dotenv_values

ROOT=Path(__file__).resolve().parent

def main():
 path=ROOT/'.env';values=dotenv_values(path)
 for key in ('BETA_PASSWORD','RESEARCH_DATABASE_URL'):
  if not values.get(key):raise ValueError(f'Save {key} privately in .env first.')
 additions=[]
 for key in ('SESSION_SECRET','BACKEND_TOKEN'):
  if not values.get(key):
   values[key]=secrets.token_urlsafe(48);additions.append(f'{key}={values[key]}')
  if len(values[key])<32:raise ValueError(f'{key} must be at least 32 characters.')
 if additions:
  with path.open('a') as file:file.write('\n'+'\n'.join(additions)+'\n')
 path.chmod(0o600)
 payload={key:values[key] for key in ('BETA_PASSWORD','RESEARCH_DATABASE_URL','SESSION_SECRET','BACKEND_TOKEN')}
 env={**os.environ,'PATH':str(Path.home()/'.docker/bin')+':'+str(Path.home()/'.local/share/dev-tools/bin')+':'+os.environ['PATH'],'CI':'1'}
 subprocess.run([str(ROOT/'deploy/cloudflare/node_modules/.bin/wrangler'),'secret','bulk','--config',str(ROOT/'deploy/cloudflare/wrangler.jsonc')],input=json.dumps(payload),text=True,env=env,check=True)
 print('Beta secrets configured; no secret values displayed.')

if __name__=='__main__':main()
