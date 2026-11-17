# DEMO — Windows (WSL2) üzerinde iskeleti çalıştırma

> **Bu dosyayı okuyan AI ajanına:** Görevin, bu depodaki ajan-deney iskeletini Windows bilgisayarda **gösterim amaçlı**
> çalıştırmak: kurulum → testler → model sunucusu → kısa bir demo koşusu (8 episod) → okunabilir örnek çıktılar.
> Bu bir **demo**dur: sonuçlar çalışmanın verisi değildir, analiz edilmez, raporda sayı olarak kullanılmaz.
> **Yapma:** `configs/main.yaml` veya `configs/pilot.yaml` ile koşma (gerçek veri alanlarıdır); dondurulmuş dosyaları
> (`docs/PROTOCOL.md`, `docs/PREREGISTRATION.md`, `agentvar/analysis/confirmatory/`, `configs/main.yaml`, `agentvar/seeds.py`,
> `agentvar/env/tasks/`, `agentvar/env/faults.py`) düzenleme; `scripts/serve.sh` bayraklarını değiştirme.
> Bir adım 3 farklı denemede başarısız olursa dur ve kullanıcıya Türkçe kısa bir soru sor.

## Neden demo, neden gerçek koşu değil
Protokol macOS + Metal üzerinde kalibre edildi (`docs/CALIBRATION.md`). Windows'ta llama.cpp CUDA ya da CPU ile çalışır;
determinizm ve yük davranışı farklı olabilir. Bu yüzden burada üretilen her şey alan `calib` altında, `runs/demo/`'ya yazılır
ve ana deneyle asla karışmaz. Gerçek ana deney için `docs/HANDOFF_PHASE6.md` (Apple Silicon Mac gerekir).

## 1. WSL2 + Ubuntu
PowerShell (yönetici):
```powershell
wsl --install -d Ubuntu
```
Yeniden başlat, Ubuntu'yu aç, kullanıcı oluştur. **Bellek:** 16 GB RAM'de WSL varsayılan olarak ~8 GB alır; model (~4.3 GB)
+ 4 slotluk bağlam (~5 GB) için yetmeyebilir. Windows'ta `%UserProfile%\.wslconfig` dosyası oluştur:
```ini
[wsl2]
memory=12GB
swap=8GB
```
PowerShell'de `wsl --shutdown`, sonra Ubuntu'yu yeniden aç.

## 2. Araçlar (Ubuntu içinde)
```bash
sudo apt update && sudo apt install -y build-essential cmake git curl perl
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.bashrc
```
NVIDIA ekran kartı varsa (isteğe bağlı, çok daha hızlı): Windows'ta güncel NVIDIA sürücüsü + WSL içinde CUDA Toolkit
(`nvcc --version` çalışmalı). Yoksa CPU ile çalışır (yavaş ama demo için yeterli).

## 3. Depo, derleme, model
Depoyu WSL dosya sisteminde tut (`/mnt/c/...` altında değil; çok yavaş olur):
```bash
cd ~ && git clone --recurse-submodules https://github.com/EmirSalmanDev/Bitirme.git && cd Bitirme
make setup             # uv sync + pre-commit
make check             # testler: "... passed" görmelisin (sunucu gerekmez)
make llama             # Linux'ta otomatik: nvcc varsa CUDA, yoksa CPU derlemesi
third_party/llama.cpp/build/bin/llama-server --version
scripts/fetch_models.sh qwen3-4b      # ~4.3 GB, sonunda SHA-256 yazar
# beklenen SHA: 260b5b5b6ad73e44df81a43ea1f5c11c37007b6bac18eb3cd2016e8667c19662
```

## 4. Sunucu ve duman testi
```bash
make server            # "llama-server up on :8080 ..." (CPU'da model yüklemesi 10–60 s sürebilir)
make smoke             # 12 kontrol; "ALL PASS: True" beklenir (CPU/CUDA'da bazıları farklı çıkabilir — demo için not al, durma)
```
Sunucu açılmazsa `runs/server/llama-server.log` son satırlarına bak. Bellek hatasıysa adım 1'deki `.wslconfig`'i kontrol et.

## 5. Demo koşusu
```bash
make demo
```
Ne yapar: 4 görev (f01, i01, c02, i04) × 2 hücre (D0S0E0 = greedy/yük yok/temiz ortam; D1S1E1 = örnekleme/arka plan
yükü/perturbasyon) × 1 tekrar = 8 episod. Çıktılar:
- `runs/demo/episodes.jsonl` — her LLM çağrısı ve episod özeti (JSONL log şeması v2)
- `runs/demo/INTEGRITY.md` — bütünlük raporu (bu makinede "kirli git" veya yük kuralı FAIL görebilirsin; demo için sorun değil)
- `runs/demo/samples/*.md` — her episodun insan-okur özeti (modelin eylemleri, ortam cevapları, doğrulayıcı sonucu)

Süre: CUDA ile ~5–10 dk; yalnız CPU ile 20–60 dk olabilir. Isınma/performans için koşu sırasında başka ağır iş yapma.

## 6. Kullanıcıya rapor
Türkçe 5–8 satır: GPU/CPU derlemesi, `make check` sonucu, smoke sonucu (hangi kontroller FAIL ise), 8 episodun sonuçları
(success / fail_*), ortalama episod süresi, ve `runs/demo/samples/` içinden bir örnek episodun 3–4 satırlık özeti.
**Demo sonuçlarını commit'leme ve push'lama**; yalnız kullanıcıya göster.
