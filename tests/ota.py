"""Verify the signed distribution pair and optionally fetch the machine-facing URLs."""
import sys
from pathlib import Path
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
from ota_release import INDEX, TRUST, HEADER, MAGIC, artifact, verify, header
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

packet = INDEX.read_bytes()
public = serialization.load_pem_public_key(TRUST.read_bytes())
minor, total = verify(packet, public)
image = artifact(minor).read_bytes()
assert MAGIC == b'PL1-KD360X-S3-16' and HEADER.size == 80
assert len(packet) <= 152 and type(public.curve) is ec.SECP256R1
assert public.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo) in image
assert HEADER.unpack_from(packet)[0] == MAGIC
base = 'https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/'
assert (base + 'ota/kd360x.plm').encode() in image
assert (base + 'firmware/v0.%u/Primus-Local-v0.%u-KD360X-test.bin').encode() in image
for n in (0, 19, 23, 25, 58, 80, len(packet)-1):
    damaged = bytearray(packet)
    damaged[n] ^= 1
    try:
        verify(bytes(damaged), public)
    except InvalidSignature:
        continue
    raise AssertionError('accepted modified release')
try:
    verify(packet, ec.generate_private_key(ec.SECP256R1()).public_key())
except InvalidSignature:
    pass
else:
    raise AssertionError('accepted other publisher')
for release, payload in [(minor+1,image), (minor,image[:-1]), (minor,image[:4096]+bytes(10)+image[4106:])]:
    try:
        header(release, payload)
    except ValueError:
        continue
    raise AssertionError('accepted invalid artifact')
print(f'PASS KD360X signed release 0.{minor}, build {total}, trust key in image, negative cases')
if '--online' in sys.argv:
    for path in (INDEX,artifact(minor)):
        url = base + path.relative_to(root).as_posix()
        request = Request(url, headers={'Accept-Encoding':'identity','User-Agent':'Primus-Local-OTA'})
        with urlopen(request, timeout=30) as response:
            assert response.status == 200 and response.url == url
            data=response.read(len(image)+1)
            assert data==path.read_bytes()
            print('PASS anonymous HTTPS',path.name,len(data))
