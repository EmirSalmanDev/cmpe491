# Makefile ile 10 saatlik deney oturumu

Komutları repo kökünden çalıştır. `-f Makefile.experiment`, deney hedeflerini içeren Makefile’ı seçer. `plan` yalnızca planı gösterir. `-n` ekleyerek bir hedefin komutlarını önizleyebilirsin.

```bash
make -f Makefile.experiment plan
make -f Makefile.experiment -n main
```

| Hedef | Ortam | Tasarım | Çıktı |
| --- | --- | --- | --- |
| `main` | Apple Silicon, Metal | 24 görev × 8 D/S/E hücresi × 6 tekrar = 1.152 episod | `runs/main/` |
| `demo` | Windows’ta WSL2 Ubuntu veya macOS | 3 görev × 8 D/S/E hücresi × 4 tekrar = 96 episod, `calib` alanı | `runs/demo/long/` |

Ana hedef, son revizyonun pilot sonrasında izin verdiği altı tekrarı ve ön kayıttaki sabit görev panelini kullanır. Pilot süre tahmini 8,8 saattir. Gerçek süre makinenin hızına, yüküne ve ısınmasına bağlıdır. Windows’ta ana deney için yeni kalibrasyon ve protokol sürümü gerekir. [Orijinal plan](source/01_Bitirme_orijinal_plan.pdf) · [Ev-v2](source/02_Ev_Versiyonu_v2.pdf) · [Ev-v3, s. 5–6](source/03_son_revizyon_Ev-v3.pdf) · [Ön kayıt](PREREGISTRATION.md#10-stopping-rule) · [Pilot süre hesabı](PILOT.md#4-süre) · [Makine devri](HANDOFF_PHASE6.md)

## 1. Kurulum

Windows’ta komutları WSL2 Ubuntu terminalinde ve WSL dosya sistemindeki temiz bir repo kopyasında çalıştır. Ubuntu kurulumu ve bellek ayarları [Windows kılavuzunda](DEMO_WINDOWS.md) yer alır. macOS’ta Xcode Command Line Tools, Git, GNU Make, CMake, curl ve uv gerekir. Ana deneyde makine devri, en az 16 GB RAM ve 20 GB boş disk koşullarını ve donanım kaydını içerir. [Makine devri](HANDOFF_PHASE6.md)

```bash
git submodule update --init --recursive
uv sync --locked
make check
make llama
scripts/fetch_models.sh qwen3-4b
make -f Makefile.experiment server
```

Sunucu yerelde `127.0.0.1:8080` adresini kullanır. Ana hedef Apple Silicon’u ve Metal derlemesini doğrular. Koşucu model SHA-256 değerini ve sunucu bayrak özetini konfigürasyona karşı kontrol eder. Deney boyunca sunucuyu bu koşuya ayır. Aynı makine ve Git commit’iyle devam et.

## 2. Başlat

### macOS ana deney

Önce duman testini, determinizm kontrolünü ve devir kılavuzundaki kısa yük kontrolünü tamamla. Yük kontrolünün bütünlük raporunda `OK` ve yük kuralının tüm değerlerinde `True` beklenir. [Makine devri, adım 3–4](HANDOFF_PHASE6.md)

```bash
make smoke
make sanity
uv run --locked python -m agentvar.runner.matrix --config configs/loadcheck.yaml --name loadcheck_handoff
uv run --locked python -m agentvar.runner.integrity loadcheck_handoff
make -f Makefile.experiment main
```

### Windows WSL2 gösterimi

Windows’un güç ayarlarında prizdeyken uykuya geçişi engelle ve Ubuntu terminalini açık tut. Gösterimden gelen episodları tezdeki ana deney sonuçlarına dahil etme.

```bash
make -f Makefile.experiment demo
```

## 3. Süreyi ayarla, izle ve devam et

`MAX_SECONDS` her başlatmada koşucuya ayrılan süreyi belirler. Varsayılan 36.000 saniye, izin verilen aralık 1–36.000 saniyedir. Kurulum, ilk sunucu açılışı, ön kontroller ve son bütünlük raporu bu sürenin dışındadır. Örneğin gösterime bir saat ayırmak için şu komutu kullan.

```bash
make -f Makefile.experiment demo MAX_SECONDS=3600
```

İkinci terminalden ilerlemeyi ve günlüğü izle. Gösterim için `demo-status` ve `runs/demo/long/runner.log` kullan.

```bash
make -f Makefile.experiment main-status
tail -f runs/main/runner.log
```

`progress.json` tamamlanan episodları ve oturumdaki hıza dayalı tahmini gösterir. Ana deney ilk 192 episodu tamamladığında Faz 6 planındaki ara yük ve seed kontrolünü uygula. Ara kontrolde eksik episodlar beklenir. [Faz 6 planı](../PLAN.md#faz-6--ana-deney-)

Koşucu, süre dolmadan en fazla iki dakika önce yeni episod almayı bırakır. Devam eden episod süreye sığarsa temiz bir duraklama görülür (`75`). Süreye sığmazsa koşucu işlem grubu durdurulur (`124`). GNU Make bu kodları hata satırında gösterir. Elle duraklatmak için koşunun terminalinde bir kez **Ctrl+C** kullan. Süre dolduğunda veya kesintiden sonra aynı hedefi yeniden çalıştır. Yalnızca kalan süreyi kullanmak istiyorsan `MAX_SECONDS` değerini ona göre ver. Sunucu durmuşsa önce `server` hedefini çalıştır.

Takvim `schedule.json` dosyasından yeniden kullanılır. Tamamlanan episodlar atlanır ve yarım kalan deneme ayrı kimlikle yeniden çalışır. Altyapı hataları aynı seed’lerle en fazla üç kez denenir. Kesinti sırasında son JSONL satırı yarım yazılmışsa koşucu okuma hatası verir. Bu durumda ham dosyaları sakla ve hatayı incele. Ayrıntılar `runner.log` dosyasındadır.

## 4. Bütünlüğü doğrula ve arşivle

Koşucu durduktan sonra ilgili hedefi çalıştır. Ana deneyin bitiş ölçütü `runs/main/INTEGRITY.md` içinde 1.152/1.152 episod, sıfır seed uyuşmazlığı ve `Sonuç: OK` değeridir. Gösterimde aynı hedef `runs/demo/long/INTEGRITY.md` dosyasını üretir ve Windows’ta yük kabulü başarısız olabilir.

```bash
make -f Makefile.experiment main-check
make -f Makefile.experiment main-archive
make -f Makefile.experiment stop
```

`main-archive` bütünlük kontrolü geçerse sıkıştırılmış günlükleri ve `runs/MANIFEST.json` dosyasını üretir. Gösterim için bunun yerine `make -f Makefile.experiment demo-check` kullan. `stop` sunucuyu kapatır.
