# python3 make_batch2.py START END [tab] -> browser_batch actions for queue.json items START..END-1 (2 per call)
import json,sys,urllib.parse
import os
Q=json.load(open(os.environ.get("SO_QUEUE","scripts/browser/ta/queue.json"))); tab=sys.argv[3] if len(sys.argv)>3 else "tab-3"
acts=[]
for j,i in enumerate(range(int(sys.argv[1]),int(sys.argv[2]))):
    id,nm,q,mode=Q[i]
    acts+=[{"name":"computer","input":{"tabId":tab,"action":"wait","duration":10}},{"name":"computer","input":{"tabId":tab,"action":"wait","duration":8 if j else 4}},
           {"name":"navigate","input":{"tabId":tab,"url":"https://www.google.com/search?hl=en&q="+urllib.parse.quote_plus(q)}},
           {"name":"javascript_tool","input":{"tabId":tab,"action":"javascript_exec","text":"eval(localStorage.getItem('soStep'))(%s,%s,%s)"%(json.dumps(id),json.dumps(nm),json.dumps(mode))}}]
print(json.dumps(acts))
