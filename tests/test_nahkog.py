"""İki sahte dünya kurup Nahkög'ün onları ayırıp ayıramadığını test eder.

  taklitci : Gökhan gibi düşük etkileşimli bir bal küpü (ilk baytları taklit eder)
  gercekci : protokolün ilk adımlarını doğru konuşan servisler
             (Nahkög'ün "daha inandırıcı yap" önerilerinin uygulanmış hali)
"""

import shutil
import socket
import socketserver
import struct
import subprocess
import threading
import time
import unittest

from nahkog import sonda
from nahkog.karar import birlestir


class _Sunucu(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def _baslat(isleyici):
    class H(socketserver.BaseRequestHandler):
        def handle(self):
            try:
                isleyici(self.request)
            except OSError:
                pass
    s = _Sunucu(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, s.server_address[1]


def _satir(c):
    v = b""
    while not v.endswith(b"\n"):
        b = c.recv(1)
        if not b:
            break
        v += b
    return v


# ---------------------------------------------------------------- taklitçi (Gökhan benzeri)
def t_ssh(c):
    c.sendall(b"SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.10\r\n")
    _satir(c)
    time.sleep(3.5)


def t_http(c):
    c.recv(4096)
    g = b"<html>panel</html>"
    c.sendall(b"HTTP/1.1 200 OK\r\nServer: nginx/1.18.0 (Ubuntu)\r\nContent-Length: %d\r\n\r\n%s" % (len(g), g))


def t_redis(c):
    while (l := _satir(c)):
        c.sendall(b"-NOAUTH Authentication required.\r\n")


def t_telnet(c):
    c.sendall(b"\r\nYetkisiz erisim yasaktir.\r\nlogin: ")
    _satir(c); _satir(c)
    time.sleep(1.0)
    c.sendall(b"Login incorrect\r\n")


def t_rdp(c):
    c.recv(512)


# ---------------------------------------------------------------- gerçekçi
def g_ssh(c):
    c.sendall(b"SSH-2.0-OpenSSH_9.6p1 Ubuntu-3ubuntu13\r\n")
    _satir(c)
    yuk = bytes([20]) + bytes(16) + b"\x00" * 60
    dolgu = 8 - (len(yuk) + 5) % 8 + 8
    c.sendall(struct.pack(">IB", len(yuk) + dolgu + 1, dolgu) + yuk + bytes(dolgu))
    time.sleep(0.5)


def g_http(c):
    istek = c.recv(4096).split(b" ")
    yontem, yol = istek[0], istek[1]
    tarih = time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime()).encode()
    if yontem not in (b"GET", b"HEAD"):
        durum, g = b"405 Not Allowed", b"405"
    elif yol == b"/":
        durum, g = b"200 OK", b"<html>panel</html>"
    else:
        durum, g = b"404 Not Found", b"<html>404</html>"
    c.sendall(b"HTTP/1.1 %s\r\nServer: nginx\r\nDate: %s\r\nContent-Length: %d\r\n\r\n%s"
              % (durum, tarih, len(g), b"" if yontem == b"HEAD" else g))


def g_redis(c):
    while (l := _satir(c)):
        if l.upper().startswith(b"QUIT"):
            c.sendall(b"+OK\r\n")
            return
        c.sendall(b"-NOAUTH Authentication required.\r\n")


def g_telnet(c):
    c.sendall(b"\xff\xfb\x01\xff\xfb\x03\xff\xfd\x18Ubuntu 24.04 LTS\r\nsunucu login: ")
    time.sleep(0.3)


def g_rdp(c):
    c.recv(512)
    c.sendall(bytes([3, 0, 0, 19, 14, 0xD0, 0, 0, 0x12, 0x34, 0, 2, 0, 8, 0, 2, 0, 0, 0]))


class Ayrim(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sunucular = []
        cls.portlar = {}
        for dunya, f in (("taklitci", "t_"), ("gercekci", "g_")):
            for servis in ("ssh", "http", "redis", "telnet", "rdp"):
                s, p = _baslat(globals()[f + servis])
                cls.sunucular.append(s)
                cls.portlar[(dunya, servis)] = p

    @classmethod
    def tearDownClass(cls):
        for s in cls.sunucular:
            s.shutdown(); s.server_close()

    def _sonda(self, dunya, servis):
        return getattr(sonda, servis)("127.0.0.1", self.portlar[(dunya, servis)])

    def _puan(self, r):
        return sum(i.agirlik for i in r.ipuclari)

    def test_her_servis_ayri_ayri(self):
        for servis in ("ssh", "http", "redis", "telnet", "rdp"):
            with self.subTest(servis=servis):
                self.assertGreater(self._puan(self._sonda("taklitci", servis)), 0)
                self.assertLess(self._puan(self._sonda("gercekci", servis)), 0)

    def test_makine_karari(self):
        t = birlestir("t", [self._sonda("taklitci", s) for s in ("ssh", "http", "redis", "rdp")])
        g = birlestir("g", [self._sonda("gercekci", s) for s in ("ssh", "http")])
        self.assertGreaterEqual(t.olasilik, 0.8)
        self.assertLess(g.olasilik, 0.25)
        self.assertTrue(any("çelişkisi" in i.kanit for i in t.makine))

    def test_katran_cukuru(self):
        def katran(c):
            for _ in range(5):
                c.sendall(b"%x\r\n" % int(time.time() * 1e6))
                time.sleep(0.2)
        s, p = _baslat(katran)
        try:
            r = sonda.ssh("127.0.0.1", p, zaman=1.0)
            self.assertTrue(any("katran" in i.kanit for i in r.ipuclari))
        finally:
            s.shutdown(); s.server_close()

    def test_kapali_port(self):
        with socket.socket() as k:
            k.bind(("127.0.0.1", 0))
            p = k.getsockname()[1]
        self.assertFalse(sonda.redis("127.0.0.1", p, zaman=0.5).acik)


@unittest.skipUnless(shutil.which("redis-server"), "redis-server kurulu değil")
class GercekRedis(unittest.TestCase):
    def test_gercek_redis_gercek_gorunur(self):
        with socket.socket() as k:
            k.bind(("127.0.0.1", 0))
            p = k.getsockname()[1]
        proc = subprocess.Popen(["redis-server", "--port", str(p), "--requirepass", "x", "--save", ""],
                                stdout=subprocess.DEVNULL)
        try:
            time.sleep(0.5)
            r = sonda.redis("127.0.0.1", p)
            self.assertLess(sum(i.agirlik for i in r.ipuclari), 0)
        finally:
            proc.terminate()


if __name__ == "__main__":
    unittest.main()
