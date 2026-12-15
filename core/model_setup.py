"""Optional manual download of the benchmark weights. Never imported by Aqua."""
import hashlib,os,tempfile,urllib.request
from pathlib import Path
URL='https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-Q4_K_M.gguf'
SHA='2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d'
def verify(path):
    with open(path,'rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=SHA:raise ValueError('Unexpected weights. Refusing to load.')
if __name__=='__main__':
    dest=Path.home()/'.aqua-core'/'smol-q4.gguf'
    dest.parent.mkdir(mode=0o700,exist_ok=True)
    if not dest.exists():
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as f:
            path=Path(f.name)
        try:
            with urllib.request.urlopen(URL,timeout=60) as src,path.open('wb') as out:
                while chunk:=src.read(1024*256):
                    if out.tell()+len(chunk)>105454432:raise ValueError('Oversized file')
                    out.write(chunk)
            verify(path)
            os.replace(path,dest)
        finally:path.unlink(missing_ok=True)
    verify(dest)
    print('Verified',dest)
