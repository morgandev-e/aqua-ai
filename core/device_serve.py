"""Opt-in private-network HTTPS pilot. No desktop data, model access or public hosting."""
import argparse
import getpass
from encrypted_store import EncryptedDB, StorageError
import hashlib
import os
from pathlib import Path
from http.cookies import SimpleCookie, CookieError
import ipaddress
import json
import mimetypes
import re
import secrets
import ssl
import threading
import time
from http.server import ThreadingHTTPServer
from serve import Handler, ASSETS
from runtime import Runtime, Store
from skills import plan
from capabilities import CONTRACTS

NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","127.0.0.0/8")))
SAFE_KINDS = frozenset(("math","logic","knowledge","finance","graph","map","table","document","statement","portfolio_risk","dcf_valuation","financial_forecast","peer_comparison","leveraged_buyout","merger_analysis","bond_valuation","options_pricing","monte_carlo","normal_risk","forward_valuation","swap_valuation","correlated_mc","efficient_frontier","portfolio_attribution","portfolio_stress","gbm_simulation","ratio_optimizer","portfolio_backtest","capm_analysis","risk_parity","walk_forward","backtest_bootstrap","multi_factor","bond_portfolio","drawdown_recovery","cost_optimizer","robust_covariance","threshold_rebalance","regime_diagnostics","strategy_compare","release_check","capabilities","manifest"))
MODES = ("Surge","Deep","Aqua")

def private_ipv4(value):
    addr=ipaddress.ip_address(value)
    if not any(addr in n for n in NETWORKS): raise ValueError("Use an explicit private IPv4 address.")
    return str(addr)

class Sessions:
    def __init__(self,clock=time.monotonic):
        self.clock=clock
        self.lock=threading.RLock()
        self.codes={}
        self.sessions={}
        self.failures=[]
        self.closed=False
    def prune(self):
        now=self.clock()
        self.codes={k:v for k,v in self.codes.items() if v>now}
        for token,(expiry,rt) in list(self.sessions.items()):
            if expiry<=now:
                del self.sessions[token]
                self.close_runtime(rt)
    @staticmethod
    def close_runtime(rt):
        with rt.lock:
            for key in list(rt.active):
                rt.cancel(key)
        # The coordinator commits its cancellation before the SQLite handle closes.
        while True:
            with rt.lock:
                if not rt.active: break
            time.sleep(.01)
        rt.pool.shutdown(wait=True,cancel_futures=True)
        rt.store.db.close()
    def issue(self):
        with self.lock:
            self.prune()
            if self.closed: raise ValueError("Launcher closed.")
            if len(self.codes)>=4: raise ValueError("Too many pending codes.")
            code=secrets.token_urlsafe(18)
            self.codes[code]=self.clock()+300
            return code
    def pair(self,code):
        with self.lock:
            self.prune()
            now=self.clock()
            self.failures=[t for t in self.failures if t>now-60]
            if self.closed or len(self.failures)>=12: return None
            if not isinstance(code,str) or code not in self.codes or len(self.sessions)>=4:
                self.failures.append(now)
                return None
            del self.codes[code]
            token=secrets.token_urlsafe(32)
            self.sessions[token]=(now+7200,Runtime(Store(":memory:")))
            return token
    def revoke(self):
        with self.lock:
            sessions,self.sessions=self.sessions,{}
            self.codes.clear()
            for _,rt in sessions.values(): self.close_runtime(rt)

COOKIE="__Host-AquaSync"
def cookie_token(raw):
    try:token=SimpleCookie(raw)[COOKIE].value
    except (CookieError,KeyError):return None
    return token if re.fullmatch(r"[A-Za-z0-9_-]{43}",token) else None

def session_tag(token):
    # Domain-separated, non-authorizing page binding; never expose the cookie
    # or the database's credential digest.
    return hashlib.sha256(b"Aqua page binding v1\0"+token.encode()).hexdigest()[:32]

class SharedSessions(Sessions):
    """Explicit single-owner shared workspace. Persist only token digests, not raw credentials."""
    def __init__(self,path,host,password,clock=time.time,legacy=None):
        super().__init__(clock)
        db=EncryptedDB(path,password,legacy=legacy)
        try:
            self.rt=Runtime(Store(":memory:",db=db))
            self.host=host
            with self.rt.store.db:
                self.rt.store.db.execute("CREATE TABLE IF NOT EXISTS device_sessions (digest TEXT PRIMARY KEY, expiry REAL, host TEXT)")
        except BaseException:
            if hasattr(self,"rt"):self.rt.pool.shutdown()
            db.close();raise
    def prune(self):
        now=self.clock()
        self.codes={k:v for k,v in self.codes.items() if v>now}
        with self.rt.lock,self.rt.store.db:
            self.rt.store.db.execute("DELETE FROM device_sessions WHERE expiry<=?",(now,))
    def pair(self,code,raw=""):
        with self.lock:
            self.prune();now=self.clock()
            self.failures=[t for t in self.failures if t>now-60]
            if self.closed or len(self.failures)>=12:return None
            previous=cookie_token(raw)
            with self.rt.lock,self.rt.store.db:
                current=self.authenticate(raw)
                count=self.rt.store.db.execute("SELECT COUNT(*) FROM device_sessions").fetchone()[0]
                if not isinstance(code,str) or code not in self.codes or (count>=4 and not current):
                    self.failures.append(now);return None
                del self.codes[code];token=secrets.token_urlsafe(32)
                if current:
                    self.rt.store.db.execute("DELETE FROM device_sessions WHERE digest=?",(hashlib.sha256(previous.encode()).hexdigest(),))
                self.rt.store.db.execute("INSERT INTO device_sessions VALUES (?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),now+7200,self.host))
                return token
    def authenticate(self,raw):
        token=cookie_token(raw)
        if not token:return False
        with self.rt.lock:
            row=self.rt.store.db.execute("SELECT 1 FROM device_sessions WHERE digest=? AND expiry>? AND host=?",(hashlib.sha256(token.encode()).hexdigest(),self.clock(),self.host)).fetchone()
        return bool(row)
    def logout(self,raw):
        token=cookie_token(raw)
        if not token:raise ValueError("Invalid session.")
        with self.rt.lock,self.rt.store.db:
            self.rt.store.db.execute("DELETE FROM device_sessions WHERE digest=?",(hashlib.sha256(token.encode()).hexdigest(),))
    def revoke(self):
        with self.lock,self.rt.lock,self.rt.store.db:
            self.codes.clear();self.rt.store.db.execute("DELETE FROM device_sessions")
    def close(self):
        with self.lock:
            self.closed=True;self.codes.clear();self.close_runtime(self.rt)

class DeviceHandler(Handler):
    def reply(self,status,data=b"",mime="application/json"):
        # Reuse all base security headers; inject cookies before end_headers.
        return super().reply(status,data,mime)
    def end_headers(self):
        if getattr(self,"session_cookie",None): self.send_header("Set-Cookie",self.session_cookie)
        super().end_headers()

    def do_GET(self):
        if not self.allowed(): return self.reply(403)
        file=ASSETS.get("/index.html" if self.path=="/" else self.path)
        if not file or file.resolve()!=file or not file.is_file(): return self.reply(404)
        data=file.read_bytes()
        if file.name=="index.html":
            marker=b'<html data-local="1" data-remote="1" '
            if isinstance(self.server.sessions,SharedSessions):marker+=b'data-sync="1" '
            data=data.replace(b"<html ",marker)
        self.reply(200,data,mimetypes.guess_type(file.name)[0] or "application/octet-stream")
    def do_POST(self):
        try:self._post()
        except (StorageError,OSError):
            try:self.reply(503)
            except OSError:pass
    def _post(self):
        if not self.allowed() or self.headers.get("Origin")!="https://"+self.server.host or self.path not in ("/pair","/core"):
            return self.reply(403)
        if self.headers.get("Content-Type")!="application/json" or self.headers.get("Transfer-Encoding"):
            return self.reply(400)
        try:
            n=int(self.headers["Content-Length"])
            if not 0<n<=40000: raise ValueError
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict): raise ValueError
        except (ValueError,TypeError,RecursionError): return self.reply(400)
        sessions=self.server.sessions
        if self.path=="/pair":
            token=sessions.pair(data.get("code"),self.headers.get("Cookie","")) if isinstance(sessions,SharedSessions) else sessions.pair(data.get("code"))
            if not token: return self.reply(403)
            if isinstance(sessions,SharedSessions):
                self.session_cookie=f"{COOKIE}={token}; Max-Age=7200; Path=/; Secure; HttpOnly; SameSite=Strict"
                return self.reply(200,json.dumps(dict(paired=True,expiresIn=7200,sessionTag=session_tag(token))).encode())
            return self.reply(200,json.dumps({"token":token,"expiresIn":7200}).encode())
        # Hold session lock while accessing runtime so revocation/expiry cannot close it underneath a request.
        with sessions.lock:
            if sessions.closed:return self.reply(403)
            sessions.prune()
            if isinstance(sessions,SharedSessions):
                raw=self.headers.get("Cookie","")
                if not sessions.authenticate(raw):return self.reply(403)
                tag=session_tag(cookie_token(raw))
                supplied=self.headers.get("X-Aqua-Session")
                # A freshly loaded page may bootstrap only via authenticated
                # health. All other operations require a matching page binding.
                if supplied is None and data.get("op")=="health":
                    return self.reply(200,json.dumps(dict(sessions.rt.health(),sessionTag=tag)).encode())
                if not supplied or not re.fullmatch(r"[0-9a-f]{32}",supplied) or not secrets.compare_digest(supplied,tag):
                    return self.reply(403)
                if data.get("op")=="logout":
                    sessions.logout(raw)
                    # Do not emit a late Set-Cookie deletion that could wipe a
                    # newer pairing in another tab. The revoked cookie is inert.
                    return self.reply(200,b'{"signedOut":true}')
                if data.get("temporary") is True:return self.reply(400)
                session=(None,sessions.rt)
            else:
                auth=self.headers.get("Authorization","")
                session=sessions.sessions.get(auth.removeprefix("Bearer ")) if auth.startswith("Bearer ") else None

            if not session: return self.reply(403)
            try:
                result=dispatch(session[1],data)
                if isinstance(sessions,SharedSessions) and data.get("op")=="health":
                    result=dict(result,sessionTag=tag)
                payload=json.dumps(result).encode()
            except (ValueError,KeyError,TypeError,RecursionError,OverflowError): return self.reply(400)
        self.reply(200,payload)

def dispatch(rt,data):
    op=data["op"]
    if op in ("preview","start"):
        request,mode=data["request"],data["mode"]
        if mode not in MODES or not isinstance(request,str) or not 0<len(request.strip())<=8000: raise ValueError
        kind,_,tasks=plan(request.strip(),mode)
        if kind not in SAFE_KINDS or any(CONTRACTS[s]["effect"]!="local" for s in tasks):
            if op=="preview": return {"blocked":"This device pilot permits only local, non-model tasks.","destination":""}
            raise ValueError
        if data.get("ticket") or data.get("approveNetwork") or data.get("approveModel"): raise ValueError
        if op=="preview": return rt.preview(request,mode,False)
        return rt.start(request,mode,temporary=data.get("temporary") is True)
    if op=="health": return rt.health()
    if op=="list": return rt.snapshot()
    key=data.get("id")
    if not isinstance(key,str) or not re.fullmatch("[0-9a-f]{32}",key): raise ValueError
    if op=="get": return rt.snapshot(key)
    if op in ("cancel","delete"):
        with rt.lock:
            rt.store.get(key)
            return rt.cancel(key) if op=="cancel" else rt.remove(key)
    raise ValueError

class DeviceServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,bind,port,host,cert,key,sync_path=None,sync_password=None,legacy=None):
        bind=private_ipv4(bind)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}",host) or host.endswith("."): raise ValueError("Invalid certificate hostname.")
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version=ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert,key)
        super().__init__((bind,port),DeviceHandler)
        self.host=host+":"+str(self.server_port)
        try:self.sessions=SharedSessions(sync_path,self.host,sync_password,legacy=legacy) if sync_path is not None else Sessions()
        except BaseException:super().server_close();raise
        self.socket=context.wrap_socket(self.socket,server_side=True,do_handshake_on_connect=False)
        self.slots=threading.BoundedSemaphore(12)
    def get_request(self):
        sock,addr=super().get_request()
        sock.settimeout(8)
        return sock,addr
    def process_request(self,request,client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try: super().process_request(request,client_address)
        except BaseException:
            self.slots.release()
            raise
    def process_request_thread(self,request,client_address):
        try: super().process_request_thread(request,client_address)
        finally: self.slots.release()
    def handle_error(self,request,client_address):
        # TLS failures and disconnects are normal; do not log credentials or request bodies.
        pass
    def service_actions(self):
        try:
            with self.sessions.lock: self.sessions.prune()
        except (StorageError,OSError):pass
    def server_close(self):
        super().server_close()
        with self.sessions.lock:
            if isinstance(self.sessions,SharedSessions):self.sessions.close()
            else:
                self.sessions.closed=True
                self.sessions.revoke()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("bind","host","cert","key"): p.add_argument("--"+name,required=True)
    p.add_argument("--port",type=int,default=3743)
    p.add_argument("--migrate-sync",action="store_true",help="Copy the stopped legacy plaintext sync database to a new encrypted file; original remains as backup.")
    p.add_argument("--sync",action="store_true",help="Explicitly share saved runs with all paired owner devices, in a separate local database.")
    args=p.parse_args()
    os.umask(0o077)
    path=None;password=None;legacy=None
    if args.migrate_sync and not args.sync:p.error("--migrate-sync requires --sync.")
    if args.sync:
        folder=Path.home()/".aqua-device-sync"
        folder.mkdir(mode=0o700,exist_ok=True)
        if folder.is_symlink() or not folder.is_dir():p.error("Unsafe sync directory.")
        if os.name!="nt":folder.chmod(0o700)
        path=folder/"runs.aqdb"
        old=folder/"runs.db"
        if args.migrate_sync:
            if path.exists() or not old.is_file():p.error("Migration requires legacy runs.db and no runs.aqdb.")
            legacy=old
        elif old.exists() and not path.exists():p.error("Legacy plaintext exists. Stop old launcher and use --sync --migrate-sync.")
        if path.is_symlink() or (path.exists() and not path.is_file()):p.error("Unsafe sync database.")
        if path.exists() and os.name!="nt":path.chmod(0o600)
        password=getpass.getpass("Sync database passphrase (16+ characters): ")
        if not path.exists() and password!=getpass.getpass("Confirm new passphrase: "):p.error("Passphrases do not match.")
        print("Shared workspace enabled: all paired owner devices can view and delete saved runs. Temporary jobs disabled. No desktop history is shared.")
    try:http=DeviceServer(args.bind,args.port,args.host,args.cert,args.key,path,password,legacy)
    except (StorageError,OSError):p.error("Encrypted sync could not open; check passphrase, file integrity, lock and dependency. No plaintext fallback.")
    password=None
    if legacy is not None:print("Migrated to encrypted workspace. Original plaintext runs.db remains; verify and remove/archive it securely yourself.")
    worker=threading.Thread(target=http.serve_forever,daemon=True);worker.start()
    try:
        print("Open https://"+http.host+"/ with a trusted certificate. Private Wi-Fi only.",flush=True)
        print("Single-use pairing code (5 min): "+http.sessions.issue(),flush=True)
        print("Commands: pair | revoke | quit",flush=True)
        while True:
            command=input("> ").strip()
            if command=="quit": break
            if command=="revoke": http.sessions.revoke(); print("All pairings revoked.")
            if command=="pair":
                try: print("Single-use pairing code: "+http.sessions.issue())
                except ValueError as e: print(e)
    except (KeyboardInterrupt,EOFError): pass
    finally: http.shutdown();http.server_close();worker.join()

if __name__=="__main__": main()
