"""Sign a reviewed KD360X artifact, or verify both channels without a private key."""
import argparse
import hashlib
from pathlib import Path
import re
import struct
import sys

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.exceptions import InvalidSignature
from primus_version import (ROOT, BRIDGE, BASE_URL, LEGACY_LIST, CURRENT_LIST,
                            artifact_name, channel_name, parse_release, release_name)

TRUST = ROOT / 'firmware/ota/trusted.pub'
INDEX = ROOT / LEGACY_LIST
MODERN = ROOT / CURRENT_LIST
HEADER = struct.Struct('>16sII24s32s')
MAGIC = b'PL1-KD360X-S3-16'
MAGIC_V2 = b'PL2-KD360X-S3-16'


def artifact(release):
    return ROOT / 'firmware' / ('v'+release_name(release)) / artifact_name(release)


def channel_check(release, magic):
    release = parse_release(release)
    if (magic == MAGIC and release <= BRIDGE) or (magic == MAGIC_V2 and release >= BRIDGE):
        return
    raise ValueError('release does not belong to this channel')


def header(release, data, magic=None):
    release = parse_release(release)
    if magic is None:
        magic = MAGIC if release < BRIDGE else MAGIC_V2
    channel_check(release, magic)
    if b'PRIVATE KEY-----\nM' in data:
        raise ValueError('Device-specific firmware cannot be published')
    build = data[48:80].rstrip(b'\0')
    if not (1024 <= len(data) < 0x640000 and
            data[0] == 0xe9 and data[12:14] == b'\x09\x00' and data[3] >> 4 == 4 and
            data[23] == 1 and data[32:36] == bytes.fromhex('3254cdab') and
            hashlib.sha256(data[:-32]).digest() == data[-32:] and
            re.fullmatch(rb'[0-9]{8}_[0-9]{1,10}_[0-9]+_T', build) and len(build) < 24 and
            0 < int(build.split(b'_')[1]) <= 0x7fffffff and
            b'NKBUILD:' + build + b'\x00' in data and
            f'PL-KD360X-{release_name(release)}\x00'.encode() in data and
            (BASE_URL+channel_name(release)).encode() in data):
        raise ValueError('wrong image, model, version, channel or digest')
    return HEADER.pack(magic, release, len(data), build, hashlib.sha256(data).digest())


def verify(blob, key, expected=None):
    if not HEADER.size < len(blob) <= HEADER.size+72:
        raise ValueError('invalid manifest length')
    key.verify(blob[HEADER.size:], blob[:HEADER.size], ec.ECDSA(hashes.SHA256()))
    magic, release, _, build, _ = HEADER.unpack_from(blob)
    if expected is not None and magic != expected:
        raise ValueError('wrong update channel')
    channel_check(release, magic)
    if blob[:HEADER.size] != header(release, artifact(release).read_bytes(), magic):
        raise ValueError('signed image mismatch')
    return release, int(build.split(b'_')[1])


def verify_feeds(public):
    old = verify(INDEX.read_bytes(), public, MAGIC)
    if old[0] < BRIDGE and not MODERN.exists():
        return [old]
    if old[0] != BRIDGE or not MODERN.exists():
        raise ValueError('both signed 0.24 bridge feeds are required')
    new = verify(MODERN.read_bytes(), public, MAGIC_V2)
    if new != old and (new[0] <= old[0] or new[1] <= old[1]):
        raise ValueError('non-increasing bridge release or build')
    return [old, new]


def build_seed(release, public):
    """Seed the existing packaging script from the last verified publication."""
    code = parse_release(release)
    feeds = verify_feeds(public)
    latest, counter = feeds[-1]
    if code < latest:
        raise ValueError('use the archived source for an older release')
    path = MODERN if len(feeds) > 1 else INDEX
    descriptor = HEADER.unpack_from(path.read_bytes())[3].rstrip(b'\0').decode('ascii')
    date, _, daily, _ = descriptor.split('_')
    # The vendor tool increments total and daily on the next build. A
    # rebuild of the current release must not become a new update.
    repeat = int(code == latest)
    return f'{counter-repeat} {date} {max(0,int(daily)-repeat)}\n'


def sign_release(release, private, public):
    release = parse_release(release)
    # Only the bridge is allowed in both channels. Subsequent releases
    # never rewrite the old feed, even for a minor-only command-line input.
    targets = [(INDEX, MAGIC)] if release <= BRIDGE else []
    if release >= BRIDGE:
        targets.append((MODERN, MAGIC_V2))
    if release > BRIDGE:
        verify_feeds(public)
        if not MODERN.exists():
            raise ValueError('publish the 0.24 bridge before a subsequent release')
    image = artifact(release).read_bytes()
    pending = []
    for path, magic in targets:
        packet = header(release, image, magic)
        signed = packet + private.sign(packet, ec.ECDSA(hashes.SHA256()))
        _, total = verify(signed, public, magic)
        if path.exists():
            previous = path.read_bytes()
            old, counter = verify(previous, public, magic)
            if release == BRIDGE and previous[:HEADER.size] == packet:
                continue  # allow recovery of a missing half of the bridge
            if release <= old or total <= counter:
                raise ValueError('both release and build counter must increase')
        pending.append((path, signed))
    # Validate both files before replacing either. Stage V2 first so the
    # bridge cannot point clients at an unprepared destination.
    for path, signed in reversed(pending):
        path.parent.mkdir(exist_ok=True)
        temp = path.with_suffix('.tmp')
        temp.write_bytes(signed)
        temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sign', type=parse_release, metavar='VERSION',
                        help='e.g. 0.24 or 1.0 (legacy minor-only 24 also accepted)')
    parser.add_argument('--key', type=Path)
    args = parser.parse_args()
    public = serialization.load_pem_public_key(TRUST.read_bytes())
    if args.sign is not None:
        if not args.key or ROOT in args.key.resolve().parents:
            parser.error('use --key outside the repository')
        private = serialization.load_pem_private_key(args.key.read_bytes(), password=None)
        sign_release(args.sign, private, public)
    for release, total in verify_feeds(public):
        print(f'OK signed KD360X {release_name(release)}, build #{total}, {artifact(release).name}')


if __name__ == '__main__':
    try:
        main()
    except InvalidSignature:
        sys.exit('signature or key mismatch')
    except (ValueError, OSError) as error:
        sys.exit(str(error))
