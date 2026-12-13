"""Komut satırı.

    python -m cobanaldatan lab ornekler/perde3.pcap        # sentetik trafik üret
    python -m cobanaldatan tara ornekler/perde3.pcap --coz  # tünel ara + veriyi geri çöz
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from . import __version__, analiz, cozucu, kural, lab, okuyucu

R = {"TÜNEL": "\033[91m", "İZLE": "\033[93m", "normal": "\033[90m"}
SIFIR = "\033[0m"


def _renk(k: str, metin: str, acik: bool) -> str:
    return f"{R[k]}{metin}{SIFIR}" if acik else metin


def tara(a) -> int:
    sorgular = okuyucu.oku(a.dosya)
    izinli = set(a.izinli.read_text().split()) if a.izinli else set()
    bulgular = analiz.analiz_et(sorgular, izinli)
    renk = sys.stdout.isatty() and not a.renksiz

    print(f"🐦 Çobanaldatan {__version__} — {len(sorgular)} DNS sorgusu, {len(bulgular)} alan adı\n")
    print(f"{'PUAN':>4}  {'KARAR':<7} {'SORGU':>6} {'ALT':>5} {'ETİKET':>6} {'ENTROPİ':>7}  ALAN")
    for b in bulgular[: a.ilk]:
        satir = (f"{b.puan:>4}  {b.karar:<7} {b.sorgu:>6} {len(b.altlar):>5} "
                 f"{b.ort_etiket:>6.1f} {b.ort_entropi:>7.2f}  {b.alan}")
        print(_renk(b.karar, satir, renk))

    tuneller = [b for b in bulgular if b.karar == "TÜNEL"]
    for b in tuneller:
        sure = b.son - b.ilk
        print(f"\n🚨 {b.alan}  (puan {b.puan}/100)")
        for n in b.nedenler:
            print(f"   • {n}")
        print(f"   • istemci(ler): {', '.join(f'{i} ({c})' for i, c in b.istemciler.most_common(3))}")
        print(f"   • zaman: {datetime.fromtimestamp(b.ilk):%H:%M:%S} → "
              f"{datetime.fromtimestamp(b.son):%H:%M:%S} ({sure / 60:.1f} dk)")
        print(f"   • tahmini sızan veri: ≈ {b.tahmini_bayt:,} bayt".replace(",", "."))
        if a.coz:
            c = cozucu.coz(sorgular, b.alan)
            if c["veri"]:
                metin = c["veri"].decode("utf-8", "replace")
                print(f"   • 🔓 {c['parca']} parça {c['kodlama']} olarak çözüldü. İlk satırlar:")
                for s in metin.splitlines()[:6]:
                    print(f"       │ {s}")
            else:
                print("   • çözülemedi (şifreli olabilir — yine de sızıntı!)")

    if a.kurallar and tuneller:
        a.kurallar.write_text(kural.json_yaz(kural.gateway_kurallari(tuneller, a.gozlem)),
                              encoding="utf-8")
        print(f"\n🛡️  Cloudflare Gateway kuralları yazıldı: {a.kurallar}")
    if a.json:
        a.json.write_text(json.dumps([{
            "alan": b.alan, "puan": b.puan, "karar": b.karar, "sorgu": b.sorgu,
            "alt_alan": len(b.altlar), "nedenler": b.nedenler, "tahmini_bayt": b.tahmini_bayt,
        } for b in bulgular], ensure_ascii=False, indent=2), encoding="utf-8")

    if not tuneller:
        print("\n✅ Tünel izi yok. Port 53 bugün sadece DNS taşıyor.")
    return 1 if tuneller else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="cobanaldatan",
                                description="DNS tüneli dedektörü — port 53'ten kaçanı yakala.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    alt = p.add_subparsers(dest="komut", required=True)

    t = alt.add_parser("tara", help="pcap / Zeek dns.log / düz kayıt dosyasını analiz et")
    t.add_argument("dosya", type=Path)
    t.add_argument("--coz", action="store_true", help="Tünelden kaçan veriyi geri çözmeyi dene")
    t.add_argument("--kurallar", type=Path, help="Cloudflare Gateway kural JSON'u yaz")
    t.add_argument("--gozlem", action="store_true", help="Kuralları block yerine allow+log üret")
    t.add_argument("--izinli", type=Path, help="Beyaz liste (satır başına bir alan adı)")
    t.add_argument("--json", type=Path, help="Sonuçları JSON olarak yaz")
    t.add_argument("--ilk", type=int, default=15, help="Tabloda gösterilecek alan sayısı")
    t.add_argument("--renksiz", action="store_true")

    l = alt.add_parser("lab", help="Perde 3'ü canlandıran sentetik .pcap üret (ağa paket gitmez)")
    l.add_argument("cikti", type=Path)

    a = p.parse_args(argv)
    if a.komut == "lab":
        bilgi = lab.pcap_uret(a.cikti)
        print(f"🧪 {a.cikti}: {bilgi['toplam']} sorgu, bunların {bilgi['tunel']}'i "
              f"{bilgi['alan']} tüneli. Şimdi: python -m cobanaldatan tara {a.cikti} --coz")
        return 0
    return tara(a)


if __name__ == "__main__":
    raise SystemExit(main())
