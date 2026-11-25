# MacBook’ta tek Terminal oturumunda çalıştırma

> **Claude ajanıyla mı koşacaksın?** Bu sayfa yerine [`BASLA.md`](BASLA.md)'yi izle: 5 insan adımı + tek prompt; ajan
> [`docs/HANDOFF_PHASE6.md`](docs/HANDOFF_PHASE6.md)'ye göre kurulum, ana deney, arşiv, analiz ve raporu yapar.
> Bu sayfa elle (ajansız) koşu içindir. Her iki yolda da: **koşu başladıktan arşive kadar izlenen hiçbir dosyayı
> değiştirme ve commit atma** — bütünlük kontrolü blokta tek ve temiz bir `git_sha` ister.

Bu akış Apple Silicon Mac’te (arm64, Metal) ön kayıtlı ana deneyi çalıştırır. Deney 24 görev, 8 deney koşulu ve 6 tekrardan oluşur (1.152 episod). Pilot ölçümlerine göre yaklaşık 9 saat sürer. [Deney planı ve süre hesabı](docs/MAKEFILE_DENEY.md)

## 1. Boş Mac’te araçları kur

Ana deney için Apple Silicon, en az 16 GB RAM ve 20 GB boş disk gerekir. Aşağıdaki Homebrew kurulum yolu macOS 15 veya üzerini kullanır. İlk kurulum için internet bağlantısı ve araçları kurabilecek bir yönetici hesabı gerekir. `uname -m` çıktısı `arm64` olmalıdır. [Makine devri](docs/HANDOFF_PHASE6.md) · [Homebrew sistem gereksinimleri](https://docs.brew.sh/Installation)

Terminal’de Xcode Command Line Tools kurulumunu başlat. Açılan pencerede kurulumu onayla ve tamamlanmasını bekle. Bu paket Git, Make ve derleyiciyi sağlar. [Apple kurulum kılavuzu](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools)

```bash
xcode-select --install
```

Aynı Terminal’de Homebrew’ü kur, bu oturumun `PATH` değişkenine ekle ve CMake ile `uv`’yi indir. Homebrew zaten varsa ilk komut atlanır. [Homebrew kurulumu](https://brew.sh/) · [CMake paketi](https://formulae.brew.sh/formula/cmake) · [uv paketi](https://formulae.brew.sh/formula/uv)

```bash
if [ ! -x /opt/homebrew/bin/brew ]; then
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
eval "$(/opt/homebrew/bin/brew shellenv)"
brew install cmake uv
```

## 2. Projeyi Mac’e al

GitHub’dan `main` dalını klonla ve Terminal’de proje dizinine gir.

```bash
git clone --branch main https://github.com/EmirSalmanDev/Bitirme.git ~/Bitirme &&
  cd ~/Bitirme
```

Mac’ten GitHub deposuna erişemiyorsan, güncel `main` dalını içeren kaynak bilgisayarda Bitirme deposunun kökünden bir Git paketi oluştur. [Git bundle kılavuzu](https://git-scm.com/docs/git-bundle)

```bash
git bundle create Bitirme.bundle main protocol-v3 analysis-v1
```

`Bitirme.bundle` dosyasını Mac’in `Downloads` klasörüne kopyala. Mac’te aynı Terminal oturumunda paketi klonla.

```bash
git clone --branch main ~/Downloads/Bitirme.bundle ~/Bitirme &&
  cd ~/Bitirme
```

## 3. Python, llama.cpp ve modeli hazırla

Bu bloğu proje kökünde çalıştır. Git sabit llama.cpp revizyonunu indirir, `uv` Python 3.12 ortamını ve `uv.lock` içindeki paketleri kurar, `make llama` Metal derlemesini yapar. Model indirmesi yaklaşık 4,3 GB’tır. Kesilirse `scripts/fetch_models.sh qwen3-4b` komutunu tekrar çalıştırarak devam et, ardından SHA-256 kontrolünü tekrarla. [Model ve derleme bilgileri](docs/ENVIRONMENT.md)

```bash
(
  set -e
  [ "$(uname -s)/$(uname -m)" = Darwin/arm64 ] || {
    echo 'Terminal’i Apple Silicon kipinde aç.' >&2
    exit 1
  }
  git submodule update --init --recursive
  uv sync --locked
  make check
  make llama
  third_party/llama.cpp/build/bin/llama-server --version
  scripts/fetch_models.sh qwen3-4b

  printf '%s  %s\n' \
    '260b5b5b6ad73e44df81a43ea1f5c11c37007b6bac18eb3cd2016e8667c19662' \
    'models/Qwen_Qwen3-4B-Instruct-2507-Q8_0.gguf' | shasum -a 256 -c -

  make -f Makefile.experiment server
  make smoke
  make sanity
)
```

llama.cpp sürümünde `dd099a6bf`, duman testinde `ALL PASS: True`, determinizm testinde `SANITY IDENTICAL` beklenir. Ana deney farklı bir Mac’e devrediliyorsa, bu sonuçlarla makine kaydını hazırla ve ana deneyi başlatmadan önce commit’le. Git kimliği henüz ayarlı değilse, `git config user.name "Ad Soyad"` ve `git config user.email "adresin@example.com"` komutlarını kendi bilgilerinle çalıştır. [Donanım ve sunucu sabitleri](docs/ENVIRONMENT.md) · [Makine kaydının adımları](docs/HANDOFF_PHASE6.md#4-yeni-makineyi-kayda-geçir-ve-yük-kabulünü-yeniden-doğrula)

## 4. Yükü kontrol et ve ana deneyi başlat

Mac’i prize tak ve deney boyunca kapağını açık tut.

```bash
uv run --locked python -m agentvar.runner.matrix --config configs/loadcheck.yaml --name loadcheck_handoff &&
  uv run --locked python -m agentvar.runner.integrity loadcheck_handoff
```

`runs/loadcheck_handoff/INTEGRITY.md` dosyasında **Sonuç: OK** ve yük kuralındaki tüm değerler `True` ise aşağıdaki bloğu çalıştır. Günlük aynı Terminal’e akar. Koşucu `caffeinate` altında çalışır ve her başlatmada en fazla 36.000 saniye koşar.

```bash
run_main() (
  set -e
  make -f Makefile.experiment server
  mkdir -p runs/main
  touch runs/main/runner.log
  tail -n 0 -f runs/main/runner.log &
  log_pid=$!
  trap 'kill "$log_pid" 2>/dev/null || true' EXIT
  make -f Makefile.experiment main MAX_SECONDS="${1:-36000}"
)

run_main
```

İlk blok tamamlandığında (günlükte `192/1152`), **Ctrl+C** ile duraklat. Terminal komut almaya başladığında ara kontrolü yap.

```bash
make -f Makefile.experiment main-status
make -f Makefile.experiment main-check
```

Ara raporda eksik episodlar beklenir. `runs/main/INTEGRITY.md` dosyasında seed uyuşmazlığı `0`, `kirli git` değeri `False` ve yük kuralları `True` ise `run_main` ile devam et. Süre dolarsa ya da koşuyu duraklatırsan aynı komut kayıtlı takvimi ve tamamlanan episodları kullanır. Terminal’i yeniden açtıysan `run_main` bloğunu yeniden yapıştır. Devam ederken aynı Mac’i ve aynı Git commit’ini kullan. [Faz 6 planı](PLAN.md#faz-6--ana-deney-) · [Duraklatma ve devam](docs/MAKEFILE_DENEY.md#3-süreyi-ayarla-izle-ve-devam-et)

Bir hata olursa koşucu için `runs/main/runner.log`, sunucu için `runs/server/llama-server.log` dosyasının son satırlarına bak. İlerleme `runs/main/progress.json`, son etkinlik `runs/main/HEARTBEAT` dosyasındadır.

## 5. Bütünlüğü doğrula ve arşivle

Koşucu tamamlandığında aynı Terminal’de çalıştır.

```bash
make -f Makefile.experiment main-archive &&
  make -f Makefile.experiment stop
```

`main-archive` önce bütünlüğü doğrular. `runs/main/INTEGRITY.md` dosyasında 1.152 tamamlanan episod, sıfır seed uyuşmazlığı ve **Sonuç: OK** beklenir. Kontrol geçerse `runs/main/` altında sıkıştırılmış günlükler ve `runs/MANIFEST.json` oluşur.

Faz 7’de ana veriden analiz ve rapor üretmek için şu komutları aynı dizinde çalıştır. Çıktılar `results/` dizinine ve `docs/RESULTS_SUMMARY.md` dosyasına yazılır. [Faz 7 planı](PLAN.md#faz-7--doğrulayıcı-analiz-ve-sonuç-sınıflandırması)

```bash
make analysis DATA=runs/main OUT=results &&
  make results-report DATA=runs/main OUT=results SUMMARY=docs/RESULTS_SUMMARY.md
```
