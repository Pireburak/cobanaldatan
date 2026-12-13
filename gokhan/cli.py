"""Komut satırı.

    python -m gokhan senaryo                            # önce saldırı, sonra savunma
    python -m gokhan demo                               # 1 dakikalık canlı senaryo
    python -m gokhan yem --sirket "Liman Lojistik" --ip 10.0.0.50 -o yemler/
    sudo python -m gokhan calistir --defter yemler/_defter.json --katran
    python -m gokhan rapor olaylar.jsonl
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import defaultdict
from pathlib import Path

from . import __version__, demo, senaryo
from .karar import Duvar, Karar
from .persona import defter_oku, yemleri_uret, yemleri_yaz
from .tuzak import Tuzak

VARSAYILAN_KAPILAR = {"ssh": 2222, "telnet": 2323, "redis": 6379, "panel": 8080, "rdp": 3389}


def _calistir(a) -> int:
    yemler = defter_oku(a.defter)
    sirket = json.loads(Path(a.defter).read_text(encoding="utf-8"))["sirket"]
    duvar = Duvar(a.arka_uc, a.uygula, a.sure, tuple(a.beyaz or ["127.0.0.0/8"]))
    karar = Karar(duvar, Path(a.kayit))
    kapilar = {k: v for k, v in VARSAYILAN_KAPILAR.items() if k not in (a.kapat or [])}

    async def ana():
        if a.uygula:
            for k in duvar.hazirlik():
                print("  $", k)
        tuzak = Tuzak(karar, yemler, sirket, katran=a.katran, gercekci=a.gercekci)
        acik = await tuzak.baslat(kapilar, a.adres)
        print(f"🎭 Gökhan iş başında ({sirket}). Kapılar: {acik}")
        print(f"   Engelleme: {'AÇIK' if a.uygula else 'kuru çalışma'} ({a.arka_uc}), kayıt: {a.kayit}")
        await asyncio.Event().wait()

    try:
        asyncio.run(ana())
    except KeyboardInterrupt:
        print("\nGökhan mesaiyi bitirdi.")
    return 0


def _rapor(a) -> int:
    ipler: dict[str, dict] = defaultdict(lambda: {"olay": 0, "kapi": set(), "yem": set(), "ilk": 1e20, "son": 0})
    for satir in Path(a.kayit).read_text(encoding="utf-8").splitlines():
        o = json.loads(satir)
        d = ipler[o["ip"]]
        d["olay"] += 1
        d["kapi"].add(o["kapi"])
        d["ilk"], d["son"] = min(d["ilk"], o["zaman"]), max(d["son"], o["zaman"])
        if o["tur"] == "yem_kullanildi":
            d["yem"].add(f"{o['ayrinti']['yem_dosya']} ← {o['ayrinti']['yem_konum']}")
    print(f"{'IP':<16} {'OLAY':>5}  KAPILAR                    YEM")
    for ip, d in sorted(ipler.items(), key=lambda x: (-len(x[1]['yem']), -x[1]['olay'])):
        print(f"{ip:<16} {d['olay']:>5}  {','.join(sorted(d['kapi'])):<26} {'; '.join(d['yem']) or '-'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="gokhan", description="Şirkette çalışmayan sistem yöneticisi: "
                                "aldatma tabanlı saldırgan tespiti ve otomatik engelleme.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    alt = p.add_subparsers(dest="komut", required=True)

    d = alt.add_parser("demo", help="Liman Lojistik senaryosunu canlı oynat (yalnızca 127.0.0.1)")
    d.add_argument("--hizli", action="store_true")

    alt.add_parser("senaryo", help="ÖNCE SALDIRI, SONRA SAVUNMA: Nahkög Gökhan v1'i fark eder, v2'yi fark edemez")

    y = alt.add_parser("yem", help="Gökhan'ın yem dosyalarını üret")
    y.add_argument("--sirket", required=True)
    y.add_argument("--ip", required=True, help="Tuzak sunucusunun IP adresi")
    y.add_argument("-o", "--cikti", type=Path, default=Path("yemler"))
    y.add_argument("--konum", action="append", metavar="DOSYA=KONUM",
                   help='Örn: "gokhan_notlar.txt=\\\\dosya-sunucusu\\BT"  (birden çok kez)')

    c = alt.add_parser("calistir", help="Tuzak kapılarını aç ve izle")
    c.add_argument("--defter", type=Path, required=True, help="yem komutunun ürettiği _defter.json")
    c.add_argument("--adres", default="0.0.0.0")
    c.add_argument("--katran", action="store_true", help="SSH'yi katran çukuru (tarpit) yap")
    c.add_argument("--gercekci", action="store_true", help="v2: Nahkög'ün ipuçlarını kapatan gerçekçi mod")
    c.add_argument("--uygula", action="store_true", help="Engelleme komutlarını GERÇEKTEN çalıştır (root)")
    c.add_argument("--arka-uc", choices=["nft", "iptables"], default="nft")
    c.add_argument("--sure", type=int, default=60, help="Engelleme süresi (dk, yalnızca nft)")
    c.add_argument("--beyaz", action="append", help="Asla engellenmeyecek ağ (birden çok kez)")
    c.add_argument("--kapat", action="append", choices=list(VARSAYILAN_KAPILAR), help="Bu kapıyı açma")
    c.add_argument("--kayit", default="olaylar.jsonl")

    r = alt.add_parser("rapor", help="Olay kaydını IP bazında özetle")
    r.add_argument("kayit")

    a = p.parse_args(argv)
    if a.komut == "senaryo":
        return senaryo.main()
    if a.komut == "demo":
        return demo.main(a.hizli)
    if a.komut == "yem":
        konumlar = dict(k.split("=", 1) for k in a.konum) if a.konum else {
            "gokhan_notlar.txt": "dosya sunucusu / BT paylaşımı",
            "prod.env": "uygulama sunucusu / eski deploy klasörü",
            "ssh_config": "ortak bulut klasörü"}
        yemler = yemleri_uret(a.sirket, konumlar)
        for yol in yemleri_yaz(a.cikti, a.sirket, a.ip, yemler):
            print(f"🪤 {yol}")
        print(f"📒 {a.cikti / '_defter.json'}  ← bu dosya SADECE tuzak sunucusunda kalsın")
        return 0
    if a.komut == "calistir":
        return _calistir(a)
    return _rapor(a)


if __name__ == "__main__":
    raise SystemExit(main())
