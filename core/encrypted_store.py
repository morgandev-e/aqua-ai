"""Password-unlocked encrypted SQLite snapshots. SQLite never opens a disk DB here.
Single writer, authenticated atomic snapshots, no plaintext WAL/journal. Not SQLCipher.
"""
import os
import sqlite3
import tempfile
from pathlib import Path

MAGIC=b"AQUASYNC\x01"
LIMIT=64*1024*1024
class StorageError(RuntimeError):pass

class EncryptedDB:
    def __init__(self,path,password,legacy=None):
        # Optional dependency is required only for synced mode; never silently fall back.
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
            from cryptography.exceptions import InvalidTag
        except ImportError:raise StorageError("Encrypted sync requires cryptography; install requirements-sync.txt.") from None
        if not isinstance(password,str) or not 16<=len(password)<=1024:
            raise StorageError("Sync requires a strong passphrase of 16–1024 characters.")
        self.path=Path(path);self.failed=False;self.closed=False
        if self.path.is_symlink() or self.path.exists() and not self.path.is_file():raise StorageError("Unsafe encrypted database path.")
        self.lockfd=None;self.conn=None
        try:
            lockpath=self.path.with_suffix(self.path.suffix+".lock")
            self.lockfd=os.open(lockpath,os.O_CREAT|os.O_RDWR|getattr(os,"O_NOFOLLOW",0),0o600)
            if os.name=="nt":
                import msvcrt
                if os.fstat(self.lockfd).st_size==0:os.write(self.lockfd,b"0")
                os.lseek(self.lockfd,0,os.SEEK_SET);msvcrt.locking(self.lockfd,msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.lockfd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.conn=sqlite3.connect(":memory:",check_same_thread=False)
            if self.path.exists():
                if legacy is not None:raise StorageError("Encrypted database already exists; migration refused.")
                if self.path.stat().st_size>LIMIT+128:raise StorageError("Encrypted database exceeds size limit.")
                raw=self.path.read_bytes()
                if not raw.startswith(MAGIC) or len(raw)<len(MAGIC)+44:raise StorageError("Unknown or damaged encrypted database.")
                header=raw[:len(MAGIC)+16];salt=header[len(MAGIC):]
            else:
                raw=None;salt=os.urandom(16);header=MAGIC+salt
            self.header=header
            key=Scrypt(salt=salt,length=32,n=2**17,r=8,p=1).derive(password.encode("utf-8"))
            self.aead=AESGCM(key)
            if raw is not None:
                offset=len(header)
                try:plain=self.aead.decrypt(raw[offset:offset+12],raw[offset+12:],header)
                except InvalidTag:raise StorageError("Wrong password or damaged encrypted database; no changes made.") from None
                self.conn.deserialize(plain)
            elif legacy is not None:
                self._copy_legacy(Path(legacy))
            self.conn.execute("PRAGMA journal_mode=MEMORY")
            self.conn.execute("PRAGMA temp_store=MEMORY")
            self.conn.execute("PRAGMA secure_delete=ON")
            self.conn.execute("PRAGMA trusted_schema=OFF")
            if self.conn.execute("PRAGMA quick_check").fetchone()!=("ok",):raise StorageError("Database integrity check failed.")
            self.last=None
            if raw is not None:self.last=self._version()
            if legacy is not None:self.checkpoint()
        except BaseException:
            self.close()
            raise
    def _copy_legacy(self,path):
        if path.is_symlink() or not path.is_file() or path.stat().st_size>LIMIT:raise StorageError("Invalid legacy database.")
        if any(Path(str(path)+ext).exists() for ext in ("-wal","-shm","-journal")):
            raise StorageError("Stop the previous launcher and resolve SQLite journals before migrating.")
        # Read-only source; never edit or erase the original backup.
        src=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
        try:
            if src.execute("PRAGMA quick_check").fetchone()!=("ok",):raise StorageError("Legacy database integrity failed.")
            tables={r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"runs","device_sessions"}<=tables:raise StorageError("Not an Aqua sync database.")
            src.backup(self.conn)
            for table in ("runs","device_sessions"):
                if src.execute("SELECT COUNT(*) FROM "+table).fetchone()!=self.conn.execute("SELECT COUNT(*) FROM "+table).fetchone():raise StorageError("Migration count mismatch.")
        finally:src.close()
    def _version(self):
        return (self.conn.total_changes,self.conn.execute("PRAGMA schema_version").fetchone()[0])
    def _check(self):
        if self.closed or self.failed:raise StorageError("Encrypted storage unavailable; restart and inspect last saved checkpoint.")
    def execute(self,*args,**kw):
        self._check();return self.conn.execute(*args,**kw)
    def __enter__(self):
        self._check();self.conn.__enter__();return self
    def __exit__(self,kind,value,tb):
        result=self.conn.__exit__(kind,value,tb)
        if kind is None:self.checkpoint()
        return result
    def checkpoint(self):
        self._check()
        version=self._version()
        if self.last==version:return
        try:
            plain=self.conn.serialize()
            if len(plain)>LIMIT:raise StorageError("Encrypted workspace is full.")
            nonce=os.urandom(12)
            payload=self.header+nonce+self.aead.encrypt(nonce,plain,self.header)
            self._replace(payload)
            self.last=version
        except BaseException:
            self.failed=True
            raise
    def _replace(self,payload):
        fd,tmp=tempfile.mkstemp(prefix=".aqua-encrypted-",dir=self.path.parent)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(payload);f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
            if os.name!="nt":
                dirfd=os.open(self.path.parent,os.O_RDONLY|getattr(os,"O_DIRECTORY",0))
                try:os.fsync(dirfd)
                finally:os.close(dirfd)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    def close(self):
        if self.closed:return
        self.closed=True
        if self.conn is not None:self.conn.close();self.conn=None
        if self.lockfd is not None:os.close(self.lockfd);self.lockfd=None
        self.aead=None
