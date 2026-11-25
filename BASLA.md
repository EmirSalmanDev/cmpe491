# BAŞLA — Ana deneyi Claude ajanıyla tek oturumda koşmak

Bu sayfa, deneyi kendi Mac'inde koşacak kişi içindir. Senin yapacağın 5 kısa adım var. Gerisini (araç kurulumu, model
indirme ~4,3 GB, derleme, testler, ~9–10 saatlik deney, analiz, rapor, teslim) Claude ajanı yapar.

## Gerekenler
- Apple Silicon Mac (M1 veya üstü), en az 16 GB RAM (24 GB yeterli), en az 25 GB boş disk.
- Fanlı bir model tercih edilir: MacBook Pro, Mac mini veya Mac Studio. MacBook Air'de deney ısınma nedeniyle durmuştu.
- İnternet (ilk saat ~6 GB indirme) ve Claude Code için bir Claude hesabı.
- ~11 saat boyunca prize takılı, kapağı açık ve başka ağır iş yapılmayan bir Mac. Bekleyen macOS güncellemesini ertele.

## 1. Xcode Command Line Tools
Terminal'i aç ve şu komutu çalıştır. Açılan pencerede **Yükle**'ye bas ve bitmesini bekle. Bu paket git, make ve
derleyiciyi kurar. Zaten kuruluysa komut bunu söyler, sonraki adıma geç.
```bash
xcode-select --install
```

## 2. Claude Code
```bash
curl -fsSL https://claude.ai/install.sh | bash
```
Kurulum bitince Terminal'i kapatıp yeniden aç. Kurulum yolu değişirse güncel talimat https://docs.claude.com adresindeki
Claude Code sayfasındadır.

## 3. Git kimliği ve depo
Ad ve e-postayı kendi bilgilerinle değiştir. Commit'lerde görünür.
```bash
git config --global user.name "Ad Soyad"
git config --global user.email "adresin@example.com"
git clone https://github.com/EmirSalmanDev/Bitirme.git ~/Bitirme
```
Depoya erişimin yoksa proje sahibinden bir `Bitirme.bundle` dosyası iste, `İndirilenler` klasörüne koy ve şunu çalıştır:
`git clone --branch main ~/Downloads/Bitirme.bundle ~/Bitirme`

## 4. Claude'u depo klasöründe başlat
```bash
cd ~/Bitirme && claude
```
İlk açılışta giriş yap ve klasöre güvenmeyi onayla. Claude'u **mutlaka `~/Bitirme` içinde** başlat. Projenin kuralları,
izin listesi ve koruma kancası ancak öyle yüklenir.

## 5. Bu prompt'u olduğu gibi yapıştır
```text
Bu depo bir bitirme projesi. Görevin bu Mac'te şu işi baştan sona, bu oturumda yapmak:
1. Ön kayıtlı ana deneyi (Faz 6) koşmak.
2. Bütünlüğünü doğrulayıp arşivlemek.
3. Dondurulmuş analizle Faz 7 sonuçlarını ve Türkçe özeti üretmek.
4. Sonucu teslim edip bana raporlamak.

Tek talimat kaynağın docs/HANDOFF_PHASE6.md. Önce onu baştan sona oku, sonra orada sayılan dosyaları oku ve
Adım A'dan I'ya kadar sırayla uygula. Her adımın başarı ölçütü sağlanmadan sonrakine geçme.

Bilmen gerekenler:
- Bu Mac boş. Yalnız Xcode Command Line Tools ve Claude Code kurulu. uv, Python, CMake, llama.cpp ve modeli sen
  kuracaksın; sudo veya Homebrew kullanma (Adım A).
- Ana koşu yaklaşık 9–10 saat sürer. scripts/start_main.sh ile arka planda başlat. scripts/watch_run.sh'i arka planda
  çalıştırarak izle ve bitene kadar bu oturumda bekle. Bana en fazla saatte bir tek satır durum yaz.
- Koşu başladıktan arşiv commit'ine kadar izlenen hiçbir dosyayı değiştirme ve commit atma (git dondurma penceresi).
  PROGRESS.md'yi de bu sürede güncelleme.
- Sayı uydurma, veri silme ve dondurulmuş dosyaları düzenleme yasak. Bana yazdığın her sayı runs/main/ veya results/
  altındaki dosyalardan gelsin.
- Soru sorma kuralı HANDOFF §2'dedir. Kurulumda (Adım A–D) gerekirse sor; gereken bütün soruları koşu başlamadan
  sor. Koşu başladıktan sonra gece boyunca ASLA soru sorup bekleme. §2(b)'deki önceden verilmiş kararları uygula,
  not al ve sorunları sabah raporunda topla.
- Bitince Adım H'ye göre teslim et (push dene, her durumda Masaüstüne bundle üret) ve Adım I'daki Türkçe raporu ver.
```

## Koşu sırasında
- İlk ~45 dakika (kurulum, model indirme, kontroller) bilgisayarın başında ol. Claude sorularını bu sırada sorar.
  "Koşu başladı" dedikten sonra sabaha kadar soru sormaz.
- Kurulum sırasında Claude birkaç komut için onay isteyebilir (ör. uv kurulumu). Güvendiğin komutlar için
  "bir daha sorma" seçeneğini kullanabilirsin. Uzun koşuyu yöneten script'ler izin listesindedir, gece boyunca onay
  beklemez.
- Mac'i uyutma, kapağı kapatma, Claude penceresini kapatma. Deney kapanmaya dayanıklıdır ama izleme durur.
- Bir şey ters giderse veya pencere kapandıysa: `cd ~/Bitirme && claude` ile aç ve şunu yaz:
  `docs/HANDOFF_PHASE6.md'yi oku ve kaldığın yerden devam et.`
- Bitince Claude Masaüstüne `Bitirme-faz6-7.bundle` dosyasını koyar. Push edemediyse bu dosyayı proje sahibine gönder.
