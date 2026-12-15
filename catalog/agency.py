"""Read the pinned MIT-licensed upstream archive as data. No extraction or execution.
Developer rebuild only, requires PyYAML and the upstream ZIP as argument.
"""
import sys,zipfile,re,yaml,json,collections
from pathlib import Path
from urllib.parse import quote
from hashlib import sha256
root = Path(__file__).resolve().parent
revision='dca2ec4dfad654e7e0b355786aa79566ecdeb7d1'
with zipfile.ZipFile(sys.argv[1]) as source:
    assert source.comment.decode()==revision
    prefix=source.namelist()[0]
    divisions=json.loads(source.read(prefix+'divisions.json'))['divisions']
    license_text=source.read(prefix+'LICENSE')
    assert license_text.startswith(b'MIT License')
    (root/'AGENCY-LICENSE.txt').write_bytes(license_text)
    rows=[]
    for f in sorted(source.namelist()):
        path=f.removeprefix(prefix)
        group=path.split('/')[0]
        if group not in divisions or not path.endswith('.md'):continue
        doc=source.read(f)
        _,front,body=doc.decode().split('---',2)
        data=yaml.safe_load(front)
        # No execution instructions, tools, body text or scripts enter the app.
        character=re.search(r'^- \*\*Personality\*\*:\s*([^\n]{1,200})$',body,re.M)
        headings=re.findall(r'^## (.+)$',body,re.M)
        sections=[label for key,label in [('workflow|process','Workflow'),('deliverable|output','Deliverables'),('success|metrics','Success criteria'),('communication','Communication'),('quality','Quality checks')]
                  if any(re.search(key,h,re.I) for h in headings)]
        link='https://github.com/msitarzewski/agency-agents/blob/'+revision+'/'+quote(path)
        description=data['description']
        if data['name'] in ('Penetration Tester','Blockchain Security Auditor'):
            description='Security review profile. Listed for identification only.'
            link='https://github.com/msitarzewski/agency-agents'
            character=None
            data['vibe']=''
        rows.append(dict(id=path[:-3],name=data['name'],description=description,
            character=character[1] if character else '',summary=data.get('vibe',''),sections=sections,
            division=divisions[group]['label'],url=link,sha256=sha256(doc).hexdigest()))
assert len(set(v['name'] for v in rows))==len(rows)==283
assert len(set(v['division'] for v in rows))==len(divisions)==18
(root/'agency.js').write_text('// Reference profiles only. Copyright (c) 2025 AgentLand Contributors. See AGENCY-LICENSE.txt\nconst AgencyProfiles = '+json.dumps(rows,ensure_ascii=False,indent=1)+';\n')
print(collections.Counter(r['division'] for r in rows))
