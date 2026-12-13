# 🐦 Çobanaldatan

> *"Yeryüzündeki her güvenlik duvarı 53 numaralı portu açık tutar. Kapatamayacakları tek kapı odur."*
> — Ece, 5. gün · *Görünmeyen Duvarlar*, Perde 3

**DNS tüneli dedektörü ve adli çözücü.** Bir pcap ya da DNS kaydı verirsin. Çobanaldatan port 53'ün içine gizlenmiş veri kaçırma trafiğini bulur, **kaçırılan veriyi geri çözer** ve onu engelleyecek **Cloudflare Gateway DNS kurallarını** üretir.

İstinye Üniversitesi · Bilişim Güvenliği Teknolojisi · **BGT207 Güvenlik Duvarı Çözümleri** dersindeki *"Görünmeyen Duvarlar"* sunumunun **Bölüm II · Perde 3: DNS Tüneli** konusu üzerine geliştirildi.

### Neden bu isim?

Sunumdaki fidye yazılımı çetesinin alan adı `nightjar.example`. **Nightjar**, Türkçede **çobanaldatan kuşu**. Gece uçar, tüyleri ortama karışır, gündüz dalın üstünde yatsa bile görünmez. DNS tüneli de böyle çalışır: Güvenlik duvarının gözü önünden, herkesin kullandığı bir protokolün içinde geçer. Bu araç, o kuşu görmeye çalışır.

---

## Problem: Duvar neden görmüyor?

Klasik güvenlik duvarı **port ve protokole** bakar. DNS (UDP/53) olmadan internet çalışmadığı için bu port her yerde açıktır. Saldırgan veriyi, kendi alan adına gönderdiği sorguların **alt alan adına** kodlar:

```
kfje6rsfknju6urajbhuyrcjjzdsaljai5evutcjbizdamrweb.0000.nightjar.example
└────────────────── base32 kodlu veri ─────────────┘ └sıra┘ └ çetenin alanı ┘
```

Şirketin DNS sunucusu bu adı bilmez ve sorguyu `nightjar.example`'ın yetkili sunucusuna, yani **doğrudan saldırgana** iletir. Duvarın gözünde bu normal bir DNS sorgusudur. Ece'nin dediği gibi: *"Gigabaytlar aktı. Kimse görmedi."*

## Çözüm: Kuşu nasıl görürüz?

Normal bir alan adına gün boyunca az sayıda, kısa ve anlamlı alt alan sorulur (`www`, `mail`, `obs`). Tünelde ise **her sorgu yeni, uzun ve rastgele görünen** bir alt alandır, çünkü taşınan veri alt alanın kendisidir. Çobanaldatan her kayıtlı alan adı (eTLD+1, `edu.tr`/`com.tr` farkında) için şu işaretleri puanlar:

| İşaret | Normal | Tünel | Puan |
|---|---|---|---|
| En uzun etiketin ortalama uzunluğu | 3–10 | 30–63 | +30 |
| **Shannon entropisi** (bit/karakter) | < 3 | > 4 (base32 tavanı 5) | +25 |
| Farklı alt alan sayısı | birkaç | yüzlerce | +25 |
| Benzersiz alt alan / sorgu oranı | düşük (önbellek tutar) | ≈ 1 | +10 |
| TXT / NULL sorgu oranı | çok düşük | yüksek | +10 |

`≥ 60` → **TÜNEL**, `35–59` → **İZLE**.

$$H = -\sum_{c} p(c)\,\log_2 p(c)$$

## Hızlı başlangıç: Perde 3'ü kendin oyna

Sadece Python 3.10+ gerekir. Ek bağımlılık yok, pcap ayrıştırıcı bile `struct` ile elle yazıldı.

```bash
git clone https://github.com/Pireburak/cobanaldatan.git && cd cobanaldatan

# 1) Laboratuvar trafiği üret: 600 normal ofis sorgusu + Ece'nin tüneli.
#    Ağa tek paket gitmez, sadece dosyaya yazılır. Wireshark'ta da açabilirsin.
python -m cobanaldatan lab ornekler/perde3.pcap

# 2) Kuşu yakala, kaçanı çöz, kuralı üret
python -m cobanaldatan tara ornekler/perde3.pcap --coz --kurallar gateway.json
```

### Çıktı

```
🐦 Çobanaldatan 0.1.0 — 628 DNS sorgusu, 15 alan adı

PUAN  KARAR    SORGU   ALT ETİKET ENTROPİ  ALAN
  75  TÜNEL       28    25   49.0    4.39  nightjar.example
   0  normal      90     3    4.7    2.19  qrofessor.example
   0  normal      73     2    3.0    0.79  istinye.edu.tr
   ...

🚨 nightjar.example  (puan 75/100)
   • ortalama en uzun etiket 49 karakter (normali < 15)
   • entropi 4.39 bit/karakter → kodlanmış veri gibi
   • 25 farklı alt alan
   • sorguların %50'i TXT/NULL (veri taşımaya elverişli)
   • istemci(ler): 10.20.0.66 (28)
   • tahmini sızan veri: ≈ 827 bayt
   • 🔓 25 parça base32 olarak çözüldü. İlk satırlar:
       │ QROFESSOR HOLDING - GIZLI
       │ 2026 Q4 Finans Raporu
       │ Liman genisleme butcesi: 48.000.000 TL
       │ VPN yonetici: admin@qrofessor.example

🛡️  Cloudflare Gateway kuralları yazıldı: gateway.json
```

Olay müdahalesinde üç soruya birden cevap verir: **Kim?** (10.20.0.66), **ne zaman?** ve **ne gitti?** (finans raporu).

## Duvarı kur: Cloudflare Gateway

Sunumdaki slayt 22: *"Alan adı çözülmezse tünel açılmaz. Bağlantıdan önce engelle."* `--kurallar` çıktısı, Gateway API'sine doğrudan gönderilebilir:

```json
{
  "name": "Cobanaldatan - DNS tuneli engelle: nightjar.example",
  "action": "block",
  "filters": ["dns"],
  "traffic": "dns.fqdn matches \".*\\.nightjar\\.example\" or dns.fqdn == \"nightjar.example\""
}
```

```bash
curl -X POST "https://api.cloudflare.com/client/v4/accounts/$CF_ACCOUNT_ID/gateway/rules" \
  -H "Authorization: Bearer $CF_API_TOKEN" -H "Content-Type: application/json" \
  -d @<(jq '.[0]' gateway.json)
```

Önce `--gozlem` ile **allow + kayıt** modunda dene, yanlış pozitif yoksa `block`'a geç. Ardından `dig` ile engeli kanıtla ve Zero Trust → Insights → Logs → DNS query logs'ta kaydı gör (slayt 23).

## Girdi biçimleri

| Biçim | Nasıl elde edilir |
|---|---|
| `.pcap` (Ethernet, IPv4, VLAN destekli) | `tcpdump -i eth0 -w dns.pcap udp port 53` |
| Zeek `dns.log` | Zeek/Security Onion çıktısı, otomatik algılanır |
| Düz metin `zaman istemci ad [tür]` | Pi-hole, BIND query log vb. küçük bir dönüştürmeyle |

`pcapng` için: `editcap -F pcap girdi.pcapng cikti.pcap`

## Sınırlar (dürüst olalım)

- **Şifreli tünel:** Veri önce şifrelenirse çözücü içeriği okuyamaz. Ama dedektör yine yakalar, çünkü entropi ve uzunluk değişmez. Araç bu durumda *"çözülemedi, yine de sızıntı!"* der.
- **DoH / DoT:** DNS, HTTPS (443) veya DoT (853) üzerinden giderse pcap'te görünmez. Çözüm: şirket cihazlarında yalnızca Gateway resolver'a izin ver ve dış DoH'yi HTTP politikasıyla engelle.
- **"Düşük ve yavaş" tünel:** Saldırgan günde birkaç sorgu gönderirse benzersiz alt alan eşiği geç dolar. Daha uzun zaman pencereleriyle analiz et.
- **Yanlış pozitifler:** Bazı CDN ve antivirüs servisleri (ör. `*.sophosxl.net`, `*.mcafee.com`) DNS'i meşru veri kanalı olarak kullanır. `--izinli izinli.txt` ile beyaz listeye al.

## Testler

```bash
python -m unittest -v
```

Lab pcap'i üretip okuma, tünel tespiti, **kaçan verinin bayt bayt aynı geri çözülmesi**, hex kodlu tünel, Zeek ayrıştırma ve Gateway kuralı üretimi test edilir.

## Proje yapısı

```
cobanaldatan/
├── okuyucu.py   # pcap (elle struct ile) / Zeek / düz kayıt ayrıştırıcı
├── analiz.py    # eTLD+1 gruplama, Shannon entropisi, şüphe puanı
├── cozucu.py    # adli analiz: parçaları sırala, base32/hex/base64 çöz
├── kural.py     # Cloudflare Gateway DNS kuralı üretici
├── lab.py       # Perde 3'ü canlandıran sentetik pcap (ağa paket göndermez)
└── cli.py
```

## Etik not

Bu bir **savunma** aracıdır: Yalnızca sahibi olduğun ya da izlemeye yetkili olduğun ağların kayıtlarını analiz et. Sunumdaki tartışma burada da geçerli: *Görünürlük mü, mahremiyet mi?* DNS kayıtları çalışanların gezinme geçmişini içerir. KVKK kapsamında saklama süresi ve erişim yetkisi belirlenmeden toplanmamalıdır. Lab modülündeki "gizli rapor" ve IBAN tamamen sahtedir.

---

**Burak Özdemir** · İstinye Üniversitesi, Bilişim Güvenliği Teknolojisi · [@Pireburak](https://github.com/Pireburak)
Kaynak: Öğr. Gör. Keyvan Arasteh, *Görünmeyen Duvarlar* (BGT207, 11.12.2026)

Lisans: MIT
