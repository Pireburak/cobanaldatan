# 🪞 Nahkög

> **Gökhan'ın tersi.** Karşımdaki gerçek bir sunucu mu, yoksa biri beni mi bekliyor?

**Nahkög**, bir makinedeki servisleri yoklayıp onun **bal küpü (honeypot)** olma olasılığını hesaplayan bir araçtır. Adını tersinden okuyun: kardeş projesi **[Gökhan](../README.md)** (aynı depoda)'ın tam karşısında durur.

| | Gökhan 🎭 | Nahkög 🪞 |
|---|---|---|
| Rol | Mavi takım: tuzak kurar | Kırmızı takım: tuzağı fark etmeye çalışır |
| Soru | "Kim kapımı çalıyor?" | "Bu kapının arkasında gerçekten biri var mı?" |
| Çıktı | Saldırgan IP'si, sızan yem, duvar kuralı | Bal küpü olasılığı + tuzağı ele veren ipuçları |

**Asıl kullanım alanı: kendi tuzağınızı sınamak.** Bir bal küpünün değeri inandırıcılığına bağlıdır. Saldırgan tuzağı fark ederse hiç dokunmaz ve tuzak işe yaramaz. Nahkög, bal küpünüzü saldırganın gözüyle test eder ve **her ipucu için nasıl kapatılacağını** söyler.

İstinye Üniversitesi · Bilişim Güvenliği Teknolojisi · **BGT207 Güvenlik Duvarı Çözümleri** dersi için geliştirildi.

---

## Fikir: Taklidin bittiği yer

Düşük etkileşimli bal küpleri bir servisin **sadece ilk birkaç baytını** taklit eder. Gerçek yazılım ise protokolün tamamını konuşur. Nahkög, gerçek yazılımın **her zaman** yaptığı ama taklitçinin genelde unuttuğu küçük ayrıntılara bakar:

| Servis | Sonda | Gerçek yazılım | Tipik bal küpü |
|---|---|---|---|
| **SSH** | Sürüm satırından sonra ne geliyor? | İkili `SSH_MSG_KEXINIT` paketi (RFC 4253 §7.1) | Hiçbir şey ya da düz metin |
| **SSH** | Sürüm satırı geliyor mu? | Hemen | Sonsuz rastgele satır (katran çukuru) |
| **Redis** | Kimlik doğrulamadan `QUIT` | `+OK`, bağlantıyı kapatır | Her komuta `-NOAUTH` |
| **HTTP** | Var olmayan bir yol | `404` | Aynı sayfa, `200` |
| **HTTP** | `Date` başlığı | nginx/Apache/IIS her zaman ekler (RFC 9110) | Yok |
| **HTTP** | Uydurma `BREW` yöntemi | `400` / `405` / `501` | `200 OK` |
| **Telnet** | İlk baytlar | IAC seçenek görüşmesi `0xFF…` (RFC 854) | Doğrudan `login:` |
| **Telnet** | Hatalı girişten sonra bekleme | Rastgele | Tam yuvarlak saniye |
| **RDP** | X.224 Connection Request | X.224 Connection Confirm `0xD0` | Sessizce kapatır |

Bunlara ek olarak **makine düzeyinde** iki çapraz kontrol yapılır:

- **İşletim sistemi çelişkisi:** SSH "Ubuntu" diyor ama aynı IP'de Windows RDP açık.
- **Fazla cömertlik:** Aynı makinede SSH, Telnet, Redis, RDP ve bir panel aynı anda açık. Gerçek sunucular genelde 1-3 servis çalıştırır.

Her ipucunun bir ağırlığı var: pozitif ağırlık tuzağa, negatif ağırlık gerçekliğe işaret eder. Toplam puan lojistik fonksiyonla olasılığa çevrilir: `P = 1 / (1 + e^(−puan/50))`.

## Kullanım

Sadece Python 3.10+ standart kütüphanesi gerekir, ek bağımlılık yok.

```bash
git clone https://github.com/Pireburak/cobanaldatan.git gokhan && cd gokhan

# Varsayılan portlar: 22, 2222, 23, 2323, 80, 8080, 6379, 3389
python -m nahkog tara 10.0.0.50 --yetkim-var

# Belirli portlar ve servisler
python -m nahkog tara 10.0.0.50 -p 2222:ssh -p 8080:http --yetkim-var

# JSON çıktı (CI'da "tuzağımız yeterince inandırıcı mı?" kontrolü için)
python -m nahkog tara 10.0.0.50 --yetkim-var --json
```

## Gökhan vs. Nahkög: gerçek sonuçlar

Gökhan'ı başlatıp Nahkög'ü karşısına koyduk. Karşılaştırma için aynı testi **gerçek Redis 7**, **Python http.server** ve **gerçek bir SSH sunucusu (AsyncSSH)** üzerinde de yaptık.

### Gökhan'a karşı

```
🪞 Nahkög — 127.0.0.1

  ssh    :12222  SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.10
     🪤  +55  Sürüm satırını gönderdi ama ardından KEXINIT paketi göndermedi
  telnet :12323  Liman Lojistik - Yetkisiz erişim yasaktır.
     🪤  +35  Hiç IAC seçenek görüşmesi yapmadan doğrudan 'login:' yazdı.
  redis  :16379  -NOAUTH Authentication required.
     🪤  +55  QUIT komutuna bile -NOAUTH
  http   :18080  200 nginx/1.18.0 (Ubuntu)
     🪤  +45  Var olmayan bir yol da aynı sayfayı 200 ile döndürüyor
     🪤  +40  'nginx/1.18.0 (Ubuntu)' diyor ama Date başlığı yok
     🪤  +30  Uydurma 'BREW' yöntemine bile 200 OK
  rdp    :13389
     🪤  +50  RDP bağlantı isteğine X.224 Connection Confirm vermedi
  makine
     🪤  +25  İşletim sistemi çelişkisi: Ubuntu SSH + Windows RDP
     🪤  +20  Aynı makinede 5 farklı türde yönetim servisi açık

  Bal küpü olasılığı: ████████████████████ %100  (puan +355)
  Karar: BÜYÜK OLASILIKLA BAL KÜPÜ

  🛠  Bu senin tuzağınsa, daha inandırıcı yapmak için:
     • Sürüm satırından sonra en azından geçerli bir KEXINIT gönderin.
     • AUTH, QUIT, HELLO ve PING için Redis'in gerçek cevaplarını taklit edin.
     • Bilinmeyen yollara gerçekçi bir 404 sayfası döndürün.
     ...
```

### Gerçek servislere karşı

```
  redis  :26379  -NOAUTH Authentication required.          (gerçek Redis 7, parolalı)
     ✅  -35  Kimlik doğrulanmadan QUIT'e +OK verdi (gerçek Redis davranışı).
  http   :28080  200 SimpleHTTP/0.6 Python/3.13
     ✅  -15  Bilinmeyen yola 404 döndü.
     ✅  -10  Date başlığı var.
  Bal küpü olasılığı: █████░░░░░░░░░░░░░░░ %23  → GERÇEK GÖRÜNÜYOR

  ssh    :32222  SSH-2.0-AsyncSSH_2.24.2
     ✅  -50  Sürüm değişiminden sonra geçerli bir SSH_MSG_KEXINIT paketi geldi.
  Bal küpü olasılığı: █████░░░░░░░░░░░░░░░ %27  → MUHTEMELEN GERÇEK
```

Dikkat: Gerçek Redis de parolalı olduğu için ilk satırda aynı `-NOAUTH` cevabını veriyor. Banner'a bakan bir araç ikisini ayıramaz. Fark yalnızca **ikinci adımda** ortaya çıkıyor.

## Gökhan ↔ Nahkög döngüsü

İki proje birlikte bir **mor takım (purple team)** döngüsü oluşturur:

```
   Gökhan tuzak kurar ──► Nahkög sınar ──► ipuçları + düzeltme önerileri
          ▲                                         │
          └──────────── Gökhan'ı iyileştir ◄────────┘
```

Testlerdeki `gercekci` sahte servisler, Nahkög'ün önerdiği düzeltmelerin uygulanmış halidir: KEXINIT gönderen SSH, IAC görüşmesi yapan telnet, `QUIT`'e `+OK` diyen Redis, `Date` ve `404` veren HTTP, X.224 Confirm veren RDP. Nahkög bunları gerçek olarak sınıflandırır. Yani öneriler gerçekten işe yarıyor.

## Etik ve yasal uyarı

- `--yetkim-var` bayrağı olmadan çalışmaz. **Yalnızca kendi sistemlerinizde** veya yazılı izinle kullanın. İzinsiz tarama 5237 sayılı TCK m.243 kapsamında suç olabilir.
- Nahkög hiçbir servise giriş yapmaz, parola denemez, açık sömürmez. Her servise birkaç zararsız protokol mesajı gönderir. Telnet sondası tek bir bilinçli hatalı giriş (`nahkog/nahkog`) dener.
- Bal küpü tespit teknikleri akademik literatürde ve açık kaynakta zaten bilinir (ör. Shodan Honeyscore; Vetterl & Clayton, *"Bitter Harvest: Systematically Fingerprinting Low- and Medium-interaction Honeypots at Internet Scale"*, USENIX WOOT 2018). Bu proje onları savunmacının kendi tuzağını güçlendirmesi için bir araya getirir.

## Sınırlar

- Yalnızca **düşük etkileşimli** bal küplerini hedefler. Cowrie gibi orta/yüksek etkileşimli bal küpleri gerçek bir SSH yığını kullandığı için KEXINIT testini geçer. Onları ayırt etmek için oturum içi davranış analizi gerekir.
- Gerçek ama kötü yapılandırılmış ya da özel yazılmış servisler yanlış alarm üretebilir (ör. `Date` başlığı göndermeyen özel bir HTTP sunucusu). Karar bir **olasılıktır**, kesinlik değildir.
- Yalnızca IPv4, TCP.

## Testler

```bash
python -m unittest -v
```

İki sahte dünya (Gökhan benzeri `taklitci` ve kurallara uyan `gercekci`) kurulur. Nahkög'ün her servis için ikisini doğru ayırdığı, makine düzeyindeki kararı, katran çukuru tespitini ve kapalı portları doğru işlediği test edilir. `redis-server` kuruluysa gerçek Redis'e karşı da test edilir.

## Proje yapısı

```
nahkog/
├── sonda.py   # SSH, HTTP, Redis, Telnet, RDP protokol sondaları
├── karar.py   # ipuçlarını birleştirme, makine düzeyi kontroller, olasılık
└── cli.py     # tara komutu, rapor ve iyileştirme önerileri
```

---

**Burak Özdemir** · İstinye Üniversitesi, Bilişim Güvenliği Teknolojisi · [@Pireburak](https://github.com/Pireburak)

Lisans: MIT
