import tempfile
import unittest
from pathlib import Path

from cobanaldatan import analiz, cozucu, kural, lab, okuyucu
from cobanaldatan.okuyucu import Sorgu


class PcapUcdanUca(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.pcap = Path(cls.tmp.name) / "perde3.pcap"
        cls.bilgi = lab.pcap_uret(cls.pcap)
        cls.sorgular = okuyucu.oku(cls.pcap)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_pcap_tum_sorgulari_okur(self):
        self.assertEqual(len(self.sorgular), self.bilgi["toplam"])

    def test_tunel_yakalanir_normaller_temiz(self):
        b = {x.alan: x for x in analiz.analiz_et(self.sorgular)}
        self.assertEqual(b["nightjar.example"].karar, "TÜNEL")
        tuneller = [x.alan for x in b.values() if x.karar == "TÜNEL"]
        self.assertEqual(tuneller, ["nightjar.example"])

    def test_kacan_veri_geri_cozulur(self):
        c = cozucu.coz(self.sorgular, "nightjar.example")
        self.assertEqual(c["kodlama"], "base32")
        self.assertEqual(c["veri"].decode(), lab.GIZLI_RAPOR)

    def test_gateway_kurali(self):
        k = kural.gateway_kurallari(analiz.analiz_et(self.sorgular))
        self.assertEqual(k[0]["action"], "block")
        self.assertIn("nightjar", k[0]["traffic"])


class Birimler(unittest.TestCase):
    def test_kayitli_alan(self):
        self.assertEqual(analiz.kayitli_alan("obs.istinye.edu.tr"), "istinye.edu.tr")
        self.assertEqual(analiz.kayitli_alan("a.b.nightjar.example"), "nightjar.example")

    def test_entropi(self):
        self.assertEqual(analiz.entropi("aaaa"), 0)
        self.assertGreater(analiz.entropi("mfrgg2lom5sxe2lpnyqgczlu"), 3.5)

    def test_hex_tunel(self):
        veri = b"sifre=hunter2 kullanici=ece " * 8
        h = veri.hex()
        sorgular = [Sorgu(i, "10.0.0.5", f"{h[j:j+40]}.{i:x}.kotu.example", "A")
                    for i, j in enumerate(range(0, len(h), 40))]
        self.assertEqual(cozucu.coz(sorgular, "kotu.example")["veri"], veri)

    def test_zeek_okur(self):
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as f:
            f.write("#fields\tts\tuid\tid.orig_h\tquery\tqtype_name\n"
                    "1.0\tC1\t10.0.0.2\twww.istinye.edu.tr\tA\n")
        s = okuyucu.oku(f.name)
        self.assertEqual(s[0].ad, "www.istinye.edu.tr")


if __name__ == "__main__":
    unittest.main()
