"""Check a running Aqua private HTTPS listener without exposing credentials."""
import argparse,ssl,socket,http.client,re
from device_serve import private_ipv4

def check(bind,host,port,cafile=None):
    bind=private_ipv4(bind)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}",host) or host.endswith("."):raise ValueError("Invalid certificate hostname.")
    if not 1<=port<=65535:raise ValueError("Invalid port.")
    context=ssl.create_default_context(cafile=cafile)
    addresses={a[4][0] for a in socket.getaddrinfo(host,port,socket.AF_INET,socket.SOCK_STREAM)}
    if addresses!={bind}:raise ValueError("Host DNS must resolve only to the selected private IPv4 address on this computer.")
    with socket.create_connection((bind,port),timeout=5) as tcp:
        with context.wrap_socket(tcp,server_hostname=host) as sock:
            sock.sendall(f"GET / HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n".encode("ascii"))
            response=http.client.HTTPResponse(sock);response.begin()
            if response.status!=200:raise ValueError("HTTPS listener did not return the Aqua page.")
            body=response.read(500000)
            if b'data-remote="1"' not in body:raise ValueError("Listener did not return the paired Aqua app.")
            return dict(tls=sock.version(),sync=b'data-sync="1"' in body,url=f"https://{host}:{port}/")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bind",required=True);p.add_argument("--host",required=True);p.add_argument("--port",type=int,default=3743);p.add_argument("--ca",help="Optional trusted CA PEM (public certificate only).")
    a=p.parse_args()
    try:r=check(a.bind,a.host,a.port,a.ca)
    except (ValueError,OSError,http.client.HTTPException) as e:p.exit(1,"Preflight failed: "+str(e)+"\n")
    print("Host DNS, TLS chain, hostname and Aqua page verified:",r["url"],r["tls"])
    print("Encrypted shared sync:", "enabled" if r["sync"] else "not enabled")
    print("Next: open this exact URL on each physical Safari device. Its DNS and trust may differ. Never bypass certificate warnings.")
if __name__=="__main__":main()
