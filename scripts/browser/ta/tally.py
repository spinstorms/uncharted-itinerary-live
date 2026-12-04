import json
p='./data/browser-rating-check.json'; F=json.load(open(p))
T=json.load(open('./data/tripadvisor.json'))['hotels']
ta=sorted(k for k,v in T.items() if str(v.get('source','')).startswith('browser'))
X={}
try: X=json.load(open('./data/browser-extra-sources.json'))
except Exception: pass
F['tally'].update({"hotels_with_new_second_source":len(ta),"tripadvisor_added":len(ta),"google_wrong_place_fixed":len(F.get('wrong_place',{})),"extra_sources_hotels":len(X)})
F['tripadvisor_added']=ta
json.dump(F,open(p,'w'),indent=1,ensure_ascii=False); print(F['tally'])
