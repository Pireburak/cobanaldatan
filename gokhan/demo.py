"""Canlı demo: Liman Lojistik'e bir saldırı ve Gökhan'ın onu yakalaması.

Her şey bu makinede, 127.0.0.1 üzerinde olur. Saldırgan bir betiktir ve
gerçek bir ağa paket gönderilmez. Güvenlik duvarı komutları yalnızca yazdırılır.
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from .karar import Duvar, Karar
from .persona import KULLANICI, yemleri_uret, yemleri_yaz
from .tuzak import Tuzak

SIRKET = "Liman Lojistik"
KONUMLAR = {
    "gokhan_notlar.txt": r"\\dosya-sunucusu\BT\Gokhan\ (herkes okuyabiliyor)",
    "kargo-api.env": "GitHub: liman-lojistik/kargo-api deposuna yanlışlıkla commit edildi",
    "ssh_config": "Gökhan'ın 'eski laptop' yedeği, ortak OneDrive klasörü",
}


SALDIRGAN, ICERIDEKI = "127.0.0.66", "127.0.0.23"


async def _baglan(port: int, gonder: bytes = b"", oku: bool = True, kaynak: str = SALDIRGAN) -> bytes:
    try:  # Linux'ta 127.0.0.0/8'in tamamı yerel; farklı "makineleri" böyle canlandırıyoruz
        r, w = await asyncio.open_connection("127.0.0.1", port, local_addr=(kaynak, 0))
    except OSError:  # macOS vb.
        r, w = await asyncio.open_connection("127.0.0.1", port)
    veri = b""
    if oku:
        try:
            veri = await asyncio.wait_for(r.read(1024), 0.5)
        except asyncio.TimeoutError:
            pass
    if gonder:
        w.write(gonder)
        await w.drain()
        try:
            veri += await asyncio.wait_for(r.read(4096), 2.5)
        except asyncio.TimeoutError:
            pass
    w.close()
    return veri


def _basla(n: int, baslik: str, anlatim: str) -> None:
    print(f"\n━━━ Perde {n}: {baslik} ━━━\n    {anlatim}\n")


async def calistir(hizli: bool = False) -> Karar:
    bekle = (lambda s: asyncio.sleep(0)) if hizli else asyncio.sleep
    gecici = Path(tempfile.mkdtemp(prefix="gokhan-"))
    yemler = yemleri_uret(SIRKET, KONUMLAR, tohum="demo")
    yemleri_yaz(gecici, SIRKET, "10.0.0.50", yemler)

    duvar = Duvar("nft", uygula=False, beyaz_liste=())  # demoda 127.0.0.1 de engellenebilsin
    karar = Karar(duvar, gecici / "olaylar.jsonl")
    tuzak = Tuzak(karar, yemler, SIRKET)
    p = await tuzak.baslat({"ssh": 0, "telnet": 0, "redis": 0, "panel": 0, "rdp": 0}, "127.0.0.1")

    print(f"🎭 {SIRKET} ağında Gökhan Yılmaz ({KULLANICI}) 'çalışıyor'.")
    print(f"   Yemler: {', '.join(y.dosya for y in yemler)}")
    print(f"   Kapılar: " + ", ".join(f"{k}:{v}" for k, v in p.items()))
    print("   Gerçek çalışanların bu kapılara gelmesi için hiçbir sebep yok.")
    print(f"   Saldırgan: {SALDIRGAN}   ·   İçerideki meraklı: {ICERIDEKI}")

    _basla(1, "Keşif", "Saldırgan ağı tarıyor, açık portlara tek tek dokunuyor.")
    for ad in ("ssh", "redis", "rdp"):
        await _baglan(p[ad], oku=ad != "rdp", gonder=b"\x03\x00\x00\x13Cookie: mstshash=administrator\r\n"
                      if ad == "rdp" else b"")
        await bekle(0.4)

    _basla(2, "Kaba kuvvet", "Bulduğu telnet ve panelde yaygın parolaları deniyor.")
    await _baglan(p["telnet"], b"admin\r\nadmin123\r\n")
    govde = b"kullanici=admin&parola=Liman2026"
    await _baglan(p["panel"], b"POST /giris HTTP/1.1\r\nHost: x\r\nContent-Length: "
                  + str(len(govde)).encode() + b"\r\n\r\n" + govde, oku=False)
    await bekle(0.4)

    _basla(3, "Sızıntı", "Saldırgan GitHub'da şirketin deposunu karıştırırken kargo-api.env dosyasını buluyor.\n"
           "    İçinde Gökhan'ın parolası ve yönetici API anahtarı var. Şimdi bunları deniyor.")
    env = next(y for y in yemler if y.dosya == "kargo-api.env")
    await _baglan(p["panel"], f"GET /api/sevkiyatlar HTTP/1.1\r\nHost: x\r\nX-API-Key: {env.anahtar}\r\n\r\n".encode(),
                  oku=False)
    await bekle(0.4)
    await _baglan(p["ssh"], f"SSH-2.0-OpenSSH_9.6\r\nAUTH {KULLANICI} {env.parola}\r\n".encode())
    await bekle(0.4)

    _basla(4, "İç tehdit mi?", "Başka bir makineden biri dosya sunucusundaki notlardaki parolayla Redis'e giriyor.")
    notlar = next(y for y in yemler if y.dosya == "gokhan_notlar.txt")
    await _baglan(p["redis"], f"*2\r\n$4\r\nAUTH\r\n${len(notlar.parola)}\r\n{notlar.parola}\r\n".encode(), oku=False,
                  kaynak=ICERIDEKI)
    await asyncio.sleep(0.2)

    tuzak.kapat()
    print("\n━━━ Sonuç ━━━")
    kanitlar = [o for o in karar.olaylar if o.tur == "yem_kullanildi"]
    print(f"   {len(karar.olaylar)} olay, {len(kanitlar)} yem kullanımı, "
          f"{len(duvar.engellenenler)} IP engellendi (kuru çalışma).")
    for ip in dict.fromkeys(o.ip for o in kanitlar):
        for dosya, konum in dict.fromkeys((o.ayrinti["yem_dosya"], o.ayrinti["yem_konum"])
                                          for o in kanitlar if o.ip == ip):
            print(f"   🔎 {ip}: {dosya} sızmış → {konum}")
    print("\n   Yapılacaklar: sızan dosyaları kaldır, GERÇEK parolaları değiştir, GitHub geçmişini temizle.")
    print(f"   Olay kaydı: {gecici / 'olaylar.jsonl'}")
    return karar


def main(hizli: bool = False) -> int:
    asyncio.run(calistir(hizli))
    return 0
