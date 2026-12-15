"""Exercise transaction and failure behavior only in a disposable test origin."""
import sys
from pathlib import Path
__file__=str(Path(__file__).with_name('browser.py'))
sys.argv.insert(1,'map')
exec(Path(__file__).read_text().split("if run=='regression'")[0])
p=page_for(1280,768,'#lab/files')
p.wait_for_selector('[aria-label=Project] option',state='attached')
result=p.evaluate("""async()=>{
 const fails=async work=>{try{await work();return false}catch{return true}};
 const file=new File(['fixture'], 'sample.txt');
 const saved=await Promise.all([ProjectFiles.add('A',file),ProjectFiles.add('A',file),ProjectFiles.add('B',file)]);
 const [a,b,c]=saved;
 const oversize=await fails(()=>ProjectFiles.add('B',new File([new Uint8Array(ProjectFiles.LIMIT+1)],'large.txt')));
 const wrong=await fails(()=>ProjectFiles.read({...a,project:'B'}));
 const wrongDelete=await ProjectFiles.remove({...a,project:'B'});
 const count=(await ProjectFiles.list()).length;
 const db=await new Promise((resolve,reject)=>{
   const req=indexedDB.open('aqua-project-files',1);
   req.onsuccess=()=>resolve(req.result);
   req.onerror=()=>reject(req.error);
 });
 await new Promise((resolve,reject)=>{
   const tx=db.transaction('bytes','readwrite');
   tx.objectStore('bytes').put(new Blob(['corrupt']),a.id);
   tx.oncomplete=resolve;
   tx.onabort=()=>reject(tx.error);
 });
 db.close();
 const detected=await fails(()=>ProjectFiles.read(a));
 return {versions:[a.version,b.version].sort(),other:c.version,count,wrong,wrongDelete:!!wrongDelete,oversize,detected,
 intact:await (await ProjectFiles.read(c)).text()==='fixture'};
}""")
assert result==dict(versions=[1,2],other=1,count=3,wrong=True,wrongDelete=False,oversize=True,detected=True,intact=True), result
print('Concurrent versions, project mismatch, oversize rejection, corrupt bytes and unaffected second copy passed.')
done()
