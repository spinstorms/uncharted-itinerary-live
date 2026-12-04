import json,sys,urllib.parse
todo=json.load(open(sys.argv[3] if len(sys.argv)>3 else 'scripts/browser/ta/ta-todo.json'))
acts=[]
for j,i in enumerate(range(int(sys.argv[1]),int(sys.argv[2]))):
    h=todo[i]; import re as _r; nm=_r.sub(r'\s*\(.*?\)|\s+Gold Experience|,? a Virtuoso Preview Property','',h['name'].split(' - ')[0].split(' | ')[0]).strip(); nm=(nm.split(',')[0] if len(nm)>30 else nm); nm=' '.join(nm.split()[:6]); q=f"{nm} {h['loc'] or h['country']} tripadvisor"
    acts+=[{"name":"computer","input":{"tabId":"tab-3","action":"wait","duration":10}},{"name":"computer","input":{"tabId":"tab-3","action":"wait","duration":10 if j else 6}}]
    acts+=[{"name":"navigate","input":{"tabId":"tab-3","url":"https://www.google.com/search?hl=en&q="+urllib.parse.quote_plus(q)}},{"name":"javascript_tool","input":{"tabId":"tab-3","action":"javascript_exec","text":"eval(localStorage.getItem('soTAfn'))(%s,%s)"%(json.dumps(h['id']),json.dumps(nm))}}]
print(json.dumps(acts))
