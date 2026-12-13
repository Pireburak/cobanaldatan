"""Tüm sondaları birleştirip "bal küpü olasılığı" çıkarır.

Tek tek ipuçlarının yanında makine düzeyinde iki çapraz kontrol yapılır:
  • İşletim sistemi çelişkisi: Ubuntu OpenSSH + Windows RDP aynı IP'de.
  • Fazla cömertlik: aynı makinede SSH, Telnet, Redis, RDP ve bir panel birden açık.
    Gerçek sunucular genelde 1-3 servis çalıştırır; bal küpleri "her şeyi" açar.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .sonda import Ipucu, SondaSonucu


@dataclass
class Rapor:
    hedef: str
    sonuclar: list[SondaSonucu]
    makine: list[Ipucu]
    puan: int
    olasilik: float

    @property
    def karar(self) -> str:
        if self.olasilik >= 0.8:
            return "BÜYÜK OLASILIKLA BAL KÜPÜ"
        if self.olasilik >= 0.5:
            return "ŞÜPHELİ"
        if self.olasilik >= 0.25:
            return "MUHTEMELEN GERÇEK"
        return "GERÇEK GÖRÜNÜYOR"


def birlestir(hedef: str, sonuclar: list[SondaSonucu]) -> Rapor:
    acik = [s for s in sonuclar if s.acik]
    makine: list[Ipucu] = []
    tanimlar = " ".join(s.tanim for s in acik).lower()
    if ("ubuntu" in tanimlar or "debian" in tanimlar) and any(s.servis == "rdp" for s in acik):
        makine.append(Ipucu(25, "İşletim sistemi çelişkisi: SSH 'Ubuntu/Debian' diyor ama aynı IP'de RDP (Windows) açık.",
                            "Tek makinede tek bir işletim sistemi hikâyesi anlatın."))
    turler = {s.servis for s in acik}
    if len(turler) >= 4:
        makine.append(Ipucu(10 * (len(turler) - 3),
                            f"Aynı makinede {len(turler)} farklı türde yönetim servisi açık "
                            f"({', '.join(sorted(turler))}); gerçek sunucular bu kadar cömert değildir.",
                            "Her tuzak makinesine 1-2 servis verin, servisleri farklı IP'lere dağıtın."))
    puan = sum(i.agirlik for s in acik for i in s.ipuclari) + sum(i.agirlik for i in makine)
    # Lojistik dönüşüm: 0 puan → %50, ±100 puan → ~%88 / ~%12
    olasilik = 1 / (1 + math.exp(-puan / 50))
    return Rapor(hedef, sonuclar, makine, puan, olasilik)
