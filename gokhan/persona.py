"""Gökhan'ın sahte kimliği ve yemler (honeytoken).

Her yem dosyası KENDİNE ÖZGÜ bir parola / anahtar taşır. Saldırgan hangi
kimlik bilgisini denerse, o bilginin hangi dosyadan sızdığı da belli olur:
"gokhan_notlar.txt dosya sunucusundan çalınmış" gibi.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from dataclasses import asdict, dataclass
from pathlib import Path

KULLANICI = "gokhan.yilmaz"
AD = "Gökhan Yılmaz"
UNVAN = "Kıdemli Sistem Yöneticisi"


@dataclass
class Yem:
    kimlik: str          # kısa iz numarası, ör. y3f9a
    dosya: str           # yemin bırakıldığı dosya adı
    konum: str           # yöneticinin not ettiği yer: "\\\\dosya-sunucusu\\BT\\"
    parola: str
    anahtar: str         # sahte API anahtarı


def _turet(tohum: str, etiket: str, n: int = 6) -> str:
    return hmac.new(tohum.encode(), etiket.encode(), hashlib.sha256).hexdigest()[:n]


def yemleri_uret(sirket: str, konumlar: dict[str, str], tohum: str | None = None) -> list[Yem]:
    tohum = tohum or secrets.token_hex(16)
    yemler = []
    for dosya, konum in konumlar.items():
        iz = "y" + _turet(tohum, dosya, 4)
        kok = "".join(c for c in sirket if c.isascii() and c.isalpha())[:5].title() or "Sirket"
        parola = f"Gokhan{_turet(tohum, dosya + 'p', 4).upper()}!{kok}"
        anahtar = f"gkh_live_{iz}_{_turet(tohum, dosya + 'k', 24)}"
        yemler.append(Yem(iz, dosya, konum, parola, anahtar))
    return yemler


# ------------------------------------------------------------------ yem içerikleri
def _notlar(y: Yem, sirket: str, ip: str) -> str:
    return (f"Gökhan - kişisel notlar (SİLME)\n\n"
            f"{sirket} sunucu yönetimi\n"
            f"  ssh {KULLANICI}@{ip} -p 2222\n"
            f"  parola: {y.parola}\n\n"
            f"Yönetim paneli: http://{ip}:8080/  ({KULLANICI} / aynı parola)\n"
            f"Redis cache: {ip}:6379  AUTH {y.parola}\n")


def _env(y: Yem, sirket: str, ip: str) -> str:
    return (f"# {sirket} - prod ayarları (gokhan)\n"
            f"DB_HOST={ip}\nDB_USER={KULLANICI}\nDB_PASSWORD={y.parola}\n"
            f"ADMIN_API_KEY={y.anahtar}\nADMIN_PANEL=http://{ip}:8080/\n")


def _ssh_config(y: Yem, sirket: str, ip: str) -> str:
    return (f"# Gökhan'ın jump host'u\nHost {sirket.lower()}-yonetim\n"
            f"    HostName {ip}\n    Port 2222\n    User {KULLANICI}\n"
            f"    # parola: {y.parola}\n")


SABLONLAR = {".txt": _notlar, ".env": _env, "config": _ssh_config}


def yemleri_yaz(hedef: Path, sirket: str, tuzak_ip: str, yemler: list[Yem]) -> list[Path]:
    hedef.mkdir(parents=True, exist_ok=True)
    yazilanlar = []
    for y in yemler:
        sablon = next((f for son, f in SABLONLAR.items() if y.dosya.endswith(son)), _notlar)
        yol = hedef / y.dosya.replace("/", "_")
        yol.write_text(sablon(y, sirket, tuzak_ip), encoding="utf-8")
        yazilanlar.append(yol)
    # Kayıt defteri: hangi parola hangi yeme ait. Bu dosya YALNIZCA tuzak sunucusunda durur.
    (hedef / "_defter.json").write_text(
        json.dumps({"sirket": sirket, "tuzak_ip": tuzak_ip, "yemler": [asdict(y) for y in yemler]},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    return yazilanlar


def defter_oku(yol: Path) -> list[Yem]:
    veri = json.loads(Path(yol).read_text(encoding="utf-8"))
    return [Yem(**y) for y in veri["yemler"]]


def yem_bul(yemler: list[Yem], *degerler: str) -> Yem | None:
    """Saldırganın denediği değerlerden biri bir yemin parolası/anahtarı mı?"""
    for d in degerler:
        if not d:
            continue
        for y in yemler:
            if d.strip() in (y.parola, y.anahtar):
                return y
    return None
