#!/usr/bin/env python3
import argparse,json,sys,os
from datetime import datetime,timedelta
from pathlib import Path
C=Path(os.getenv('LEASE_COORDINATOR_CACHE',Path.home()/'.lease_coordinator.json'))
W=1
def L():
 if C.exists():
  try:return json.loads(C.read_text())
  except:pass
 return{'leases':{}}
def main():
 p=argparse.ArgumentParser()
 p.add_argument('--auto-renew',action='store_true')
 p.add_argument('--json',action='store_true')
 a=p.parse_args()
 d=L();n=datetime.now();R=[];O=[]
 for l,ls in d.get('leases',{}).items():
  e=datetime.fromisoformat(ls['expires_at'].replace('Z','+00:00'));s=(e-n).total_seconds()
  if ls.get('revoked'):st='revoked'
  elif s<0:st='expired'
  else:st='expiring'if s<=W*3600 else'active'
  o={'lease_id':l,'state':st,'expires_in_seconds':int(max(0,s)),'integration_id':ls.get('integration_id')}
  if a.auto_renew and st=='expiring' and not ls.get('revoked'):
   t=ls.get('ttl_hours',24);ls['expires_at']=(n+timedelta(hours=t)).isoformat();R.append(l);o['renewed']=True
  else:o['renewed']=False
  O.append(o)
 if a.auto_renew and R:C.write_text(json.dumps(d,indent=2))
 if a.json:print(json.dumps({'leases':O,'renewed':R},indent=2))
 else:
  print(f"Total leases: {len(O)}")
  for o in O:
   if o['renewed']:print(f" {o['lease_id'][:8]}... {o['state']:8} {o['expires_in_seconds']:6}s {o['integration_id']} (RENEWED)")
   else:print(f" {o['lease_id'][:8]}... {o['state']:8} {o['expires_in_seconds']:6}s {o['integration_id']}")
  if R:print(f"Auto-renewed: {len(R)} leases")
if __name__=='__main__':main()
