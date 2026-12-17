# 🎭 Gökhan

> **Şirkette Gökhan diye biri çalışmıyor. Ama saldırgan bunu bilmiyor.**

**Gökhan Yılmaz**, Kıdemli Sistem Yöneticisi. Parolasını bir not dosyasına yazmış, `.env` dosyasını yanlışlıkla GitHub'a göndermiş, SSH sunucusu, Redis'i ve bir yönetim paneli var.

Gökhan'ın kendisi yok. Tüm bunlar, saldırganı yakalamak için kurulmuş bir **aldatma (deception) sistemi**. Gerçek bir çalışanın Gökhan'ın kapısını çalması için hiçbir sebep olmadığından, çalan herkes ya bir saldırgandır ya da içeride bir sızıntı vardır.

İstinye Üniversitesi · Bilişim Güvenliği Teknolojisi · **BGT207 Güvenlik Duvarı Çözümleri** dersi için geliştirildi.

> **Bu depo iki aşamalı bir laboratuvar: önce saldırı, sonra savunma.**
> - 🪞 **[Nahkög](nahkog/README.md)** (`nahkog/`): Saldırganın aracı. Karşısındakinin tuzak olup olmadığını anlar.
> - 🎭 **Gökhan** (`gokhan/`): Savunmanın aracı. Tuzak kurar, saldırganı yakalar, duvarda engeller.
>
> ```bash
> python -m gokhan senaryo     # tek komut: saldırı → savunma, baştan sona
> ```

## 🧪 Laboratuvar: Önce saldırı, sonra savunma

### Aşama 1: Saldırı

Saldırgan **Ece**, Liman Lojistik'in GitHub deposunda sızmış bir `kargo-api.env` dosyası bulur. İçinde `gokhan.yilmaz` adlı bir yöneticinin parolası ve API anahtarı var. Parolayı denemeden önce tecrübeli bir saldırganın yapacağını yapar ve sunucuyu **Nahkög** ile sınar:

```
  🪞 Nahkög taraması:
     🪤 ssh    Sürüm satırını gönderdi ama ardından KEXINIT paketi göndermedi
     🪤 telnet Hiç IAC seçenek görüşmesi yapmadan doğrudan 'login:' yazdı
     🪤 redis  QUIT komutuna bile -NOAUTH
     🪤 http   Var olmayan bir yol da aynı sayfayı 200 ile döndürüyor
     🪤 http   'nginx/1.18.0 (Ubuntu)' diyor ama Date başlığı yok
     🪤 http   Uydurma 'BREW' yöntemine bile 200 OK
     🪤 rdp    RDP bağlantı isteğine X.224 Connection Confirm vermedi
     🪤 makine İşletim sistemi çelişkisi: Ubuntu SSH + Windows RDP
     🪤 makine Aynı makinede 5 farklı türde yönetim servisi açık

     Bal küpü olasılığı: ████████████████████ %100 → BÜYÜK OLASILIKLA BAL KÜPÜ

  🦹 Ece: Bu bir bal küpü. Dokunmuyorum. Parolayı gerçek ERP sunucusunda denerim. 👋
```

**Saldırı başarılı.** Tuzak sadece bir port taraması gördü. Hangi dosyanın sızdığından kimsenin haberi yok, Ece aynı parolayla gerçek sistemlere yöneliyor.

### Ara: Mavi takım raporu okuyor

Nahkög her ipucunun nasıl kapatılacağını da söylüyor. Gökhan'a bu düzeltmelerle bir **gerçekçi mod** (`--gercekci`, v2) eklendi:

| Nahkög'ün yakaladığı | Gökhan v2'deki düzeltme |
|---|---|
| SSH sürüm satırından sonra sessiz | Geçerli bir `SSH_MSG_KEXINIT` ikili paketi gönderir (OpenSSH 8.9 algoritma listesi, RFC 4253 §7.1). Gerçek bir SSH istemcisi (AsyncSSH) paketi hatasız ayrıştırıp sonraki adıma geçiyor |
| Telnet'te IAC yok | `WILL ECHO`, `WILL SUPPRESS-GO-AHEAD`, `DO TERMINAL-TYPE` görüşmesi, hatalı girişten sonra rastgele gecikme |
| Redis her komuta `-NOAUTH` | `QUIT` → `+OK`, `HELLO` → Redis 7'nin birebir hata metni |
| HTTP her yola 200, `Date` yok | nginx biçiminde `404`, bilinmeyen yönteme `405`, `HEAD` desteği, `Date` başlığı |
| RDP sessizce kapanıyor | X.224 Connection Confirm + `RDP_NEG_RSP` |
| 5 servis + Ubuntu/Windows çelişkisi | Tuzak makinesinde yalnızca SSH + panel + Redis |

### Aşama 2: Savunma

```
  🪞 Nahkög taraması:
     ✅ ssh    Sürüm değişiminden sonra geçerli bir SSH_MSG_KEXINIT paketi geldi
     ✅ http   Bilinmeyen yola 404 döndü.
     ✅ http   Date başlığı var.
     ✅ redis  Kimlik doğrulanmadan QUIT'e +OK verdi (gerçek Redis davranışı).

     Bal küpü olasılığı: ██░░░░░░░░░░░░░░░░░░ %10 → GERÇEK GÖRÜNÜYOR

  🦹 Ece: Gerçek bir sunucu. GitHub'da bulduğum kargo-api.env'deki parolayı ve API anahtarını deneyeyim.

  📋 Gökhan'ın kaydı:
     🧱 127.0.0.1 engellendi (puan 110): nft add element inet gokhan kara_liste '{ 127.0.0.1 timeout 60m }'
     🚨 127.0.0.1 Gökhan'ın kargo-api.env yemindeki gizli bilgiyi kullandı (panel-api).
        Sızıntı kaynağı: GitHub: liman-lojistik/kargo-api deposuna yanlışlıkla commit edildi
     🚨 127.0.0.1 Gökhan'ın kargo-api.env yemindeki gizli bilgiyi kullandı (ssh).
```

Taramanın kendisi bile engellemeyi tetikledi (iki kapıya dokunmak yeterli). Demo kuru çalışmada olduğu için Ece'nin ikinci adımı durdurulmadı, böylece yem kullanımı da kayda geçti.

### Sonuç

```
                                   v1 (saldırı)           v2 (savunma)
  Nahkög: bal küpü olasılığı       %100                   %10
  Ece sızan parolayı denedi mi?    hayır, kaçtı           evet
  Sızıntının kaynağı bulundu mu?   hayır                  kargo-api.env
  IP duvarda engellendi mi?        evet (sadece tarama)   evet (kesin kanıt)
```

> **Ders:** Tuzak, saldırgan onu gerçek sandığı kadar işe yarar. v1'de Gökhan bir taramayı engelledi ama asıl tehlikeyi, yani GitHub'a sızan anahtarı, kaçırdı. v2'de saldırgan kandı ve sızıntının kaynağı ortaya çıktı.

---

## Neden?

Klasik güvenlik duvarı ve IDS'lerin iki derdi var:

1. **Yanlış alarm.** Binlerce "şüpheli" olay arasında gerçek saldırı kaybolur.
2. **İçeriden gelen saldırgan.** Çalınmış bir parolayla içeri giren biri duvarın gözünde meşru bir kullanıcıdır.

Gökhan bu iki soruna farklı bir yerden yaklaşıyor: Saldırganı kötü davranışından tanımaya çalışmak yerine **ona sadece saldırganın dokunacağı bir şey veriyor**. Normal trafiğin hiç olmadığı bir yerde her temas bir işarettir, bu yüzden yanlış alarm neredeyse sıfırdır.

## Nasıl çalışır?

```
 ┌───────────── YEMLER (honeytoken) ─────────────┐
 │ gokhan_notlar.txt  → dosya sunucusuna         │   Her yemin parolası/anahtarı
 │ kargo-api.env      → (sahte) bir repoya       │   BENZERSİZ. Hangisi kullanılırsa
 │ ssh_config         → ortak bulut klasörüne    │   sızıntının NEREDEN olduğu belli.
 └───────────────────────┬───────────────────────┘
                         │ saldırgan bulur, dener
                         ▼
 ┌───────────── SAHTE KAPILAR (bal küpü) ────────┐
 │ SSH :2222 · Telnet :2323 · Redis :6379        │   Gerçek servisin ilk baytlarını
 │ Yönetim paneli :8080 · RDP :3389              │   taklit eder. Giriş hep başarısız.
 └───────────────────────┬───────────────────────┘
                         ▼
 ┌───────────── KARAR ───────────────────────────┐
 │ temas +40 · giriş denemesi +60 · 2. kapı +30  │   Eşik 60 → güvenlik duvarında
 │ YEM KULLANIMI +100 (kesin kanıt)              │   otomatik engelleme (nftables /
 └───────────────────────┬───────────────────────┘   iptables), süreli kara liste
                         ▼
        🧱 nft add element inet gokhan kara_liste { IP timeout 60m }
```

### Öne çıkan özellikler

- **İzlenebilir yemler.** Her yem dosyası kendine özgü bir parola ve API anahtarı taşır (HMAC ile türetilir). Saldırgan Redis'e `GokhanA1B2!Liman` ile girmeye çalışırsa Gökhan bu parolanın *dosya sunucusundaki not dosyasından* sızdığını söyler. Böylece saldırıyla birlikte **sızıntının kaynağı** da bulunur.
- **Gerçekçi sahte kapılar.** SSH sürüm satırı, Redis RESP protokolü (`-NOAUTH`, `-WRONGPASS`), telnet giriş istemi, nginx başlıklı bir yönetim paneli ve RDP bağlantı isteğindeki `mstshash` kullanıcı adının okunması. Saldırganın araçları gerçek bir servisle konuştuğunu sanır. Panel curl ile denendi.
- **Katran çukuru (tarpit).** `--katran` ile SSH kapısı, sürüm satırından önce sonsuz ve yavaş rastgele satırlar gönderir (RFC 4253 §4.2 buna izin verir, endlessh'in yöntemi). Saldırganın tarayıcısı saatlerce takılı kalır. Bu sırada harcanan onun kaynağıdır, sizinki değil.
- **Güvenlik duvarıyla entegrasyon.** nftables'ta zaman aşımlı bir `set` (kara liste), iptables'ta `-I INPUT 1 -s IP -j DROP`. Varsayılan mod **kuru çalışmadır** (komutu yazar, çalıştırmaz). Beyaz liste desteği vardır.
- **Bağımlılık yok.** Sadece Python 3.10+ standart kütüphanesi (`asyncio`).

## Hızlı başlangıç: 1 dakikalık canlı demo

```bash
git clone https://github.com/Pireburak/cobanaldatan.git gokhan && cd gokhan
python -m gokhan demo
```

Her şey kendi makinende, `127.0.0.1` üzerinde olur. Ağa paket gitmez, güvenlik duvarı komutları sadece yazdırılır.

```
🎭 Liman Lojistik ağında Gökhan Yılmaz (gokhan.yilmaz) 'çalışıyor'.
   Saldırgan: 127.0.0.66   ·   İçerideki meraklı: 127.0.0.23

━━━ Perde 1: Keşif ━━━
👣 127.0.0.66 → ssh kapısına dokundu
👣 127.0.0.66 → redis kapısına dokundu
🧱 127.0.0.66 engellendi (puan 110): nft add element inet gokhan kara_liste '{ 127.0.0.66 timeout 60m }'
👣 127.0.0.66 → rdp kapısına dokundu (kullanici=administrator)

━━━ Perde 2: Kaba kuvvet ━━━
🔑 127.0.0.66 → telnet: kullanıcı='admin' parola=adm***

━━━ Perde 3: Sızıntı ━━━
🚨 127.0.0.66 Gökhan'ın kargo-api.env yemindeki gizli bilgiyi kullandı (panel-api).
   Sızıntı kaynağı: GitHub: liman-lojistik/kargo-api deposuna yanlışlıkla commit edildi

━━━ Perde 4: İç tehdit mi? ━━━
🚨 127.0.0.23 Gökhan'ın gokhan_notlar.txt yemindeki gizli bilgiyi kullandı (redis).
   Sızıntı kaynağı: \\dosya-sunucusu\BT\Gokhan\ (herkes okuyabiliyor)

━━━ Sonuç ━━━
   11 olay, 3 yem kullanımı, 2 IP engellendi (kuru çalışma).
   🔎 127.0.0.66: kargo-api.env sızmış → GitHub
   🔎 127.0.0.23: gokhan_notlar.txt sızmış → dosya sunucusu
```

Dördüncü perde bu yaklaşımın gücünü gösteriyor: İçerideki kişi duvarın gözünde meşru bir çalışandı. Ama Gökhan'ın parolasını bilmesinin tek yolu, dosya sunucusundaki o notu açmış olmasıydı.

## Gerçek kurulum

```bash
# 1) Yemleri üret (her kurulumda farklı, rastgele tohumla)
python -m gokhan yem --sirket "Liman Lojistik" --ip 10.0.0.50 -o yemler/ \
    --konum 'gokhan_notlar.txt=\\dosya-sunucusu\BT' \
    --konum 'prod.env=eski deploy klasörü' \
    --konum 'ssh_config=OneDrive ortak'

# 2) Yem dosyalarını o konumlara bırak.
#    _defter.json DOSYASI SADECE TUZAK SUNUCUSUNDA KALIR.

# 3) Tuzak sunucusunda Gökhan'ı başlat (kullanılmayan bir sanal makine idealdir)
sudo python -m gokhan calistir --defter yemler/_defter.json --gercekci \
    --uygula --arka-uc nft --sure 120 --beyaz 10.0.0.0/24

# 4) Olayları özetle
python -m gokhan rapor olaylar.jsonl
```

## Güvenlik ve etik

- **Yalnızca kendi ağınızda** ve yetkiniz dahilinde kullanın. Gökhan pasif bir savunma aracıdır: Kimseye saldırmaz, karşı tarama yapmaz.
- Sahte kapılar **hiçbir zaman gerçek bir kabuk ya da veri vermez**. Giriş her zaman başarısız olur, bal küpü saldırgana sıçrama noktası olamaz.
- Yemlerdeki parolalar **gerçek sistemlerde kullanılmamalıdır**. Gökhan'ın parolası hiçbir gerçek hesabı açmaz.
- Olay kayıtları saldırganın denediği parolaları da içerir (ekranda maskelenir). Bu kayıtlar KVKK kapsamında korunmalı ve saklama süresi belirlenmelidir.
- Bir yem kullanımı, kesin bir **sızıntı göstergesidir**. Sızan dosyayı kaldırın, o konumdaki *gerçek* gizli bilgileri değiştirin ve erişim kayıtlarını inceleyin.

## Sınırlar

- Kapılar **düşük etkileşimlidir**. v2, anahtar değişiminin ilk paketini (KEXINIT) gönderir ama anahtar değişimini tamamlamaz. Orta etkileşimli bir analiz bunu fark edebilir. Gökhan'ın amacı saldırganı uzun süre oyalamak değil, **ilk temasta yakalamaktır**.
- SSH kapısında parola yakalama, demo istemcisinin düz metin `AUTH` satırıyla yapılır. Gerçek SSH istemcileri bağlantı kurmaya çalışırken sürüm bilgisiyle kaydedilir. Tam SSH parola yakalama için `paramiko` tabanlı bir genişletme planlanıyor.
- Yalnızca IPv4.

## Testler

```bash
python -m unittest -v
```

Saldırı → savunma senaryosunun uçtan uca sonucu, v1'in her servisinin Nahkög'e tuzak, v2'nin gerçek görünmesi, KEXINIT paket biçimi, yemlerin benzersizliği ve izlenebilirliği, puanlama ve eşik, beyaz liste, nftables/iptables komutları, her sahte kapının gerçek soket üzerinden protokol testi (panel formu, Redis RESP, telnet, SSH sürüm satırı), katran çukuru ve uçtan uca demo test edilir (15 test).

## Proje yapısı

```
gokhan/
├── persona.py   # Gökhan'ın kimliği, izlenebilir yem üretimi ve yem defteri
├── tuzak.py     # sahte SSH / telnet / Redis / web paneli / RDP kapıları, katran çukuru
├── karar.py     # olay kaydı (JSONL), tehdit puanı, nftables / iptables engelleme
├── demo.py      # Liman Lojistik: 4 perdelik canlı saldırı senaryosu
├── senaryo.py   # ÖNCE SALDIRI (Nahkög → v1), SONRA SAVUNMA (Nahkög → v2)
└── cli.py       # senaryo · demo · yem · calistir · rapor
nahkog/          # Gökhan'ın tersi: bal küpü inandırıcılık testi (ayrıntılar: nahkog/README.md)
├── sonda.py     # SSH, HTTP, Redis, Telnet, RDP protokol sondaları
├── karar.py     # ipuçlarını birleştirme ve olasılık
└── cli.py
tests/           # test_gokhan.py (15) + test_nahkog.py (5)
```

## Kardeş proje: 🪞 Nahkög

Gökhan'ın tersi: **[Nahkög](nahkog/README.md)** (bu depoda, `nahkog/` klasöründe), bir makinenin bal küpü olup olmadığını saldırganın gözüyle sınar. Gökhan'a karşı çalıştırıldığında tuzağı ele veren her ipucunu ve nasıl düzeltileceğini listeler. İkisi birlikte bir mor takım döngüsü oluşturur.

## İlham

Honeytoken / canary token kavramı (Thinkst Canary), endlessh (SSH tarpit), MITRE Engage aldatma çerçevesi.

---

**Burak Özdemir** · İstinye Üniversitesi, Bilişim Güvenliği Teknolojisi · [@Pireburak](https://github.com/Pireburak)

Lisans: MIT · Liman Lojistik, Gökhan Yılmaz ve tüm adresler kurgusaldır.


## Telegram botu (BGT207 final projesi, WRK-08)

`telegram-bot/` klasöründe Gökhan'ın Cloudflare Workers + Telegram Serverless sürümü var: WAF-as-code kural listesi,
her ziyaretçiye özel sahte anahtar (honeytoken) veren tuzak yollar (`/.env`, `/wp-login.php`), anahtar kullanılınca
Telegram uyarısı, yoğunluk tespiti ve günlük özet. Ayrıntılar `telegram-bot/README.md` içinde.

Bu kod hocanın [workers-lab](https://github.com/keyvanarasteh/workers-lab) motoruyla çalışır; testleri ve
`npm run check` orada koşar. Teslim edilen sürüm forktaki `bot/gokhan` dalındadır:
https://github.com/Pireburak/workers-lab/tree/bot/gokhan/bots/gokhan


## Pentest finali: Delil Kasası (MYO062, WPT-08)

`pentest-delil-kasasi/` klasöründe kapsam kontrollü bir delil kasası var. SHA-256 ile bütünlük kontrolü yapıyor,
gözetim iki adımda devrediliyor, inceleme linkleri süreli ve her işlem zincirli bir gözetim kaydına yazılıyor.
Cloudflare Workers ve Telegram Serverless sürümleri birlikte geliyor. Teslim edilen sürüm şu dalda:
https://github.com/Pireburak/workers-lab/tree/bot/delil-kasasi/bots/delil-kasasi

## Kanıt videoları

`kanit-videolari/` klasöründe iki bot da `wrangler dev --local` ile çalıştırıldı ve çıktılar gerçek:

- `gokhan-kanit.mp4`: tuzak anahtar verilir, kullanılır, yakalanır ve uyarı kuyruğa alınır.
- `delil-kasasi-kanit.mp4`: imzasız ve kapsam dışı yükleme reddedilir, delil alınır, incelenir, değişiklik yakalanır, zincir sağlam kalır.
