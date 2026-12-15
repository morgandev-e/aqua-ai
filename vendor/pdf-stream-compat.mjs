// WebKit lacks ReadableStream async iteration in some releases.
// PDF.js uses it for text extraction and decompression in both realms.
if(typeof ReadableStream!=='undefined' && typeof ReadableStream.prototype[Symbol.asyncIterator]!=='function'){
 Object.defineProperty(ReadableStream.prototype,Symbol.asyncIterator,{
  configurable:true,writable:true,
  value:async function*(){
   const reader=this.getReader();let complete=false;
   try{while(true){const next=await reader.read();if(next.done){complete=true;return}yield next.value}}
   finally{try{if(!complete)await reader.cancel()}finally{reader.releaseLock()}}
  }
 });
}
