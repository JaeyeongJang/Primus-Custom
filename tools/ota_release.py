"""Sign the reviewed KD360X artifact, or verify it without a private key."""
import argparse
import hashlib
from pathlib import Path
import re
import struct
import sys

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature

ROOT = Path(__file__).resolve().parents[1]
TRUST = ROOT / 'firmware/ota/trusted.pub'
INDEX = ROOT / 'ota/kd360x.plm'
HEADER = struct.Struct('>16sII24s32s')
MAGIC = b'PL1-KD360X-S3-16'


def artifact(release):
    return ROOT / f'firmware/v0.{release}/Primus-Local-v0.{release}-KD360X-test.bin'


def header(release, data):
    if b'PRIVATE KEY-----\nM' in data:
        raise ValueError('Device-specific firmware cannot be published')
    build = data[48:80].rstrip(b'\0')
    if not (13 <= release <= 9999 and 1024 <= len(data) < 0x640000 and
            data[0] == 0xe9 and data[12:14] == b'\x09\x00' and data[3] >> 4 == 4 and
            data[23] == 1 and data[32:36] == bytes.fromhex('3254cdab') and
            hashlib.sha256(data[:-32]).digest() == data[-32:] and
            re.fullmatch(rb'\d{8}_\d+_\d+_T', build) and len(build) < 24 and
            b'NKBUILD:' + build + b'\x00' in data and
            f'PL-KD360X-0.{release}\x00'.encode() in data):
        raise ValueError('wrong image, model, version, or digest')
    return HEADER.pack(MAGIC, release, len(data), build, hashlib.sha256(data).digest())


def verify(blob, key):
    key.verify(blob[HEADER.size:], blob[:HEADER.size], ec.ECDSA(hashes.SHA256()))
    _, release, _, build, _ = HEADER.unpack_from(blob)
    if blob[:HEADER.size] != header(release, artifact(release).read_bytes()):
        raise ValueError('signed image mismatch')
    return release, int(build.split(b'_')[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sign', type=int, metavar='MINOR')
    parser.add_argument('--key', type=Path)
    args = parser.parse_args()
    public = serialization.load_pem_public_key(TRUST.read_bytes())
    if args.sign is not None:
        if not args.key or ROOT in args.key.resolve().parents:
            parser.error('use --key outside the repository')
        private = serialization.load_pem_private_key(args.key.read_bytes(), password=None)
        packet = header(args.sign, artifact(args.sign).read_bytes())
        signed = packet + private.sign(packet, ec.ECDSA(hashes.SHA256()))
        release, total = verify(signed, public)
        if INDEX.exists():
            old, previous = verify(INDEX.read_bytes(), public)
            if release <= old or total <= previous:
                parser.error('both minor version and build counter must increase')
        INDEX.parent.mkdir(exist_ok=True)
        temp = INDEX.with_suffix('.tmp')
        temp.write_bytes(signed)
        temp.replace(INDEX)
    release, total = verify(INDEX.read_bytes(), public)
    print(f'OK signed KD360X 0.{release}, build #{total}, {artifact(release).name}')


if __name__ == '__main__':
    try:
        main()
    except InvalidSignature:
        sys.exit('signature or key mismatch')
