"""DNS sorgularını okur: .pcap (libpcap), Zeek dns.log veya düz metin kayıt.

Hiçbir dış kütüphane yok: pcap ayrıştırma `struct` ile elle yapılır
(Ethernet → IPv4 → UDP → DNS soru bölümü).
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

QTYPE_ADLARI = {1: "A", 2: "NS", 5: "CNAME", 10: "NULL", 12: "PTR", 15: "MX",
                16: "TXT", 28: "AAAA", 33: "SRV", 65: "HTTPS"}
QTYPE_NUMARA = {v: k for k, v in QTYPE_ADLARI.items()}


@dataclass(frozen=True)
class Sorgu:
    zaman: float
    istemci: str
    ad: str        # küçük harf, sonda nokta yok
    tur: str       # "A", "TXT" ...


# ---------------------------------------------------------------- DNS ayrıştırma
def dns_soru_adi(paket: bytes) -> tuple[str, int, bool] | None:
    """DNS mesajından (ad, qtype, yanıt_mı) döner. Bozuksa None."""
    if len(paket) < 12:
        return None
    _id, bayrak, qd = struct.unpack("!HHH", paket[:6])
    if qd < 1:
        return None
    i, etiketler = 12, []
    while True:
        if i >= len(paket):
            return None
        n = paket[i]
        if n == 0:
            i += 1
            break
        if n & 0xC0:  # soru bölümünde sıkıştırma beklenmez
            return None
        etiketler.append(paket[i + 1:i + 1 + n].decode("ascii", "replace"))
        i += 1 + n
    if i + 4 > len(paket):
        return None
    qtype = struct.unpack("!H", paket[i:i + 2])[0]
    return ".".join(etiketler).lower(), qtype, bool(bayrak & 0x8000)


def pcap_oku(yol: Path) -> list[Sorgu]:
    veri = yol.read_bytes()
    sihir = veri[:4]
    if sihir in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):
        e = "<"
    elif sihir in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
        e = ">"
    else:
        raise ValueError("pcapng desteklenmiyor; `editcap -F pcap` ile dönüştür.")
    nano = sihir in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
    baglanti = struct.unpack(e + "I", veri[20:24])[0]
    if baglanti != 1:
        raise ValueError(f"Yalnızca Ethernet (linktype 1) destekleniyor, bulunan: {baglanti}")

    sorgular, i = [], 24
    while i + 16 <= len(veri):
        sn, alt, kayitli, _ = struct.unpack(e + "IIII", veri[i:i + 16])
        cerceve = veri[i + 16:i + 16 + kayitli]
        i += 16 + kayitli
        zaman = sn + alt / (1e9 if nano else 1e6)

        eth_tur = struct.unpack("!H", cerceve[12:14])[0] if len(cerceve) >= 14 else 0
        o = 14
        if eth_tur == 0x8100:  # VLAN etiketi
            eth_tur = struct.unpack("!H", cerceve[16:18])[0]
            o = 18
        if eth_tur != 0x0800 or len(cerceve) < o + 20:
            continue
        ihl = (cerceve[o] & 0x0F) * 4
        if cerceve[o + 9] != 17:  # UDP değil
            continue
        kaynak = ".".join(str(b) for b in cerceve[o + 12:o + 16])
        u = o + ihl
        if len(cerceve) < u + 8:
            continue
        sport, dport = struct.unpack("!HH", cerceve[u:u + 4])
        if dport != 53:
            continue  # yalnızca istemciden giden sorgular
        sonuc = dns_soru_adi(cerceve[u + 8:])
        if sonuc and not sonuc[2]:
            ad, qtype, _ = sonuc
            sorgular.append(Sorgu(zaman, kaynak, ad.rstrip("."), QTYPE_ADLARI.get(qtype, str(qtype))))
    return sorgular


# ---------------------------------------------------------------- metin kayıtlar
def zeek_oku(yol: Path) -> list[Sorgu]:
    alanlar: list[str] = []
    sorgular = []
    for satir in yol.read_text(encoding="utf-8", errors="replace").splitlines():
        if satir.startswith("#fields"):
            alanlar = satir.split("\t")[1:]
            continue
        if not satir or satir.startswith("#"):
            continue
        d = dict(zip(alanlar, satir.split("\t")))
        ad = d.get("query", "-")
        if ad in ("-", ""):
            continue
        sorgular.append(Sorgu(float(d.get("ts", 0)), d.get("id.orig_h", "?"),
                              ad.lower().rstrip("."), d.get("qtype_name", "A")))
    return sorgular


def duz_oku(yol: Path) -> list[Sorgu]:
    """Satır: `zaman istemci ad [tür]` (boşluk ya da virgül ayraçlı)."""
    sorgular = []
    for satir in yol.read_text(encoding="utf-8", errors="replace").splitlines():
        s = satir.replace(",", " ").split()
        if len(s) < 3 or s[0].startswith("#"):
            continue
        sorgular.append(Sorgu(float(s[0]), s[1], s[2].lower().rstrip("."),
                              s[3].upper() if len(s) > 3 else "A"))
    return sorgular


def oku(yol: str | Path) -> list[Sorgu]:
    yol = Path(yol)
    if yol.suffix in (".pcap", ".cap", ".dmp"):
        return pcap_oku(yol)
    bas = yol.read_text(encoding="utf-8", errors="replace")[:4096]
    return zeek_oku(yol) if "#fields" in bas else duz_oku(yol)
