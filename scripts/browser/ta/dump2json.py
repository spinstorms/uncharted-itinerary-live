import json,subprocess,sys
f=subprocess.check_output('ls -t /tmp/claude-tool-results/*/*.txt | head -1',shell=True,text=True).strip()
t=''.join(x.get('text','') for x in json.load(open(f))); s=t[t.rfind('TASTART')+7:t.rfind('TAEND')]
try: S=json.loads(s)
except: S=json.loads(json.loads('"'+s+'"'))
json.dump(S,open(sys.argv[1],'w'))
for k,v in S.items(): print(k, v.get('r'), v.get('n'), (v.get('title') or '')[:60])
