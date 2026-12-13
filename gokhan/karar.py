"""Olay kaydı, tehdit puanı ve güvenlik duvarı tepkisi.

Klasik IDS'in derdi yanlış alarmdır. Gökhan'da yanlış alarm neredeyse yoktur:
gerçek bir kullanıcının Gökhan'ın kapısına gelmesi için sebep yoktur.
Bu yüzden ilk temas bile güçlü bir işarettir, yem kullanımı ise kesin kanıttır.
"""

from __future__ import annotations

import ipaddress
import json
import shlex
import subprocess
import time
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

PUAN = {"temas": 40, "giris_denemesi": 60, "ikinci_kapi": 30, "yem_kullanildi": 100}
ESIK = 60


@dataclass
class Olay:
    zaman: float
    ip: str
    kapi: str              # ssh / panel / redis / rdp / telnet
    tur: str               # temas / giris_denemesi / yem_kullanildi
    ayrinti: dict = field(default_factory=dict)


class Duvar:
    """Engelleme arka ucu. Varsayılan: kuru çalışma (komutu yazar, çalıştırmaz)."""

    def __init__(self, arka_uc: str = "nft", uygula: bool = False, sure_dk: int = 60,
                 beyaz_liste: tuple[str, ...] = ("127.0.0.0/8",)):
        self.arka_uc, self.uygula, self.sure = arka_uc, uygula, sure_dk
        self.beyaz = [ipaddress.ip_network(b) for b in beyaz_liste]
        self.engellenenler: dict[str, str] = {}

    def hazirlik(self) -> list[str]:
        if self.arka_uc == "nft":
            return ["nft add table inet gokhan",
                    "nft add set inet gokhan kara_liste '{ type ipv4_addr; flags timeout; }'",
                    "nft add chain inet gokhan giris '{ type filter hook input priority -10; }'",
                    "nft add rule inet gokhan giris ip saddr @kara_liste drop"]
        return []

    def komut(self, ip: str) -> str:
        if self.arka_uc == "nft":
            return f"nft add element inet gokhan kara_liste '{{ {ip} timeout {self.sure}m }}'"
        return f"iptables -I INPUT 1 -s {ip} -j DROP -m comment --comment gokhan"

    def engelle(self, ip: str, neden: str) -> str | None:
        adres = ipaddress.ip_address(ip)
        if ip in self.engellenenler or any(adres in b for b in self.beyaz):
            return None
        k = self.komut(ip)
        if self.uygula:
            subprocess.run(shlex.split(k), check=False)
        self.engellenenler[ip] = neden
        return k


class Karar:
    def __init__(self, duvar: Duvar, kayit: Path | None = None, bildir=print):
        self.duvar, self.kayit, self.bildir = duvar, kayit, bildir
        self.puan: dict[str, int] = defaultdict(int)
        self.kapilar: dict[str, set[str]] = defaultdict(set)
        self.olaylar: list[Olay] = []

    def isle(self, olay: Olay) -> None:
        self.olaylar.append(olay)
        if self.kayit:
            with open(self.kayit, "a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(olay), ensure_ascii=False) + "\n")

        ilk_kez = olay.kapi not in self.kapilar[olay.ip]
        self.kapilar[olay.ip].add(olay.kapi)
        self.puan[olay.ip] += PUAN.get(olay.tur, 0)
        if ilk_kez and len(self.kapilar[olay.ip]) > 1:
            self.puan[olay.ip] += PUAN["ikinci_kapi"]

        saat = time.strftime("%H:%M:%S", time.localtime(olay.zaman))
        if olay.tur == "yem_kullanildi":
            y = olay.ayrinti
            self.bildir(f"{saat} 🚨 {olay.ip} Gökhan'ın {y['yem_dosya']} yemindeki gizli bilgiyi kullandı "
                        f"({olay.kapi}). Sızıntı kaynağı: {y['yem_konum']}")
        elif olay.tur == "giris_denemesi":
            a = olay.ayrinti
            self.bildir(f"{saat} 🔑 {olay.ip} → {olay.kapi}: kullanıcı={a.get('kullanici')!r} "
                        f"parola={a.get('parola', '')[:3]}***")
        else:
            ek = ", ".join(f"{k}={v}" for k, v in olay.ayrinti.items() if v)
            self.bildir(f"{saat} 👣 {olay.ip} → {olay.kapi} kapısına dokundu" + (f" ({ek})" if ek else ""))

        if self.puan[olay.ip] >= ESIK:
            k = self.duvar.engelle(olay.ip, f"puan {self.puan[olay.ip]}")
            if k:
                self.bildir(f"{saat} 🧱 {olay.ip} engellendi (puan {self.puan[olay.ip]}): {k}")
