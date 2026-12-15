"""Rebuild from Morgan's original archive. Never renumber sparse IDs."""
import csv,json,io,re,zipfile,collections
from pathlib import Path
here=Path(__file__).resolve().parent
# Order is the CSV order within each department, checked against the IDs below.
assignments={
'intelligence':'plan dependencies plan synthesis plan dependencies plan resources resources resources dependencies plan synthesis plan plan plan intent synthesis synthesis plan plan intent breakdown synthesis uncertainty',
'research':'web sources sources sources sources web compare sources academic academic academic ui sources web sources web citations citations web web validation compare validation compare citations sources validation validation web sources',
'design':'ux ux systems structure interaction access responsive motion interaction systems review access access access systems systems systems systems systems interaction interaction motion motion interaction structure access access responsive systems interaction',
'engineering':'build build build versions versions versions versions components components components frontend backend backend frontend frontend frontend components dependencies dependencies build build build contracts contracts contracts contracts data system contracts',
'debug':'diagnostics diagnostics diagnostics diagnostics diagnostics reproduce diagnostics performance performance performance performance performance performance diagnostics diagnostics cause diagnostics performance performance triage triage diagnostics diagnostics reproduce patch recovery',
'quality':'baseline baseline browser unit unit unit unit integration integration baseline evidence baseline baseline evidence baseline baseline access browser unit integration baseline baseline integration',
'knowledge':'catalog index index index index index index index index index index index index relations relations relations relations relations memory memory index catalog memory origin relations index retention correct catalog index index',
'documents':'pdf pdf pdf tables pdf pdf ocr ocr ocr intake intake intake tables tables image image intake tables tables tables clean stats tables clean intake math stats math math clean image image image intake pdf pdf tables math image intake clean clean clean tables stats',
'creation':'export reports slides charts charts web media media reports documents documents export slides slides charts charts charts charts web media media media media media graphics graphics graphics export',
'tools':'registry registry discovery discovery sandbox registry registry registry registry sandbox registry registry registry registry registry registry registry registry sandbox registry registry registry permissions registry',
'security':'sandbox sandbox sandbox sandbox permissions permissions permissions permissions permissions secrets secrets boundaries boundaries boundaries secrets secrets audit audit audit audit audit audit audit output output output approval approval',
'operations':'runs budget runs runs checkpoints health release events health health health health health health health health runs runs events events checkpoints checkpoints checkpoints release release release release benchmarks checkpoints budget checkpoints release health'
}
fields='id name type departmentName subdepartment purpose sources license hardware dependencies mode difficulty overlap priority'.split()
with zipfile.ZipFile(here/'source.zip') as z:
    index=z.read('Aqua-Department-Catalog-Index.md').decode()
    entries=[dict(zip(fields,row,strict=True)) for row in list(csv.reader(io.StringIO(z.read('Aqua-Candidates.csv').decode('utf-8-sig'))))[1:]]
    assert len({r['id'] for r in entries})==len(entries)==352
    assert collections.Counter(r['type'] for r in entries)==dict(role=61,agent=8,tool=207,framework=69,model=7)
    for i,(department,rooms) in enumerate(assignments.items(),1):
        prefix=f'{i:02}'
        filename,=[f for f in z.namelist() if f.startswith('Aqua-'+prefix+'-')]
        rows=[r for r in entries if r['departmentName'].startswith(prefix)]
        assert f'({filename}) | {len(rows)} |' in index
        md=z.read(filename).decode().splitlines()
        for r,room in zip(rows,rooms.split(),strict=True):
            line,=[l for l in md if re.match(r'^\|\s*'+r['id']+r'\s*\|',l)]
            assert all(value and value.lower() in line.lower() for key,value in r.items() if key!='departmentName'),r['id']
            r.update(room=department+'.'+room,department=department,status='Cataloged',authorizedTools=[])
            r['library']=dict(role='specialist',agent='specialist',tool='tool',model='model',framework='integration')[r['type']]
            r['review']=('Excluded by shortlist' if r['priority']=='Skip' else
                         'Instruction only · requires a scoped runner' if r['type']=='role' else
                         'Requires an approved destination' if r['mode']!='Offline' else
                         'Isolate and benchmark before use' if r['type']=='agent' else
                         'Verify weights, license and compute' if r['type']=='model' else
                         'Offline pilot candidate' if r['priority']=='P0' else 'Deferred pending a comparative test')
        print(department,len(rows))
(here/'entries.js').write_text("// Generated by catalog/build.py from source.zip\nconst AquaCatalog = "+json.dumps(entries,ensure_ascii=False,indent=1)+";\n")
