import json,sys,re,unicodedata,datetime
f=sys.argv[1]
S=json.load(open(f))
FORCE=set(sys.argv[2].split(',')) if len(sys.argv)>2 else set()
GG=json.load(open('./data/google-ratings.json'))['hotels']
todo={h['id']:h for h in json.load(open('scripts/browser/ta/ta-todo.json'))}
W='./data/tripadvisor.json'; T=json.load(open(W))
STOP={'hotel','resort','resorts','luxury','collection','boutique','villas','suites','lodge','the','and','spa','by','a','de','la','le'}
def toks(x): x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower(); return [w for w in re.split(r'[^a-z0-9]+',x) if len(w)>3 and w not in STOP]
added=[];skipped=[]
for k,v in S.items():
    if v.get('none') or not v.get('r') or not v.get('n') or v['n']<20: skipped.append((k,'no rating')); continue
    nm=v.get('nm') or re.sub(r'\s*\(.*?\)|\s+Gold Experience|,? a Virtuoso Preview Property','',todo.get(k,{}).get('name',k).split(' - ')[0].split(' | ')[0]); tk=toks(nm)
    slug=v['url'].lower()
    hit=sum(1 for w in tk if w in slug or w in v.get('title','').lower())
    ok = (tk and hit/len(tk)>=0.5) or k in FORCE
    g=(GG.get(k) or {}).get('reviewCount') or 0
    if g>3000 and g/v['n']>30: skipped.append((k,'TA count looks partial')); continue
    if not ok: skipped.append((k,'name mismatch: '+v.get('title','')[:60])); continue
    m=re.search(r'-d(\d+)-',v['url']); 
    cur=T['hotels'].get(k)
    if cur and (cur.get('reviewCount') or 0)>=20 and cur.get('source')!='browser': continue
    T['hotels'][k]={'locationId':int(m.group(1)) if m else None,'name':v.get('title','').split(' - ')[0][:90],'rating':v['r'],'reviewCount':v['n'],'ranking':None,'awards':[],'url':v['url'],'status':'OPEN','fetched':v.get('checked') or datetime.date.today().isoformat(),'source':'browser (Tripadvisor listing via Google result)'}
    T['unmatched'].pop(k,None); added.append(k)
T['hotels']=dict(sorted(T['hotels'].items()))
json.dump(T,open(W,'w'),ensure_ascii=False,indent=1)
print('added',len(added),added); print('skipped',skipped)
