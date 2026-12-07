import os, json, re, hashlib, urllib.request, urllib.parse
from pathlib import Path

SCHEMA={'type':'object','required':['findings'],'properties':{'findings':{'type':'array','items':{'type':'object','required':['line','severity','title','description','suggestion'],'properties':{'line':{'type':'integer'},'severity':{'enum':['CRITICAL','HIGH','MEDIUM','LOW']},'title':{'type':'string'},'description':{'type':'string'},'suggestion':{'type':'string'}}}}}}

def request(url, token=None, data=None):
    headers={'Content-Type':'application/json'}
    if token: headers['PRIVATE-TOKEN']=token
    req=urllib.request.Request(url, headers=headers, data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r), r.headers

class GitLab:
    def __init__(self, project, iid, token):
        self.base=f'https://gitlab.com/api/v4/projects/{urllib.parse.quote(str(project),safe="")}/merge_requests/{int(iid)}'
        self.token=token
    def get(self, suffix=''):
        return request(self.base+suffix,self.token)[0]
    def pages(self,suffix):
        page=1
        while True:
            rows,h=request(self.base+suffix+f'?per_page=100&page={page}',self.token)
            yield from rows
            nxt=h.get('X-Next-Page')
            if not nxt and len(rows)<100: break
            page=int(nxt) if nxt else page+1
    def post(self,suffix,data):
        return request(self.base+suffix,self.token,data)[0]

def added_lines(diff):
    result={}; line=None
    for s in diff.splitlines():
        if s.startswith('@@'):
            m=re.match(r'@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@',s)
            line=int(m.group(1)) if m else None
        elif line is not None:
            if s.startswith('+'): result[line]=s[1:]; line+=1
            elif s.startswith(' '): line+=1
    return result

def review(diff, path, prompt):
    url=os.getenv('OLLAMA_URL','http://localhost:11434').rstrip('/')+'/api/chat'
    data={'model':os.getenv('OLLAMA_MODEL','qwen2.5-coder:7b'),'stream':False,'format':SCHEMA,'options':{'temperature':0,'num_ctx':16384},'messages':[{'role':'system','content':prompt},{'role':'user','content':json.dumps({'path':path,'diff':diff,'added_lines':added_lines(diff)})}]}
    response,_=request(url,data=data)
    return json.loads(response['message']['content'])['findings']

def validate(findings, lines):
    for f in findings:
        if not isinstance(f,dict) or type(f.get('line')) is not int or f['line'] not in lines: continue
        if f.get('severity') not in ('CRITICAL','HIGH','MEDIUM','LOW'): continue
        if not all(isinstance(f.get(k),str) and 0<len(f[k])<=3000 for k in ('title','description','suggestion')): continue
        if any(re.search(r'(?m)^\s*/|@|<!--', f[k]) for k in ('title','description','suggestion')): continue
        yield f

def run(gl, dry=True, reviewer=review):
    mr=gl.get(); refs=mr['diff_refs']; head=refs['head_sha']
    if mr['state']!='opened': raise RuntimeError('MR not open')
    prompt=(Path(__file__).resolve().parents[1]/'prompts/system.md').read_text()
    existing='\n'.join(n['body'] for d in gl.pages('/discussions') for n in d['notes']) if not dry else ''
    results=[]; skipped=[]
    for d in gl.pages('/diffs'):
        path=d['new_path']; diff=d.get('diff','')
        if d.get('deleted_file') or not path.endswith('.java'): continue
        if d.get('collapsed') or d.get('too_large') or not diff or len(diff)>24000 or re.search(r'(?i)(password|secret|api[_-]?key)\s*[:=]\s*[\"\']',diff):
            skipped.append(path); continue
        lines=added_lines(diff)
        if not lines: continue
        for f in validate(reviewer(diff,path,prompt),lines):
            marker='<!-- ai-review:'+hashlib.sha256(f'{head}:{path}:{f["line"]}:{f["title"]}'.encode()).hexdigest()+' -->'
            if marker in existing: continue
            body=f'**AI Review — {f["severity"]}**\n\n{f["title"]}\n\n{f["description"]}\n\nCorrection : {f["suggestion"]}\n\n{marker}'
            results.append({'path':path,**f}); existing+=marker
            if not dry:
                current=gl.get()
                if current['diff_refs']['head_sha']!=head or current['state']!='opened': raise RuntimeError('MR changed during review')
                gl.post('/discussions',{'body':body,'position':{'position_type':'text',**{k:refs[k] for k in ('base_sha','start_sha','head_sha')},'old_path':d['old_path'],'new_path':path,'new_line':f['line']}})
    report={'head':head,'findings':results,'skipped':skipped,'dry_run':dry}
    Path('review-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return report

if __name__=='__main__':
    run(GitLab(os.environ['TARGET_PROJECT_ID'],os.environ['TARGET_MR_IID'],os.environ['GITLAB_TOKEN']),os.getenv('PUBLISH','false').lower()!='true')
