"""Gökhan'ın sahte kapıları (düşük etkileşimli bal küpü).

Her kapı gerçek bir servisin ilk birkaç baytını taklit eder; saldırganın
araçları (nmap, hydra, redis-cli, tarayıcı) gerçek servisle konuştuğunu sanır.
Hiçbir kapı gerçek bir kabuk ya da veri vermez; giriş her zaman başarısız olur.

SSH kapısı isteğe bağlı 'katran çukuru' (tarpit) modundadır: endlessh gibi,
SSH sürüm satırından önce sonsuz ve yavaş rastgele satırlar gönderir.
Saldırganın aracı saatlerce bekler; bu sırada onun kaynağı harcanır, sizinki değil.
"""

from __future__ import annotations

import asyncio
import random
import time
from urllib.parse import parse_qs

from .karar import Karar, Olay
from .persona import KULLANICI, Yem, yem_bul

SSH_SURUM = b"SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.10\r\n"
PANEL_HTML = """<!doctype html><html lang="tr"><head><meta charset="utf-8">
<title>{sirket} | Yönetim Paneli</title></head><body style="font-family:sans-serif;max-width:340px;margin:80px auto">
<h2>{sirket}</h2><p>Sistem Yönetim Paneli v3.4</p>
<form method="post" action="/giris"><input name="kullanici" placeholder="Kullanıcı adı"><br><br>
<input name="parola" type="password" placeholder="Parola"><br><br><button>Giriş</button></form>
<p style="color:#888;font-size:12px">Sorun yaşarsanız: {kullanici}</p>{hata}</body></html>"""


class Tuzak:
    def __init__(self, karar: Karar, yemler: list[Yem], sirket: str = "Şirket",
                 katran: bool = False, katran_aralik: float = 10.0):
        self.karar, self.yemler, self.sirket = karar, yemler, sirket
        self.katran, self.katran_aralik = katran, katran_aralik
        self.sunucular: list[asyncio.base_events.Server] = []

    # ---------------------------------------------------------------- ortak
    def _olay(self, ip: str, kapi: str, tur: str, **ayrinti) -> None:
        self.karar.isle(Olay(time.time(), ip, kapi, tur, ayrinti))

    def _giris(self, ip: str, kapi: str, kullanici: str, *degerler: str) -> None:
        y = yem_bul(self.yemler, *degerler)
        if y:
            self._olay(ip, kapi, "yem_kullanildi", kullanici=kullanici, yem_kimlik=y.kimlik,
                       yem_dosya=y.dosya, yem_konum=y.konum)
        else:
            self._olay(ip, kapi, "giris_denemesi", kullanici=kullanici,
                       parola=next((d for d in degerler if d), ""))

    @staticmethod
    def _ip(w: asyncio.StreamWriter) -> str:
        return (w.get_extra_info("peername") or ("?", 0))[0]

    # ---------------------------------------------------------------- SSH
    async def ssh(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        ip = self._ip(w)
        try:
            if self.katran:
                self._olay(ip, "ssh", "temas", mod="katran çukuru")
                while True:  # RFC 4253 §4.2: sürüm satırından önce başka satırlar gönderilebilir
                    w.write(f"{random.getrandbits(64):x}\r\n".encode())
                    await w.drain()
                    await asyncio.sleep(self.katran_aralik)
            w.write(SSH_SURUM)
            await w.drain()
            istemci = (await asyncio.wait_for(r.readline(), 10)).decode(errors="replace").strip()
            self._olay(ip, "ssh", "temas", istemci=istemci[:80])
            # Düz metin 'basit kimlik' satırı: demo istemcisi ve elle deneme için.
            # Gerçek SSH istemcileri burada anahtar değişimine geçer ve bağlantı kapanır.
            satir = (await asyncio.wait_for(r.readline(), 10)).decode(errors="replace").strip()
            if satir.startswith("AUTH "):
                _, kullanici, parola = (satir.split(" ", 2) + ["", ""])[:3]
                self._giris(ip, "ssh", kullanici, parola)
                w.write(b"Permission denied (publickey,password).\r\n")
        except (asyncio.TimeoutError, ConnectionError):
            pass
        finally:
            w.close()

    # ---------------------------------------------------------------- Telnet
    async def telnet(self, r, w) -> None:
        ip = self._ip(w)
        self._olay(ip, "telnet", "temas")
        try:
            w.write(f"\r\n{self.sirket} - Yetkisiz erişim yasaktır.\r\nlogin: ".encode())
            await w.drain()
            kullanici = (await asyncio.wait_for(r.readline(), 20)).decode(errors="replace").strip()
            w.write(b"Password: ")
            await w.drain()
            parola = (await asyncio.wait_for(r.readline(), 20)).decode(errors="replace").strip()
            self._giris(ip, "telnet", kullanici, parola)
            await asyncio.sleep(2)
            w.write(b"\r\nLogin incorrect\r\n")
            await w.drain()
        except (asyncio.TimeoutError, ConnectionError):
            pass
        finally:
            w.close()

    # ---------------------------------------------------------------- Redis
    async def redis(self, r, w) -> None:
        ip = self._ip(w)
        self._olay(ip, "redis", "temas")
        try:
            for _ in range(20):
                satir = await asyncio.wait_for(r.readline(), 20)
                if not satir:
                    break
                parcalar = satir.decode(errors="replace").strip().split()
                if satir.startswith(b"*"):  # RESP dizisi: *2\r\n$4\r\nAUTH\r\n$..\r\nparola
                    n = int(satir[1:])
                    parcalar = []
                    for _ in range(n):
                        await r.readline()
                        parcalar.append((await r.readline()).decode(errors="replace").strip())
                if parcalar and parcalar[0].upper() == "AUTH":
                    self._giris(ip, "redis", parcalar[1] if len(parcalar) > 2 else "default", *parcalar[1:])
                    w.write(b"-WRONGPASS invalid username-password pair or user is disabled.\r\n")
                else:
                    w.write(b"-NOAUTH Authentication required.\r\n")
                await w.drain()
        except (asyncio.TimeoutError, ConnectionError, ValueError):
            pass
        finally:
            w.close()

    # ---------------------------------------------------------------- Web panel
    async def panel(self, r, w) -> None:
        ip = self._ip(w)
        try:
            ilk = (await asyncio.wait_for(r.readline(), 10)).decode(errors="replace")
            basliklar = {}
            while (s := (await r.readline()).decode(errors="replace").strip()):
                k, _, v = s.partition(":")
                basliklar[k.lower()] = v.strip()
            yontem, yol = (ilk.split() + ["", ""])[:2]
            govde = ""
            if yontem == "POST":
                govde = (await r.readexactly(int(basliklar.get("content-length", 0)))).decode(errors="replace")
            anahtar = basliklar.get("x-api-key", "") or basliklar.get("authorization", "").removeprefix("Bearer ")
            hata = ""
            if yontem == "POST" and yol.startswith("/giris"):
                f = {k: v[0] for k, v in parse_qs(govde).items()}
                self._giris(ip, "panel", f.get("kullanici", ""), f.get("parola", ""))
                hata = '<p style="color:#c00">Kullanıcı adı veya parola hatalı.</p>'
            elif anahtar:
                self._giris(ip, "panel-api", "api", anahtar)
            else:
                self._olay(ip, "panel", "temas", yol=yol[:60], ajan=basliklar.get("user-agent", "")[:60])
            html = PANEL_HTML.format(sirket=self.sirket, kullanici=KULLANICI, hata=hata).encode()
            w.write(b"HTTP/1.1 200 OK\r\nServer: nginx/1.18.0 (Ubuntu)\r\n"
                    b"Content-Type: text/html; charset=utf-8\r\nContent-Length: "
                    + str(len(html)).encode() + b"\r\nConnection: close\r\n\r\n" + html)
            await w.drain()
        except (asyncio.TimeoutError, ConnectionError, asyncio.IncompleteReadError, ValueError):
            pass
        finally:
            w.close()

    # ---------------------------------------------------------------- RDP
    async def rdp(self, r, w) -> None:
        ip = self._ip(w)
        try:
            veri = await asyncio.wait_for(r.read(512), 10)
            # X.224 Connection Request içindeki "Cookie: mstshash=KULLANICI" çoğu araçta bulunur
            kullanici = ""
            if b"mstshash=" in veri:
                kullanici = veri.split(b"mstshash=", 1)[1].split(b"\r\n")[0].decode(errors="replace")
            self._olay(ip, "rdp", "temas", **({"kullanici": kullanici} if kullanici else {}))
        except (asyncio.TimeoutError, ConnectionError):
            pass
        finally:
            w.close()

    # ---------------------------------------------------------------- başlat
    async def baslat(self, kapilar: dict[str, int], adres: str = "0.0.0.0") -> dict[str, int]:
        acik = {}
        for ad, port in kapilar.items():
            s = await asyncio.start_server(getattr(self, ad.replace("-", "_")), adres, port)
            self.sunucular.append(s)
            acik[ad] = s.sockets[0].getsockname()[1]
        return acik

    def kapat(self) -> None:
        for s in self.sunucular:
            s.close()
