import asyncio
import tempfile
import unittest
from pathlib import Path

from gokhan import demo
from gokhan.karar import Duvar, Karar, Olay
from gokhan.persona import defter_oku, yem_bul, yemleri_uret, yemleri_yaz
from gokhan.tuzak import Tuzak

KONUM = {"notlar.txt": "dosya sunucusu", "prod.env": "GitHub", "ssh_config": "OneDrive"}


class Yemler(unittest.TestCase):
    def test_her_yem_benzersiz_ve_izlenebilir(self):
        y = yemleri_uret("Test AŞ", KONUM, tohum="t")
        self.assertEqual(len({x.parola for x in y}), 3)
        self.assertEqual(yem_bul(y, y[1].anahtar).dosya, "prod.env")
        self.assertIsNone(yem_bul(y, "admin123"))

    def test_defter_yaz_oku(self):
        d = Path(tempfile.mkdtemp())
        y = yemleri_uret("Test AŞ", KONUM, tohum="t")
        yemleri_yaz(d, "Test AŞ", "10.0.0.5", y)
        self.assertEqual(defter_oku(d / "_defter.json"), y)
        self.assertIn(y[1].anahtar, (d / "prod.env").read_text(encoding="utf-8"))


class Puanlama(unittest.TestCase):
    def _karar(self, **kw):
        return Karar(Duvar("nft", beyaz_liste=kw.get("beyaz", ())), bildir=lambda *_: None)

    def test_tek_temas_engellemez_iki_kapi_engeller(self):
        k = self._karar()
        k.isle(Olay(0, "203.0.113.9", "ssh", "temas"))
        self.assertNotIn("203.0.113.9", k.duvar.engellenenler)
        k.isle(Olay(1, "203.0.113.9", "redis", "temas"))
        self.assertIn("203.0.113.9", k.duvar.engellenenler)

    def test_yem_aninda_engeller(self):
        k = self._karar()
        k.isle(Olay(0, "203.0.113.7", "panel", "yem_kullanildi", {"yem_dosya": "x", "yem_konum": "y"}))
        self.assertIn("203.0.113.7", k.duvar.engellenenler)

    def test_beyaz_liste(self):
        k = self._karar(beyaz=("10.0.0.0/8",))
        k.isle(Olay(0, "10.1.2.3", "panel", "yem_kullanildi", {"yem_dosya": "x", "yem_konum": "y"}))
        self.assertEqual(k.duvar.engellenenler, {})

    def test_iptables_komutu(self):
        self.assertIn("-s 198.51.100.4 -j DROP", Duvar("iptables").komut("198.51.100.4"))


class Kapilar(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.y = yemleri_uret("Test AŞ", KONUM, tohum="t")
        self.k = Karar(Duvar(beyaz_liste=()), bildir=lambda *_: None)
        self.t = Tuzak(self.k, self.y, "Test AŞ", katran_aralik=0.05)
        self.p = await self.t.baslat({"ssh": 0, "telnet": 0, "redis": 0, "panel": 0, "rdp": 0}, "127.0.0.1")

    async def asyncTearDown(self):
        self.t.kapat()

    async def _gonder(self, port, veri, oku=True):
        r, w = await asyncio.open_connection("127.0.0.1", port)
        w.write(veri)
        await w.drain()
        cevap = await asyncio.wait_for(r.read(4096), 3) if oku else b""
        w.close()
        await asyncio.sleep(0.05)
        return cevap

    def _turler(self):
        return [o.tur for o in self.k.olaylar]

    async def test_panel_yem(self):
        g = f"kullanici=gokhan.yilmaz&parola={self.y[0].parola}".encode()
        html = await self._gonder(self.p["panel"], b"POST /giris HTTP/1.1\r\nContent-Length: "
                                  + str(len(g)).encode() + b"\r\n\r\n" + g)
        self.assertIn(b"Kullan\xc4\xb1c\xc4\xb1 ad\xc4\xb1 veya parola hatal\xc4\xb1", html)
        self.assertIn("yem_kullanildi", self._turler())
        self.assertEqual(self.k.olaylar[-1].ayrinti["yem_dosya"], "notlar.txt")

    async def test_redis_resp_auth(self):
        p = self.y[1].parola
        c = await self._gonder(self.p["redis"], f"*2\r\n$4\r\nAUTH\r\n${len(p)}\r\n{p}\r\n".encode())
        self.assertTrue(c.startswith(b"-WRONGPASS"))
        self.assertEqual(self.k.olaylar[-1].ayrinti["yem_dosya"], "prod.env")

    async def test_telnet_kaba_kuvvet(self):
        r, w = await asyncio.open_connection("127.0.0.1", self.p["telnet"])
        w.write(b"root\r\ntoor\r\n")
        await w.drain()
        await asyncio.sleep(0.3)
        w.close()
        self.assertIn("giris_denemesi", self._turler())

    async def test_ssh_surum_satiri(self):
        r, w = await asyncio.open_connection("127.0.0.1", self.p["ssh"])
        self.assertTrue((await r.readline()).startswith(b"SSH-2.0-OpenSSH"))
        w.close()

    async def test_katran_cukuru(self):
        self.t.katran = True
        r, w = await asyncio.open_connection("127.0.0.1", self.p["ssh"])
        satirlar = [await asyncio.wait_for(r.readline(), 1) for _ in range(3)]
        self.assertFalse(any(s.startswith(b"SSH-") for s in satirlar))
        w.close()


class GercekciMod(unittest.TestCase):
    """v2: Nahkög'ün bulduğu her ipucu kapatılmış olmalı."""

    def test_nahkog_v1_tuzak_v2_gercek_der(self):
        from nahkog import sonda
        from nahkog.karar import birlestir

        async def tara(gercekci, servisler):
            k = Karar(Duvar(beyaz_liste=()), bildir=lambda *_: None)
            t = Tuzak(k, yemleri_uret("Test", KONUM, tohum="t"), "Test", gercekci=gercekci)
            p = await t.baslat({s: 0 for s in servisler}, "127.0.0.1")
            ad = {"panel": "http"}
            sonuc = await asyncio.gather(*[asyncio.to_thread(getattr(sonda, ad.get(s, s)), "127.0.0.1", port)
                                           for s, port in p.items()])
            t.kapat()
            return sonuc

        tum = ["ssh", "telnet", "redis", "panel", "rdp"]
        v1 = asyncio.run(tara(False, tum))
        v2 = asyncio.run(tara(True, tum))
        for a, b in zip(v1, v2):
            with self.subTest(servis=a.servis):
                self.assertGreater(sum(i.agirlik for i in a.ipuclari), 0)
                self.assertLess(sum(i.agirlik for i in b.ipuclari), 0)
        self.assertGreaterEqual(birlestir("x", v1).olasilik, 0.8)

    def test_kexinit_gecerli(self):
        import struct
        from gokhan.tuzak import ssh_kexinit
        k = ssh_kexinit()
        uzunluk, dolgu = struct.unpack(">IB", k[:5])
        self.assertEqual(k[5], 20)
        self.assertEqual(len(k), uzunluk + 4)
        self.assertEqual(len(k) % 8, 0)
        self.assertGreaterEqual(dolgu, 4)


class Senaryo(unittest.TestCase):
    def test_once_saldiri_sonra_savunma(self):
        import contextlib, io
        from gokhan import senaryo
        with contextlib.redirect_stdout(io.StringIO()):
            v1, v2 = asyncio.run(senaryo.calistir())
        self.assertGreaterEqual(v1["olasilik"], 0.8)
        self.assertFalse(v1["saldirdi"])
        self.assertEqual(v1["yem"], {})
        self.assertLess(v2["olasilik"], 0.25)
        self.assertTrue(v2["saldirdi"])
        self.assertIn("kargo-api.env", v2["yem"])


class Demo(unittest.TestCase):
    def test_demo_uctan_uca(self):
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            k = asyncio.run(demo.calistir(hizli=True))
        dosyalar = {o.ayrinti["yem_dosya"] for o in k.olaylar if o.tur == "yem_kullanildi"}
        self.assertEqual(dosyalar, {"kargo-api.env", "gokhan_notlar.txt"})


if __name__ == "__main__":
    unittest.main()
