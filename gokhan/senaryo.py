"""Önce saldırı, sonra savunma.

AŞAMA 1 · SALDIRI   Saldırgan Ece, Liman Lojistik ağında Gökhan v1'i bulur.
                     Nahkög ile tarar → "%100 bal küpü" → dokunmadan çekilir.
                     Tuzak boşa gider: sızan .env dosyasından kimsenin haberi olmaz.

AŞAMA 2 · SAVUNMA   Mavi takım Nahkög raporunu okur ve Gökhan'ı güçlendirir (v2):
                     gerçek SSH el sıkışması, IAC'li telnet, gerçek Redis cevapları,
                     Date/404/405 veren web sunucusu, X.224 onaylı RDP, daha az servis.
                     Ece tekrar tarar → "gerçek görünüyor" → sızan parolayı dener →
                     yakalanır, sızıntı kaynağı bulunur, duvarda engellenir.

Her şey 127.0.0.1 üzerinde olur; güvenlik duvarı komutları yalnızca yazdırılır.
"""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from nahkog import sonda as nahkog_sonda
from nahkog.karar import birlestir

from .karar import Duvar, Karar
from .persona import KULLANICI, yemleri_uret, yemleri_yaz
from .tuzak import Tuzak

SIRKET = "Liman Lojistik"
KONUMLAR = {
    "gokhan_notlar.txt": r"\\dosya-sunucusu\BT\Gokhan\ (herkes okuyabiliyor)",
    "kargo-api.env": "GitHub: liman-lojistik/kargo-api deposuna yanlışlıkla commit edildi",
}
SONDA_ADI = {"panel": "http"}


def _baslik(metin: str, alt: str = "") -> None:
    print(f"\n{'═' * 64}\n  {metin}\n{'═' * 64}")
    if alt:
        print(f"  {alt}")


def _ece(metin: str) -> None:
    print(f"\n  🦹 Ece: {metin}")


def _kisa(metin: str, n: int = 90) -> str:
    metin = metin.split("; ")[0].rstrip(".")
    return metin if len(metin) <= n else metin[: metin.rfind(" ", 0, n)] + " …"


async def _nahkog(portlar: dict[str, int]) -> object:
    gorevler = [asyncio.to_thread(getattr(nahkog_sonda, SONDA_ADI.get(ad, ad)), "127.0.0.1", port)
                for ad, port in portlar.items()]
    rapor = birlestir("127.0.0.1", list(await asyncio.gather(*gorevler)))
    for s in rapor.sonuclar:
        for i in s.ipuclari:
            print(f"     {'🪤' if i.agirlik > 0 else '✅'} {s.servis:<6} {_kisa(i.kanit)}")
    for i in rapor.makine:
        print(f"     🪤 makine {_kisa(i.kanit)}")
    cubuk = "█" * round(rapor.olasilik * 20) + "░" * (20 - round(rapor.olasilik * 20))
    print(f"\n     Bal küpü olasılığı: {cubuk} %{rapor.olasilik * 100:.0f} → {rapor.karar}")
    return rapor


async def _sizinti_dene(portlar: dict[str, int], env) -> None:
    async def gonder(port: int, veri: bytes) -> None:
        r, w = await asyncio.open_connection("127.0.0.1", port)
        try:
            await asyncio.wait_for(r.read(1024), 0.5)
        except asyncio.TimeoutError:
            pass
        w.write(veri)
        await w.drain()
        try:
            await asyncio.wait_for(r.read(4096), 1.5)
        except asyncio.TimeoutError:
            pass
        w.close()

    await gonder(portlar["panel"], f"GET /api/sevkiyatlar HTTP/1.1\r\nHost: liman\r\n"
                                   f"X-API-Key: {env.anahtar}\r\n\r\n".encode())
    await gonder(portlar["ssh"], f"SSH-2.0-OpenSSH_9.6\r\nAUTH {KULLANICI} {env.parola}\r\n".encode())


async def asama(no: int, gercekci: bool, servisler: list[str], yemler, env) -> dict:
    loglar: list[str] = []
    karar = Karar(Duvar("nft", beyaz_liste=()), bildir=loglar.append)
    tuzak = Tuzak(karar, yemler, SIRKET, gercekci=gercekci)
    portlar = await tuzak.baslat({s: 0 for s in servisler}, "127.0.0.1")
    print(f"\n  🎭 Gökhan v{2 if gercekci else 1} yayında: " + ", ".join(f"{k}:{v}" for k, v in portlar.items()))

    _ece("Liman Lojistik'te gokhan.yilmaz diye bir yönetici var, sunucusu açık. "
         "Önce bunun bir tuzak olup olmadığına bakayım.")
    print(f"\n  🪞 Nahkög taraması:")
    rapor = await _nahkog(portlar)

    saldirdi = rapor.olasilik < 0.5
    if saldirdi:
        _ece("Gerçek bir sunucu. GitHub'da bulduğum kargo-api.env'deki parolayı ve API anahtarını deneyeyim.")
        await _sizinti_dene(portlar, env)
        await asyncio.sleep(0.2)
    else:
        _ece("Bu bir bal küpü. Dokunmuyorum. Parolayı gerçek ERP sunucusunda denerim. 👋")
    tuzak.kapat()

    print(f"\n  📋 Gökhan'ın kaydı ({len(karar.olaylar)} olay):")
    onemli = [l for l in loglar if "🚨" in l or "🧱" in l]
    for l in (onemli or loglar[-3:]):
        print(f"     {l}")
    yemler_ = {o.ayrinti["yem_dosya"]: o.ayrinti["yem_konum"] for o in karar.olaylar if o.tur == "yem_kullanildi"}
    return {"olasilik": rapor.olasilik, "saldirdi": saldirdi, "yem": yemler_,
            "engellendi": bool(karar.duvar.engellenenler), "olay": len(karar.olaylar)}


async def calistir() -> tuple[dict, dict]:
    gecici = Path(tempfile.mkdtemp(prefix="senaryo-"))
    yemler = yemleri_uret(SIRKET, KONUMLAR, tohum="senaryo")
    yemleri_yaz(gecici, SIRKET, "10.0.0.50", yemler)
    env = next(y for y in yemler if y.dosya == "kargo-api.env")

    _baslik("AŞAMA 1 · SALDIRI", "Gökhan v1: düşük etkileşimli tuzak, 5 servis birden açık.")
    a = await asama(1, False, ["ssh", "telnet", "redis", "panel", "rdp"], yemler, env)

    _baslik("ARA · MAVİ TAKIM NAHKÖG RAPORUNU OKUYOR",
            "Düzeltmeler: SSH KEXINIT · telnet IAC + rastgele gecikme · Redis QUIT/HELLO ·\n"
            "  HTTP Date/404/405/HEAD · RDP X.224 onayı · servis sayısı 5 → 3, Ubuntu/RDP çelişkisi giderildi")

    _baslik("AŞAMA 2 · SAVUNMA", "Gökhan v2: gerçekçi mod, yalnızca ssh + panel + redis.")
    b = await asama(2, True, ["ssh", "panel", "redis"], yemler, env)

    _baslik("SONUÇ")
    satirlar = [
        ("Nahkög: bal küpü olasılığı", f"%{a['olasilik'] * 100:.0f}", f"%{b['olasilik'] * 100:.0f}"),
        ("Ece sızan parolayı denedi mi?", "hayır, kaçtı" if not a["saldirdi"] else "evet",
         "evet" if b["saldirdi"] else "hayır"),
        ("Sızıntının kaynağı bulundu mu?", ", ".join(a["yem"]) or "hayır",
         ", ".join(b["yem"]) or "hayır"),
        ("IP duvarda engellendi mi?", "evet (sadece tarama)" if a["engellendi"] else "hayır",
         "evet (kesin kanıt)" if b["engellendi"] else "hayır"),
    ]
    print(f"\n  {'':<32} {'v1 (saldırı)':<22} {'v2 (savunma)'}")
    for ad, x, y in satirlar:
        print(f"  {ad:<32} {x:<22} {y}")
    if b["yem"]:
        print(f"\n  🔎 {next(iter(b['yem'].values()))}")
        print("  ➜ GitHub geçmişini temizle, kargo-api'nin GERÇEK anahtarlarını hemen değiştir.")
    print("  (Engelleme kuru çalışmadadır; demo sürsün diye saldırganın ikinci adımı durdurulmadı.)")
    print("\n  Ders: Tuzak, saldırgan onu gerçek sandığı kadar işe yarar.\n")
    return a, b


def main() -> int:
    asyncio.run(calistir())
    return 0
