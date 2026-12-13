"""Komut satırı.

    python -m nahkog tara 10.0.0.50 --yetkim-var
    python -m nahkog tara 127.0.0.1 -p 2222:ssh -p 8080:http --yetkim-var
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from . import __version__
from .karar import Rapor, birlestir
from .sonda import SONDALAR, VARSAYILAN

UYARI = """Nahkög yalnızca SAHİBİ OLDUĞUN ya da test etmek için YAZILI İZİN aldığın sistemlerde kullanılır.
Amacı kendi bal küpünün ne kadar inandırıcı olduğunu ölçmektir. İzinsiz tarama suç olabilir (TCK m.243).
Devam etmek için --yetkim-var ekle."""


def yazdir(r: Rapor) -> None:
    cubuk = "█" * round(r.olasilik * 20) + "░" * (20 - round(r.olasilik * 20))
    print(f"\n🪞 Nahkög — {r.hedef}\n")
    for s in r.sonuclar:
        if not s.acik:
            continue
        print(f"  {s.servis:<7}:{s.port:<5}  {s.tanim[:60]}")
        for i in s.ipuclari:
            print(f"     {'🪤' if i.agirlik > 0 else '✅'} {i.agirlik:+4d}  {i.kanit}")
    if r.makine:
        print("  makine")
        for i in r.makine:
            print(f"     🪤 {i.agirlik:+4d}  {i.kanit}")
    print(f"\n  Bal küpü olasılığı: {cubuk} %{r.olasilik * 100:.0f}  (puan {r.puan:+d})")
    print(f"  Karar: {r.karar}\n")
    oneriler = [i.oneri for s in r.sonuclar for i in s.ipuclari if i.agirlik > 0 and i.oneri] + \
               [i.oneri for i in r.makine if i.oneri]
    if oneriler:
        print("  🛠  Bu senin tuzağınsa, daha inandırıcı yapmak için:")
        for o in dict.fromkeys(oneriler):
            print(f"     • {o}")
        print()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="nahkog", description="Karşımdaki gerçek mi, tuzak mı? "
                                "Bal küpü inandırıcılık testi.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    alt = p.add_subparsers(dest="komut", required=True)
    t = alt.add_parser("tara", help="Bir makinenin servislerini sına")
    t.add_argument("ip")
    t.add_argument("-p", "--port", action="append", metavar="PORT:SERVİS",
                   help=f"Örn: 2222:ssh (servisler: {', '.join(SONDALAR)}). Verilmezse varsayılan liste.")
    t.add_argument("--yetkim-var", action="store_true")
    t.add_argument("--json", action="store_true")
    a = p.parse_args(argv)

    if not a.yetkim_var:
        print(UYARI, file=sys.stderr)
        return 2
    hedefler = {int(x.split(":")[0]): x.split(":")[1] for x in a.port} if a.port else VARSAYILAN
    with ThreadPoolExecutor(8) as havuz:
        sonuclar = list(havuz.map(lambda pt: SONDALAR[pt[1]](a.ip, pt[0]), hedefler.items()))
    r = birlestir(a.ip, sonuclar)
    if a.json:
        print(json.dumps({"hedef": r.hedef, "olasilik": round(r.olasilik, 3), "karar": r.karar, "puan": r.puan,
                          "servisler": [{"servis": s.servis, "port": s.port, "tanim": s.tanim,
                                         "ipuclari": [i.__dict__ for i in s.ipuclari]}
                                        for s in r.sonuclar if s.acik],
                          "makine": [i.__dict__ for i in r.makine]}, ensure_ascii=False, indent=2))
    else:
        if not any(s.acik for s in sonuclar):
            print("Hiçbir port açık değil.")
            return 0
        yazdir(r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
