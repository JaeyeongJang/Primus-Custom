"""Verify every published KD360X channel and optionally its public URLs."""
import sys
from pathlib import Path
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
from ota_release import (INDEX, MODERN, TRUST, HEADER, MAGIC, MAGIC_V2, artifact,
                         verify, verify_feeds, header)
from primus_version import BASE_URL, BRIDGE, channel_name, release_name
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def check(path, magic, code, total, public):
    packet = path.read_bytes()
    image = artifact(code).read_bytes()
    assert len(packet) <= 152 and HEADER.unpack_from(packet)[0] == magic
    assert public.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo) in image
    assert (BASE_URL + channel_name(code)).encode() in image
    pattern = ('firmware/v0.%u/Primus-Local-v0.%u-KD360X-test.bin' if code < BRIDGE else
               'firmware/v%u.%u/Primus-Local-v%u.%u-KD360X-test.bin')
    assert (BASE_URL + pattern).encode() in image
    for n in (0, 19, 23, 25, 58, 80, len(packet)-1):
        damaged = bytearray(packet)
        damaged[n] ^= 1
        try:
            verify(bytes(damaged), public, magic)
        except InvalidSignature:
            continue
        raise AssertionError('accepted modified release')
    try:
        verify(packet, ec.generate_private_key(ec.SECP256R1()).public_key(), magic)
    except InvalidSignature:
        pass
    else:
        raise AssertionError('accepted other publisher')
    for release, payload in [(code+1,image), (code,image[:-1]), (code,image[:4096]+bytes(10)+image[4106:])]:
        try:
            header(release, payload, magic)
        except ValueError:
            continue
        raise AssertionError('accepted invalid artifact')
    print(f'PASS {path.name} KD360X signed release {release_name(code)}, build {total}, trust key in image, negative cases')


def main():
    public = serialization.load_pem_public_key(TRUST.read_bytes())
    assert MAGIC == b'PL1-KD360X-S3-16' and MAGIC_V2 == b'PL2-KD360X-S3-16'
    assert HEADER.size == 80 and type(public.curve) is ec.SECP256R1
    downloads = {}
    for (path, magic), (code, total) in zip(((INDEX,MAGIC),(MODERN,MAGIC_V2)), verify_feeds(public)):
        check(path, magic, code, total, public)
        downloads[path] = downloads[artifact(code)] = None
    if '--online' in sys.argv:
        for path in downloads:
            url = BASE_URL + path.relative_to(root).as_posix()
            request = Request(url, headers={'Accept-Encoding':'identity','User-Agent':'Primus-Local-OTA'})
            with urlopen(request, timeout=30) as response:
                assert response.status == 200 and response.url == url
                data = response.read(path.stat().st_size+1)
                assert data == path.read_bytes()
                print('PASS anonymous HTTPS',path.name,len(data))


if __name__ == '__main__':
    main()
