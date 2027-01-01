import json,os,sys,time
from datetime import date,timedelta
sys.path.insert(0,'scripts')
from price_keepup import Feed,mondays
C=json.load(open('scripts/zz_cand.json'));F=Feed(os.environ['NUITEE_API_KEY'],time.time()+2400)
ids=sorted({i for v in C.values() for i in v['cand']+[v['old']] if i});W=mondays(date.today());P={}
for w in W[2::6]:
    for d,n in((2,2),(4,3)):
        left=[i for i in ids if str(w) not in P.get(i,{})]
        for i,p in F.ask(left,w+timedelta(d),n).items(): P.setdefault(i,{})[str(w)]=p
    print(w,sum(str(w) in v for v in P.values()),'of',len(ids),F.asked,F.failed,flush=True)
json.dump(P,open('feed.json','w'))
