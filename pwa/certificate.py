"""Issue one local EC server certificate for a reserved LAN IP. Requires OpenSSL 1.1.1+."""
import argparse
import ipaddress
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def issue(address, folder):
    ip = ipaddress.IPv4Address(address)
    if not any(ip in ipaddress.ip_network(v) for v in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('Use a private IPv4 address')
    if Path(__file__).resolve().parents[1] in (folder.resolve(),*folder.resolve().parents):
        raise ValueError('Keep TLS keys outside the project')
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    def run(*args):
        subprocess.run(['openssl',*args],cwd=folder,check=True,stdin=subprocess.DEVNULL)
    with TemporaryDirectory(dir=folder) as directory:
        ca = str(Path(directory).resolve()/'issuer.key')
        csr = str(Path(directory).resolve()/'server.csr')
        extensions = Path(directory).resolve()/'ext'
        extensions.write_text('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n'
                              f'extendedKeyUsage=serverAuth\nsubjectAltName=IP:{ip}\n',encoding='ascii')
        run('ecparam','-name','prime256v1','-genkey','-noout','-out',ca)
        run('req','-x509','-key',ca,'-sha256','-days','3650','-subj',f'/CN=Primus Local issuer {ip}',
            '-addext','basicConstraints=critical,CA:TRUE,pathlen:0','-addext','keyUsage=critical,keyCertSign,cRLSign',
            '-out','trust.crt')
        run('ecparam','-name','prime256v1','-genkey','-noout','-out','server.key')
        os.chmod(folder/'server.key',0o600)
        run('req','-new','-key','server.key','-subj',f'/CN={ip}','-out',csr)
        run('x509','-req','-in',csr,'-CA','trust.crt','-CAkey',ca,'-set_serial','0x'+os.urandom(16).hex(),
            '-days','365','-sha256','-extfile',str(extensions),'-out','server.pem')
        run('verify','-CAfile','trust.crt','-purpose','sslserver','-verify_ip',str(ip),'server.pem')
        run('x509','-in','trust.crt','-noout','-fingerprint','-sha256')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ip')
    parser.add_argument('new_directory',type=Path)
    args=parser.parse_args()
    issue(args.ip,args.new_directory.resolve())
