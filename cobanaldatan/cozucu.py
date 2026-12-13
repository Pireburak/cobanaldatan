"""Adli analiz: tünelden ne kaçtı?

Şüpheli alan adına giden sorgulardaki veri etiketlerini sıraya dizip
base32 / hex / base64url olarak çözmeyi dener. Olay müdahalesinde
"hangi dosya sızdı?" sorusuna cevap verir.
"""

from __future__ import annotations

import base64
import binascii
import re

from .okuyucu import Sorgu

SIRA = re.compile(r"^[0-9a-f]{1,6}$")


def _yazdirilabilir_oran(b: bytes) -> float:
    if not b:
        return 0.0
    return sum(32 <= c < 127 or c in (9, 10, 13) or c >= 0xC0 for c in b) / len(b)


def _dene(metin: str) -> tuple[str, bytes] | None:
    adaylar = []
    t = metin.upper()
    try:
        adaylar.append(("base32", base64.b32decode(t + "=" * (-len(t) % 8))))
    except (binascii.Error, ValueError):
        pass
    if re.fullmatch(r"[0-9a-f]+", metin) and len(metin) % 2 == 0:
        adaylar.append(("hex", bytes.fromhex(metin)))
    try:
        adaylar.append(("base64url", base64.urlsafe_b64decode(metin + "=" * (-len(metin) % 4))))
    except (binascii.Error, ValueError):
        pass
    adaylar = [(k, b) for k, b in adaylar if _yazdirilabilir_oran(b) > 0.85]
    return max(adaylar, key=lambda kb: _yazdirilabilir_oran(kb[1]), default=None)


def coz(sorgular: list[Sorgu], alan: str) -> dict:
    parcalar: dict[str, tuple[int | float, str]] = {}
    for q in sorgular:
        if not q.ad.endswith("." + alan):
            continue
        etiketler = q.ad[: -len(alan) - 1].split(".")
        sira = None
        # Yaygın düzen: <veri>.<sıra>.alan  → en sağdaki kısa hex etiket sıra numarasıdır.
        if len(etiketler) > 1 and SIRA.match(etiketler[-1]):
            sira = int(etiketler.pop(), 16)
        veri = "".join(etiketler)
        # Tekrar eden (retry) sorguları at: sıra numarası varsa ona, yoksa içeriğe göre.
        anahtar = f"#{sira}" if sira is not None else veri
        if veri and anahtar not in parcalar:
            parcalar[anahtar] = (sira if sira is not None else q.zaman, veri)
    sirali = [v for _, v in sorted(parcalar.values())]
    birlesik = "".join(sirali)
    sonuc = _dene(birlesik)
    return {
        "alan": alan,
        "parca": len(sirali),
        "kodlama": sonuc[0] if sonuc else None,
        "veri": sonuc[1] if sonuc else None,
    }
