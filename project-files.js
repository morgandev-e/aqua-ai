'use strict';
// Local, user-initiated storage. No file content is rendered, executed or sent.
const ProjectFiles=(()=>{
  const LIMIT=10*1024*1024;
  function connect(){
    return new Promise((resolve,reject)=>{
      const request=indexedDB.open('aqua-project-files',1);
      request.onupgradeneeded=()=>{
        const db=request.result;
        db.createObjectStore('metadata',{keyPath:'id'}).createIndex('project','project');
        db.createObjectStore('bytes');
        db.createObjectStore('versions');
      };
      request.onerror=()=>reject(request.error);
      request.onsuccess=()=>resolve(request.result);
    });
  }
  async function transaction(write,run){
    const db=await connect();
    try{
      return await new Promise((resolve,reject)=>{
        const tx=db.transaction(['metadata','bytes','versions'],write?'readwrite':'readonly');
        let result;
        tx.oncomplete=()=>resolve(result);
        tx.onabort=()=>reject(tx.error||Error('Transaction aborted'));
        run(tx.objectStore('metadata'),tx.objectStore('bytes'),tx.objectStore('versions'),v=>{result=v});
      });
    }finally{db.close()}
  }
  async function checksum(blob){
    const hash=await crypto.subtle.digest('SHA-256',await blob.arrayBuffer());
    return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('');
  }
  async function add(project,file){
    project=project.trim();
    if(!project||project.length>64||file.size>LIMIT)throw Error('Invalid file or project');
    const record={id:crypto.randomUUID(),project,name:file.name,size:file.size,sha256:await checksum(file),created:Date.now()};
    return transaction(true,(meta,bytes,versions,finish)=>{
      const key=[project,record.name];
      versions.get(key).onsuccess=event=>{
        record.version=1+(event.target.result||0);
        versions.put(record.version,key);
        meta.add(record);
        bytes.add(file.slice(0,file.size,'application/octet-stream'),record.id);
        finish(record);
      };
    });
  }
  function list(){
    return transaction(false,(meta,bytes,v,finish)=>{
      meta.getAll().onsuccess=e=>finish(e.target.result.sort((a,b)=>b.created-a.created||b.version-a.version));
    });
  }
  async function read(record){
    const blob=await transaction(false,(meta,bytes,v,finish)=>{
      meta.get(record.id).onsuccess=e=>{
        const stored=e.target.result;
        if(stored?.project===record.project&&stored.sha256===record.sha256)
          bytes.get(record.id).onsuccess=b=>finish(b.target.result);
      };
    });
    if(!blob||blob.size!==record.size||await checksum(blob)!==record.sha256)throw Error('Verification failed');
    return blob;
  }
  function remove(record){
    return transaction(true,(meta,bytes,versions,finish)=>{
      meta.get(record.id).onsuccess=e=>{
        if(e.target.result?.project!==record.project)return;
        const item=e.target.result;
        meta.delete(record.id);
        meta.index('project').getAll(item.project).onsuccess=rows=>{
          if(!rows.target.result.some(r=>r.name===item.name)) versions.delete([item.project,item.name]);
        };
        bytes.delete(record.id);
        finish(true);
      };
    });
  }
  return {add,list,read,remove,LIMIT};
})();
