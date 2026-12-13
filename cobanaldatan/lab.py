"""Laboratuvar: sunumdaki 'Perde 3'ü yeniden üreten sentetik bir .pcap yazar.

Hiçbir paket ağa gönderilmez; sadece dosyaya yazılır. Normal ofis trafiğinin
arasına, 'Ece'nin finans raporunu nightjar.example'a DNS ile kaçırdığı
sorgular karıştırılır. Dedektörü denemek ve derste göstermek için.
"""

from __future__ import annotations

import base64
import random
import struct
from pathlib import Path

NORMAL = [
    ("www.google.com", "A"), ("www.istinye.edu.tr", "A"), ("obs.istinye.edu.tr", "A"),
    ("outlook.office365.com", "A"), ("login.microsoftonline.com", "A"),
    ("github.com", "A"), ("api.github.com", "A"), ("www.youtube.com", "AAAA"),
    ("i.ytimg.com", "A"), ("fonts.googleapis.com", "A"), ("www.fenerbahce.org", "A"),
    ("teams.microsoft.com", "A"), ("slack.com", "A"), ("cdn.jsdelivr.net", "A"),
    ("www.hurriyet.com.tr", "A"), ("_dmarc.qrofessor.example", "TXT"),
    ("mail.qrofessor.example", "MX"), ("wpad.qrofessor.example", "A"),
]

GIZLI_RAPOR = (
    "QROFESSOR HOLDING - GIZLI\n"
    "2026 Q4 Finans Raporu\n"
    "Banka: Ornek Bank / IBAN: TR00 0000 0000 0000 0000 0000 00 (sahte)\n"
    "Liman genisleme butcesi: 48.000.000 TL\n"
    "Tedarikci sozlesmeleri: Halcyon Lojistik, Nightjar Danismanlik\n"
    "VPN yonetici: admin@qrofessor.example\n"
) * 3


def _csum(b: bytes) -> int:
    if len(b) % 2:
        b += b"\0"
    s = sum(struct.unpack(f"!{len(b) // 2}H", b))
    s = (s >> 16) + (s & 0xFFFF)
    return ~(s + (s >> 16)) & 0xFFFF


def _dns_sorgu(ad: str, qtype: int, kimlik: int) -> bytes:
    q = b"".join(bytes([len(e)]) + e.encode() for e in ad.split(".")) + b"\0"
    return struct.pack("!HHHHHH", kimlik, 0x0100, 1, 0, 0, 0) + q + struct.pack("!HH", qtype, 1)


def _cerceve(kaynak: str, hedef: str, sport: int, yuk: bytes) -> bytes:
    udp = struct.pack("!HHHH", sport, 53, 8 + len(yuk), 0) + yuk
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), random.getrandbits(16), 0,
                     64, 17, 0, bytes(map(int, kaynak.split("."))), bytes(map(int, hedef.split("."))))
    ip = ip[:10] + struct.pack("!H", _csum(ip)) + ip[12:]
    eth = b"\x02\x00\x00\x00\x00\x02" + b"\x02\x00\x00\x00\x00\x01" + b"\x08\x00"
    return eth + ip + udp


def tunel_adlari(veri: bytes, alan: str = "nightjar.example", parca: int = 50) -> list[str]:
    kod = base64.b32encode(veri).decode().rstrip("=").lower()
    return [f"{kod[i:i + parca]}.{n:04x}.{alan}" for n, i in enumerate(range(0, len(kod), parca))]


def pcap_uret(yol: Path, tohum: int = 7) -> dict:
    random.seed(tohum)
    from .okuyucu import QTYPE_NUMARA
    olaylar: list[tuple[float, str, str, str]] = []
    t0 = 1_781_000_000.0  # 2026
    for _ in range(600):
        ad, tur = random.choice(NORMAL)
        istemci = f"10.20.0.{random.randint(10, 60)}"
        olaylar.append((t0 + random.uniform(0, 3600), istemci, ad, tur))
    adlar = tunel_adlari(GIZLI_RAPOR.encode())
    for i, ad in enumerate(adlar):
        t = t0 + 900 + i * random.uniform(1.5, 4.0)  # yavaş ve sabırlı
        tur = "TXT" if i % 2 else "A"
        olaylar.append((t, "10.20.0.66", ad, tur))
        if random.random() < 0.1:  # yeniden deneme
            olaylar.append((t + 0.4, "10.20.0.66", ad, tur))
    olaylar.sort()

    with open(yol, "wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        for k, (t, istemci, ad, tur) in enumerate(olaylar):
            c = _cerceve(istemci, "10.20.0.1", random.randint(1024, 65000),
                         _dns_sorgu(ad, QTYPE_NUMARA[tur], k & 0xFFFF))
            f.write(struct.pack("<IIII", int(t), int((t % 1) * 1e6), len(c), len(c)) + c)
    return {"toplam": len(olaylar), "tunel": len(adlar), "alan": "nightjar.example"}
