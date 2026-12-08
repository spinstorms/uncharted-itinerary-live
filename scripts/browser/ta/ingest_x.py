# python3 scripts/browser/ta/ingest_x.py rows.json  -> merges soXc() rows into data/browser-extra-sources.json
# rows: [id, src, score, scale, reviews, byline, url, nameMatch]
import json,sys,datetime
rows=json.load(open(sys.argv[1]))
W='data/browser-extra-sources.json'; D=json.load(open(W))
NAMES={'booking':'Booking.com','expedia':'Expedia','hotels.com':'Hotels.com','telegraph':'The Telegraph','forbes':'Forbes Travel Guide','travelandleisure':'Travel + Leisure','holidaycheck':'HolidayCheck','trip.com':'Trip.com'}
CRITIC={'telegraph','forbes','travelandleisure','cntraveller'}
day=datetime.date.today().isoformat(); added=[]; skipped=[]
for id,src,score,scale,n,by,url,nm in rows:
    if (nm or 0)<0.5: skipped.append((id,src,'name')); continue
    name=NAMES.get(src) or ('Condé Nast Traveller' if 'cntraveller' in url else 'Condé Nast Traveler')
    if src in ('booking','expedia','hotels.com','holidaycheck','trip.com') and score is None: skipped.append((id,src,'no score')); continue
    note=None
    if isinstance(score,str): note=score; score=None
    r={'source':name,'score':score,'scale':scale,'reviews':n,'url':url,'checked':day}
    if by: r['byline']=by
    if note: r['note']=note
    if src in CRITIC: r['type']='critic'
    cur=D.setdefault(id,[])
    if any(x['source']==name for x in cur): continue
    cur.append(r); added.append((id,name,score,n,by))
json.dump(dict(sorted(D.items())),open(W,'w'),ensure_ascii=False,indent=1)
print('added',len(added)); [print(' ',a) for a in added]; print('skipped',skipped)
