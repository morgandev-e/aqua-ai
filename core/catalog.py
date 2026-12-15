"""Offline screening, independent of tool authorization."""
import csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def load(name):
    text=(ROOT/'catalog'/(name+'.js')).read_text()
    return json.loads(text.split(' = ',1)[1].rstrip().removesuffix(';'))

RECORDS=load('entries')
AGENCY=load('agency')
# Selection criteria for the small, single-owner Python + vanilla JS host.
SHORT={
'01-22':'Rules before inference, abstain when unclear','01-23':'Bounded dependency planning',
'R02-25':'Check literal excerpts against local sources','R02-21':'Prefer original catalog references',
'03-06':'Deterministic accessible markup checks','04-12':'Optional deeper diagnostics after syntax checks',
'05-24':'Reproducible syntax failures','06-05':'Python regression suite candidate','06-03':'Browser regression harness',
'K07-03':'Embedded retrieval candidate with no database service','08-02':'Existing browser PDF viewer path',
'08-37':'Independent numeric reconciliation','09-02':'Versioned report composition',
'10-07':'Validate contracts at boundaries','11-27':'Restrict input and destinations','12-30':'Recover interrupted work',
'Agents Orchestrator':'Dependency planning reference only','Code Reviewer':'Independent static review reference',
'Reality Checker':'Verification reference','Backend Architect':'Local service design reference'}
def screen():
    for r in RECORDS+AGENCY:
        k=r['id']
        title=r['name']
        mode=r.get('mode','Role only')
        fit=SHORT.get(k,SHORT.get(title))
        if fit: state='Shortlist'
        elif mode in ('Hosted','Local+network'): state,fit='Deferred','Requires network permission'
        elif mode=='Role only': state,fit='Reference','Requires task-specific acceptance tests and scoped runner'
        elif r['type']=='model': state,fit='Deferred','Specialized weights outside pilot model budget'
        elif r['type']=='agent': state,fit='Deferred','Separate runtime requires isolation trial'
        elif r['priority']=='P0' and r['difficulty']=='Low':state,fit='Consider','Low complexity offline option, requires dependency review'
        else:state,fit='Deferred','Compare against simpler baseline before adding dependencies'
        yield [k,title,r.get('department',r.get('division')),r.get('type','agency profile'),mode,state,fit,r.get('dependencies','No runtime granted'),r.get('purpose',r.get('description'))]

if __name__=='__main__':
    rows=list(screen())
    assert len(rows)==len({r[0] for r in rows})==635
    with (ROOT/'catalog'/'screen.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('ID Name Group Type Mode Decision Reason Requirements Scope'.split())
        for row in rows:writer.writerow(["'"+s if s.startswith(('=','+','-','@')) else s for s in row])
    print(len(rows),sum(r[5]=='Shortlist' for r in rows))
