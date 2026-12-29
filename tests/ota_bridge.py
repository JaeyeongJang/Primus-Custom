"""Loopback-only OTA rehearsal. No real signing key, BIN, network or flash."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
import ota_release as ota
from primus_version import (parse_release, release_name, channel_name, artifact_name,
                            CURRENT_LIST, LEGACY_LIST, BASE_URL)

work = root/'build/bridge'
work.mkdir(parents=True,exist_ok=True)
builds = {23:16, 24:17, 10000:18, 10001:19}


def build(n):
    return f'20261229_{n}_{n-9}_T'


def fixture(release, counter=None):
    # Inert single zero-filled test segment, no program or executable code.
    # Feed the real length, descriptor, checksum and digest parsers on PC.
    raw = bytearray(2*1024*1024)
    raw[:4] = b'\xe9\x01\0\x40'
    raw[12] = 9
    raw[23] = 1
    struct.pack_into('<I',raw,28,len(raw)-48)
    raw[32:36] = bytes.fromhex('3254cdab')
    label = build(counter or builds[release]).encode()
    raw[48:48+len(label)] = label
    tags = b'NKBUILD:'+label+b'\0PL-KD360X-'+release_name(release).encode()+b'\0'
    tags += (BASE_URL+channel_name(release)).encode()+b'\0'
    raw[128:128+len(tags)] = tags
    ck = 0xef
    for n in raw[32:128+len(tags)]:
        ck ^= n
    raw[-1] = ck
    return bytes(raw)+hashlib.sha256(raw).digest()


@contextmanager
def reject(*exceptions):
    try:
        yield
    except exceptions or (ValueError,):
        return
    raise AssertionError('unexpected acceptance')


class Sample:
    def __init__(self, data):
        self.read_bytes = lambda: data


def feeds():
    for value in ('0.024','1.00','1.-1','10000.0','1.10000','0.12','1.0.0','24/1','0x18','-1'):
        with reject(ValueError):
            parse_release(value)
    assert parse_release('24')==parse_release('0.24')==24
    assert parse_release('1.0')>parse_release('0.9999')
    assert parse_release('1.10')>parse_release('1.9')
    assert ota.artifact('1.0').relative_to(root).as_posix()=='firmware/v1.0/Primus-Local-v1.0-KD360X-test.bin'
    images = {code:fixture(code) for code in builds}
    ephemeral = ec.generate_private_key(ec.SECP256R1())
    pub = ephemeral.public_key()
    with tempfile.TemporaryDirectory(dir=work) as temp:
        a,b = Path(temp)/'legacy.test',Path(temp)/'v2.test'
        with patch.multiple(ota, INDEX=a, MODERN=b,artifact=lambda code: Sample(images[code])):
            def sign(code):
                ota.sign_release(code,ephemeral,pub)
            sign(23)
            assert ota.verify_feeds(pub)==[(23,16)]
            assert ota.build_seed(23,pub)=='15 20261229 6\n'
            assert ota.build_seed(24,pub)=='16 20261229 7\n'
            with reject(ValueError):
                sign(10000)
            with reject(ValueError):
                ota.header(10000,images[10000],ota.MAGIC)
            with reject(ValueError):
                ota.header(23,images[23],ota.MAGIC_V2)
            sign(24)
            pinned=a.read_bytes()
            assert ota.verify_feeds(pub)==[(24,17),(24,17)]
            assert ota.build_seed('1.0',pub)=='17 20261229 8\n'
            old_image=images[10000]
            images[10000]=fixture(10000,17)
            with reject(ValueError):
                sign(10000)
            images[10000]=old_image
            sign(10000)
            next_version=b.read_bytes()
            assert ota.verify_feeds(pub)==[(24,17),(10000,18)]
            assert ota.build_seed('1.1',pub)=='18 20261229 9\n'
            with reject(ValueError):
                sign(24)
            with reject(ValueError):
                ota.verify(next_version,pub,ota.MAGIC)
            with reject(InvalidSignature):
                ota.verify(next_version,ec.generate_private_key(ec.SECP256R1()).public_key())
            for pos in (0,16,30,79,80,len(next_version)-1):
                corrupted=bytearray(next_version)
                corrupted[pos]^=1
                with reject(InvalidSignature):
                    ota.verify(bytes(corrupted),pub)
            sign(10001)
            assert ota.verify_feeds(pub)==[(24,17),(10001,19)]
            assert a.read_bytes()==pinned
            assert ota.verify(pinned,pub,ota.MAGIC)==(24,17)
            print('PASS signed, isolated test feeds 0.23 → 0.24 → 1.0 → 1.1, legacy pinned, no downgrade or mismatched signature')
            return images, {24:pinned,10000:next_version,10001:b.read_bytes()}


def launch(current, scenario, env, fds=()):
    client=work/release_name(current)/'host/client'
    folder=client.parent
    flags={k:v for k,v in os.environ.items() if not k.startswith('PL_')}
    run=subprocess.run([client],cwd=folder,env={**flags,**env},pass_fds=fds,
                       stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=35)
    (folder/(scenario+'.log')).write_bytes(run.stdout)
    if run.returncode or b'PASS ' not in run.stdout:
        raise RuntimeError(run.stdout.decode(errors='replace')[-1600:])
    print(release_name(current),run.stdout.decode(errors='replace').splitlines()[-1],flush=True)


def updates(images, packets):
    previous=None
    for current,want in [(23,24),(24,10000),(10000,10001)]:
        saved=work/('sample-'+str(current))
        launch(current,'store',{'PL_WEB':'1','PL_SAVE':str(saved),**({'PL_RESTORE':str(previous)} if previous else {})})
        previous=saved
        with tempfile.TemporaryFile() as data, tempfile.TemporaryFile() as receipt:
            data.write(images[want]);data.flush()
            receipt.write(packets[want]);receipt.flush()
            for scenario in ('ok','corrupt','digest','cut','build','noack','interrupted'):
                env=dict(PL_SCENARIO=scenario,PL_IMAGE='/proc/self/fd/'+str(data.fileno()),
                         PL_HEADER_PATH='/proc/self/fd/'+str(receipt.fileno()),
                         PL_CURRENT_BUILD=build(builds[current]),PL_EXPECT_VERSION=release_name(want),
                         PL_EXPECT_FEED=BASE_URL+channel_name(current),
                         PL_EXPECT_URL=BASE_URL+'firmware/v'+release_name(want)+'/'+artifact_name(want))
                launch(current,scenario,env,(data.fileno(),receipt.fileno()))


if __name__=='__main__':
    samples,packets=feeds()
    if '--feeds-only' not in sys.argv:
        if '--prepared' not in sys.argv:
            for current in ('0.23','0.24','1.0'):
                subprocess.run(['bash','tests/lcd/compat_client.sh',current],cwd=root,check=True)
        updates(samples,packets)
