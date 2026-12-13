"""Alan adı başına istatistik ve tünel şüphe puanı.

Neden işe yarar? Normal bir alan adına (istinye.edu.tr) gün boyu birkaç farklı
alt alan sorulur: www, mail, obs. Tünelde ise her sorgu *yeni* ve *rastgele
görünen* bir alt alandır, çünkü veri alt alanın kendisidir:

    mfrgg2lom5sxe2lpnyqgczlunzsxe4q.0007.nightjar.example

Bu yüzden dört işarete bakıyoruz: etiket uzunluğu, Shannon entropisi,
benzersiz alt alan sayısı ve TXT/NULL oranı.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from .okuyucu import Sorgu

IKI_SEVIYE = {"com.tr", "edu.tr", "gov.tr", "org.tr", "net.tr", "k12.tr", "bel.tr",
              "co.uk", "ac.uk", "org.uk", "com.au", "co.jp", "com.br", "co.za"}

VARSAYILAN_IZINLI = {"in-addr.arpa", "ip6.arpa", "local", "localdomain"}


def kayitli_alan(ad: str) -> str:
    p = ad.split(".")
    if len(p) >= 3 and ".".join(p[-2:]) in IKI_SEVIYE:
        return ".".join(p[-3:])
    return ".".join(p[-2:])


def entropi(s: str) -> float:
    if not s:
        return 0.0
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


@dataclass
class AlanOzeti:
    alan: str
    sorgu: int = 0
    altlar: set[str] = field(default_factory=set)
    turler: Counter = field(default_factory=Counter)
    istemciler: Counter = field(default_factory=Counter)
    ilk: float = math.inf
    son: float = 0.0
    # hesaplanan
    ort_etiket: float = 0.0
    max_ad: int = 0
    ort_entropi: float = 0.0
    puan: int = 0
    nedenler: list[str] = field(default_factory=list)
    tahmini_bayt: int = 0

    @property
    def karar(self) -> str:
        return "TÜNEL" if self.puan >= 60 else "İZLE" if self.puan >= 35 else "normal"


def ozetle(sorgular: list[Sorgu]) -> dict[str, AlanOzeti]:
    ozet: dict[str, AlanOzeti] = {}
    for q in sorgular:
        k = kayitli_alan(q.ad)
        o = ozet.get(k) or ozet.setdefault(k, AlanOzeti(k))
        o.sorgu += 1
        alt = q.ad[: -len(k)].rstrip(".") if q.ad != k else ""
        if alt:
            o.altlar.add(alt)
        o.turler[q.tur] += 1
        o.istemciler[q.istemci] += 1
        o.ilk, o.son = min(o.ilk, q.zaman), max(o.son, q.zaman)
    return ozet


def puanla(o: AlanOzeti) -> AlanOzeti:
    if o.altlar:
        en_uzunlar = [max(len(e) for e in a.split(".")) for a in o.altlar]
        o.ort_etiket = sum(en_uzunlar) / len(en_uzunlar)
        o.max_ad = max(len(a) + len(o.alan) + 1 for a in o.altlar)
        o.ort_entropi = sum(entropi(a.replace(".", "")) for a in o.altlar) / len(o.altlar)
        o.tahmini_bayt = int(sum(len(a.replace(".", "")) for a in o.altlar) * 5 / 8)

    u, s, n = len(o.altlar), 0, []
    if o.ort_etiket >= 30:
        s += 30; n.append(f"ortalama en uzun etiket {o.ort_etiket:.0f} karakter (normali < 15)")
    elif o.ort_etiket >= 20:
        s += 15; n.append(f"etiketler uzun ({o.ort_etiket:.0f} karakter)")
    if o.ort_entropi >= 4.0:
        s += 25; n.append(f"entropi {o.ort_entropi:.2f} bit/karakter → kodlanmış veri gibi")
    elif o.ort_entropi >= 3.5:
        s += 12; n.append(f"entropi yüksekçe ({o.ort_entropi:.2f})")
    if u >= 50:
        s += 25; n.append(f"{u} farklı alt alan")
    elif u >= 15:
        s += 10; n.append(f"{u} farklı alt alan")
    if u >= 10 and u / o.sorgu > 0.9:
        s += 10; n.append("neredeyse her sorgu yeni bir alt alan (önbellek hiç tutmuyor)")
    txt = (o.turler["TXT"] + o.turler["NULL"]) / o.sorgu
    if txt > 0.3:
        s += 10; n.append(f"sorguların %{txt * 100:.0f}'i TXT/NULL (veri taşımaya elverişli)")
    o.puan, o.nedenler = min(s, 100), n
    return o


def analiz_et(sorgular: list[Sorgu], izinli: set[str] | None = None) -> list[AlanOzeti]:
    izinli = VARSAYILAN_IZINLI | (izinli or set())
    sonuc = [puanla(o) for k, o in ozetle(sorgular).items()
             if not any(k == i or k.endswith("." + i) for i in izinli)]
    return sorted(sonuc, key=lambda o: (-o.puan, -o.sorgu))
