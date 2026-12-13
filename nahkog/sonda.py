"""Protokol sondaları.

Düşük etkileşimli bal küpleri bir servisin yalnızca "ilk birkaç baytını"
taklit eder. Gerçek bir servis ise protokolün tamamını konuşur. Nahkög,
taklidin bittiği yere bakar: gerçek yazılımın HER ZAMAN yaptığı ama
taklitçinin genelde unuttuğu küçük şeylere.

Her sonda (bulgular, servis_tanımı) döner. Bulgu = (ağırlık, kanıt, öneri).
Ağırlık pozitifse "tuzak" yönünde, negatifse "gerçek" yönünde oy verir.
"""

from __future__ import annotations

import socket
import struct
import time
from dataclasses import dataclass, field


@dataclass
class Ipucu:
    agirlik: int          # +: tuzak işareti, -: gerçeklik işareti
    kanit: str
    oneri: str = ""       # bal küpü sahibine: bu ipucu nasıl kapatılır


@dataclass
class SondaSonucu:
    servis: str
    port: int
    acik: bool
    ipuclari: list[Ipucu] = field(default_factory=list)
    tanim: str = ""
    sure_ms: float = 0.0


def _baglan(ip: str, port: int, zaman: float) -> socket.socket | None:
    try:
        return socket.create_connection((ip, port), timeout=zaman)
    except OSError:
        return None


def _oku(s: socket.socket, zaman: float, en_fazla: int = 8192) -> bytes:
    s.settimeout(zaman)
    veri = b""
    bitis = time.monotonic() + zaman
    try:
        while len(veri) < en_fazla and time.monotonic() < bitis:
            parca = s.recv(en_fazla - len(veri))
            if not parca:
                break
            veri += parca
            s.settimeout(max(0.05, min(0.4, bitis - time.monotonic())))
    except (socket.timeout, OSError):
        pass
    return veri


# ------------------------------------------------------------------ SSH
def ssh(ip: str, port: int, zaman: float = 4.0) -> SondaSonucu:
    s = _baglan(ip, port, zaman)
    if not s:
        return SondaSonucu("ssh", port, False)
    sonuc = SondaSonucu("ssh", port, True)
    with s:
        t0 = time.monotonic()
        ilk = _oku(s, zaman, 512)
        sonuc.sure_ms = (time.monotonic() - t0) * 1000
        satirlar = ilk.split(b"\r\n")
        surum = next((l for l in satirlar if l.startswith(b"SSH-")), b"")
        on_satir = [l for l in satirlar if l and not l.startswith(b"SSH-")]
        sonuc.tanim = surum.decode(errors="replace")
        if on_satir and not surum:
            sonuc.ipuclari.append(Ipucu(
                60, f"Sürüm satırından önce {len(on_satir)} anlamsız satır geliyor, sürüm hiç gelmiyor "
                    "→ katran çukuru (tarpit) davranışı.",
                "Katran çukuru saldırganı oyalar ama kendini de ele verir; gizlilik istiyorsanız kapatın."))
            return sonuc
        if not surum:
            sonuc.ipuclari.append(Ipucu(20, "SSH portu açık ama sürüm satırı göndermiyor."))
            return sonuc
        # Gerçek sshd, sürüm değişiminin ardından hemen ikili bir KEXINIT paketi yollar
        # (RFC 4253 §7.1). Bazı sunucular bunu bizim sürüm satırımızı beklemeden gönderir.
        kalan = ilk.split(surum, 1)[1].lstrip(b"\r\n") if surum else b""
        s.sendall(b"SSH-2.0-Nahkog_0.1\r\n")
        paket = kalan + _oku(s, 3.0, 4096)
        if len(paket) >= 6:
            uzunluk, dolgu = struct.unpack(">IB", paket[:5])
            if paket[5] == 20 and 12 < uzunluk < 35000:
                sonuc.ipuclari.append(Ipucu(-50, "Sürüm değişiminden sonra geçerli bir SSH_MSG_KEXINIT paketi geldi "
                                                 "(gerçek anahtar değişimi başladı)."))
                return sonuc
        if paket[:4] in (b"Perm", b"AUTH") or (paket and paket.isascii() and b"\n" in paket):
            sonuc.ipuclari.append(Ipucu(70, f"Anahtar değişimi yerine düz metin cevap verdi: {paket[:40]!r}.",
                                        "Gerçek bir SSH kütüphanesi (ör. paramiko/asyncssh) ile tam el sıkışma yapın."))
        else:
            sonuc.ipuclari.append(Ipucu(55, "Sürüm satırını gönderdi ama ardından KEXINIT paketi göndermedi; "
                                            "gerçek bir sshd bunu her zaman yapar (RFC 4253 §7.1).",
                                        "Sürüm satırından sonra en azından geçerli bir KEXINIT gönderin."))
    return sonuc


# ------------------------------------------------------------------ HTTP
def http(ip: str, port: int, zaman: float = 4.0) -> SondaSonucu:
    def istek(yol: str, yontem: str = "GET") -> tuple[int, dict, bytes]:
        s = _baglan(ip, port, zaman)
        if not s:
            return 0, {}, b""
        with s:
            s.sendall(f"{yontem} {yol} HTTP/1.1\r\nHost: {ip}\r\nUser-Agent: Mozilla/5.0\r\n"
                      f"Connection: close\r\n\r\n".encode())
            ham = _oku(s, zaman, 65536)
        bas, _, govde = ham.partition(b"\r\n\r\n")
        satirlar = bas.decode(errors="replace").split("\r\n")
        try:
            durum = int(satirlar[0].split()[1])
        except (IndexError, ValueError):
            durum = -1
        basliklar = {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in satirlar[1:])}
        return durum, basliklar, govde

    d1, b1, g1 = istek("/")
    if d1 == 0:
        return SondaSonucu("http", port, False)
    sonuc = SondaSonucu("http", port, True, tanim=f"{d1} {b1.get('server', '?')}")
    d2, _, g2 = istek(f"/nahkog-{int(time.time())}-yok.php")
    if d2 == 200 and g1 == g2:
        sonuc.ipuclari.append(Ipucu(45, "Var olmayan bir yol da aynı sayfayı 200 ile döndürüyor; "
                                        "sunucu yol ayrımı yapmıyor.",
                                    "Bilinmeyen yollara gerçekçi bir 404 sayfası döndürün."))
    elif d2 == 404:
        sonuc.ipuclari.append(Ipucu(-15, "Bilinmeyen yola 404 döndü."))
    if "date" not in b1:
        sonuc.ipuclari.append(Ipucu(40, f"'{b1.get('server', 'sunucu')}' diyor ama Date başlığı yok; "
                                        "nginx/Apache/IIS her yanıta Date ekler (RFC 9110 §6.6.1).",
                                    "Date başlığını ekleyin."))
    else:
        sonuc.ipuclari.append(Ipucu(-10, "Date başlığı var."))
    d3, b3, _ = istek("/", "HEAD")
    if d3 == 200 and "nginx" in b1.get("server", "") and b3.get("content-length") != b1.get("content-length"):
        sonuc.ipuclari.append(Ipucu(15, "HEAD ve GET tutarsız uzunluk bildiriyor."))
    d4, _, _ = istek("/", "BREW")
    if d4 == 200:
        sonuc.ipuclari.append(Ipucu(30, "Uydurma 'BREW' yöntemine bile 200 OK; gerçek sunucular 400/405/501 döner.",
                                    "Bilinmeyen HTTP yöntemlerine 405 döndürün."))
    return sonuc


# ------------------------------------------------------------------ Redis
def redis(ip: str, port: int, zaman: float = 4.0) -> SondaSonucu:
    s = _baglan(ip, port, zaman)
    if not s:
        return SondaSonucu("redis", port, False)
    sonuc = SondaSonucu("redis", port, True)
    with s:
        s.sendall(b"PING\r\n")
        ping = _oku(s, 2.0, 512)
        sonuc.tanim = ping.strip().decode(errors="replace")[:60]
        if ping.startswith(b"+PONG"):
            sonuc.ipuclari.append(Ipucu(-20, "PING'e PONG: parolasız gerçek Redis (bu da ayrı bir güvenlik sorunu!)."))
            return sonuc
        # Gerçek Redis, kimlik doğrulanmamış istemcinin QUIT komutuna da +OK der ve bağlantıyı kapatır.
        s.sendall(b"QUIT\r\n")
        quit_ = _oku(s, 2.0, 512)
    if quit_.startswith(b"+OK"):
        sonuc.ipuclari.append(Ipucu(-35, "Kimlik doğrulanmadan QUIT'e +OK verdi (gerçek Redis davranışı)."))
    elif quit_.startswith(b"-NOAUTH"):
        sonuc.ipuclari.append(Ipucu(55, "QUIT komutuna bile -NOAUTH: gerçek Redis QUIT'i kimlik doğrulamadan önce de "
                                        "kabul eder. Taklitçi her komuta aynı cevabı veriyor.",
                                    "AUTH, QUIT, HELLO ve PING için Redis'in gerçek cevaplarını taklit edin."))
    return sonuc


# ------------------------------------------------------------------ Telnet
def telnet(ip: str, port: int, zaman: float = 4.0) -> SondaSonucu:
    s = _baglan(ip, port, zaman)
    if not s:
        return SondaSonucu("telnet", port, False)
    sonuc = SondaSonucu("telnet", port, True)
    with s:
        ilk = _oku(s, 2.5, 2048)
        metin = bytes(b for b in ilk if b < 0xF0).decode(errors="replace")
        sonuc.tanim = next((l.strip() for l in metin.splitlines() if len(l.strip()) > 8), metin.strip())[:60]
        if b"\xff" in ilk[:16]:
            sonuc.ipuclari.append(Ipucu(-30, "Bağlantının başında IAC seçenek görüşmesi (0xFF) var; "
                                             "gerçek telnetd/BusyBox davranışı (RFC 854)."))
        else:
            sonuc.ipuclari.append(Ipucu(35, "Hiç IAC seçenek görüşmesi yapmadan doğrudan 'login:' yazdı.",
                                        "Bağlantı başında DO/WILL ECHO, SUPPRESS-GO-AHEAD görüşmesi gönderin."))
        if b"login" in ilk.lower():
            sureler = []
            for _ in range(1):
                s.sendall(b"nahkog\r\nnahkog\r\n")
                t0 = time.monotonic()
                cevap = _oku(s, 5.0, 1024)
                sureler.append(time.monotonic() - t0)
            if cevap and abs(sureler[0] - round(sureler[0])) < 0.05 and round(sureler[0]) >= 1:
                sonuc.ipuclari.append(Ipucu(15, f"Hatalı girişten sonra tam {round(sureler[0])} saniyelik "
                                                "kusursuz yuvarlak bir bekleme; gerçek PAM gecikmesi rastgeledir.",
                                            "Bekleme süresine rastgelelik (jitter) ekleyin."))
    return sonuc


# ------------------------------------------------------------------ RDP
def rdp(ip: str, port: int, zaman: float = 4.0) -> SondaSonucu:
    s = _baglan(ip, port, zaman)
    if not s:
        return SondaSonucu("rdp", port, False)
    sonuc = SondaSonucu("rdp", port, True)
    # TPKT + X.224 Connection Request + RDP Negotiation Request (TLS|CredSSP)
    cookie = b"Cookie: mstshash=nahkog\r\n"
    neg = bytes([0x01, 0x00, 0x08, 0x00, 0x03, 0x00, 0x00, 0x00])
    x224 = bytes([6 + len(cookie) + len(neg), 0xE0, 0, 0, 0, 0, 0]) + cookie + neg
    tpkt = bytes([3, 0]) + struct.pack(">H", 4 + len(x224)) + x224
    with s:
        s.sendall(tpkt)
        cevap = _oku(s, 3.0, 512)
    if len(cevap) >= 6 and cevap[0] == 3 and (cevap[5] & 0xF0) == 0xD0:
        sonuc.tanim = "X.224 Connection Confirm"
        sonuc.ipuclari.append(Ipucu(-40, "Geçerli bir X.224 Connection Confirm döndü (gerçek RDP yığını)."))
    else:
        sonuc.ipuclari.append(Ipucu(50, "RDP bağlantı isteğine X.224 Connection Confirm vermedi"
                                        + (" (bağlantıyı sessizce kapattı)." if not cevap else f": {cevap[:16]!r}."),
                                    "En azından X.224 Connection Confirm + RDP_NEG_RSP gönderin."))
    return sonuc


SONDALAR = {"ssh": ssh, "http": http, "redis": redis, "telnet": telnet, "rdp": rdp}
VARSAYILAN = {22: "ssh", 2222: "ssh", 23: "telnet", 2323: "telnet", 80: "http", 8080: "http",
              6379: "redis", 3389: "rdp"}
