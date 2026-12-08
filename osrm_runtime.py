"""Start the packaged native OSRM daemon, then the existing authenticated beta API."""
import os,platform,subprocess,time,urllib.request
from pathlib import Path

def main():
 root=Path(__file__).resolve().parent
 loader=Path('/opt/osrm-musl/lib')/('ld-musl-'+platform.machine()+'.so.1')
 process=subprocess.Popen([str(loader),'--library-path','/opt/osrm-musl/lib:/opt/osrm-musl/usr-lib','/opt/osrm-musl/osrm-routed',
     '--ip','127.0.0.1','--port','5000','--algorithm','mld','--threads','2',str(root/'bundle/osrm/network.osrm')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for _ in range(100):
   if process.poll() is not None:raise RuntimeError('Native routing process failed to start')
   try:
    urllib.request.urlopen('http://127.0.0.1:5000/nearest/v1/bike/-110.955,32.221',timeout=1).close();break
   except OSError:time.sleep(.1)
  else:raise RuntimeError('Native router readiness timed out')
  import beta_server
  beta_server.main()
 finally:
  process.terminate()
  try:process.wait(timeout=5)
  except subprocess.TimeoutExpired:process.kill();process.wait()
if __name__=='__main__':main()
