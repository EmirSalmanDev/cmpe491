# HANDOFF — Faz 6 (ana deney) başka bir bilgisayarda

> **Bu dosyayı okuyan AI ajanına:** Görevin, bu depodaki dondurulmuş protokolle **Faz 6'yı (ana deney)** bu bilgisayarda
> baştan sona yürütmek. Aşağıdaki adımları **sırayla** uygula; her adımın "başarı ölçütü" sağlanmadan sonrakine geçme.
> Sayı uydurma, veri silme, dondurulmuş dosyaları düzenleme **yasak**. Bir durdurma koşuluna takılırsan dur ve insana
> (kullanıcıya) Türkçe, kısa ve net bir soru sor.
>
> Önce şunları oku (bu sırayla): `CLAUDE.md` (kurallar), `PLAN.md` → "Faz 6", `docs/PROGRESS.md`, `docs/PREREGISTRATION.md`
> (yalnız oku), `.claude/skills/experiment-ops/SKILL.md`. Claude Code kullanıyorsan proje ajanları/skill'leri ve
> dondurma hook'u (`.claude/hooks/guard_frozen.py`) otomatik yüklenir; başka bir ajan kullanıyorsan bu kuralları elle uygula.

## 0. Neden buradayız (bağlam)
- Proje: yerel, kuantize bir modelde (llama.cpp `llama-server`, Metal) aynı ajan görevinin tekrarlarında sonuç/eylem
  değişkenliği; 2×2×2 faktöriyel (D decoding, S sunucu yükü, E ortam perturbasyonu). Fazlar 0–5 bitti; protokol ve
  analiz kodu **donduruldu** (git etiketleri `protocol-v3`, `analysis-v1`; kökte `FROZEN` dosyası), danışman onayı alındı.
- Ana deney ilk olarak fansız bir MacBook Air (Apple M5) üzerinde başlatıldı, 19/1152 episodda **ısınma nedeniyle
  kullanıcı tarafından durduruldu**. O kısmi veri `runs/main_aborted_m5_20261117/` altında (git dışı, yalnız ilk makinede)
  saklanıyor ve **asla analiz edilmez**. Ana deney bu bilgisayarda **sıfırdan** koşulacak; bütün 1152 episod tek makinede.
- Donanım değişikliği ön kayıttan bir **sapmadır** (ön kayıt §13 "one machine (Apple M5, Metal)"). Tek-makine ilkesi
  korunur; makine modeli değişir. Bu, aşağıdaki adım 4'te `docs/DECISIONS.md`'ye yazılır ve raporda belirtilir.

## 1. Durdurma koşulları (bunlarda dur ve insana sor)
1. Bilgisayar **Apple Silicon Mac değil** (Metal yok). Arka uç değişirse (CUDA/CPU) protokol sabitleri geçersiz olur;
   kalibrasyonun (Faz 2) yeniden yapılması ve yeni bir protokol sürümü gerekir.
2. RAM < 16 GB, ya da boş disk < 20 GB.
3. Adım 3 veya 5'teki herhangi bir kontrol başarısız (testler, model SHA'sı, sanity birebir aynı değil, yük kabul kuralı).
4. Dondurulmuş bir dosyayı değiştirme ihtiyacı: `docs/PROTOCOL.md`, `docs/PREREGISTRATION.md`,
   `agentvar/analysis/confirmatory/`, `configs/main.yaml`, `agentvar/seeds.py`, `agentvar/env/tasks/`, `agentvar/env/faults.py`.
5. Aynı hatada 3 farklı yaklaşım başarısız.

## 2. Kurulum
Gereken: macOS (Apple Silicon, tercihen fanlı: MacBook Pro / Mac mini / Mac Studio), Xcode Command Line Tools,
`git`, `cmake`, [`uv`](https://docs.astral.sh/uv/), GitHub'a yazma erişimi (ve `gh` CLI, release için).

```bash
git clone --recurse-submodules https://github.com/EmirSalmanDev/Bitirme.git
cd Bitirme
git checkout main && git pull
git submodule update --init --recursive
git -C third_party/llama.cpp rev-parse HEAD      # beklenen: dd099a6bf30c50627f6ae18915fbb687539a704d
make setup                                         # uv sync + pre-commit
make llama                                         # llama.cpp'yi Metal ile derler (birkaç dakika)
third_party/llama.cpp/build/bin/llama-server --version   # "build 12413, commit dd099a6bf" görünmeli
scripts/fetch_models.sh qwen3-4b                   # ~4.3 GB, sabit HF revizyonu, sonunda SHA yazar
shasum -a 256 models/Qwen_Qwen3-4B-Instruct-2507-Q8_0.gguf
# beklenen: 260b5b5b6ad73e44df81a43ea1f5c11c37007b6bac18eb3cd2016e8667c19662
```
**Başarı ölçütü:** submodule commit'i, `--version` ve model SHA'sı birebir yukarıdaki gibi.

## 3. Doğrulama (sunucu gerektirmeyen + sunuculu)
```bash
make check                       # lint + testler; "... passed" ve hata yok
make server                      # "llama-server up on :8080 ... flags_hash 956a2dc5124b6057a82db25aa10a7cb57e22bfff0babc8615bbc982fcd7bd4c7"
make smoke                       # "ALL PASS: True"
make sanity                      # "SANITY IDENTICAL"
```
**Başarı ölçütü:** dördü de geçer ve flags_hash tam olarak `956a2dc5…bd4c7` (bu değer `configs/main.yaml`'da
`expected_flags_hash`; farklıysa koşucu zaten başlamaz). `scripts/serve.sh` içindeki `-t 4` gibi bayraklar protokol
sabitidir; bu makinenin çekirdek sayısı farklı olsa bile **değiştirme**.

## 4. Yeni makineyi kayda geçir ve yük kabulünü yeniden doğrula
1. `docs/ENVIRONMENT.md` sonuna bir bölüm ekle: `## 7. Faz 6 makinesi (devir)` — `sysctl hw.memsize hw.ncpu machdep.cpu.brand_string hw.perflevel0.physicalcpu`,
   `system_profiler SPHardwareDataType` (seri numarası/UUID satırlarını **çıkar**), `sw_vers`, model SHA, llama.cpp commit,
   flags_hash, smoke/sanity sonuç satırları.
2. `docs/DECISIONS.md` tablosuna bir satır ekle (biçim: `Tarih | Faz | Karar | Alternatifler | Gerekçe | Geri alınabilir mi?`):
   `| <bugün> | 6 | Ana deney <makine modeli> üzerinde sıfırdan koşuldu (ön kayıt §13'teki Apple M5'ten donanım sapması; tek-makine ilkesi korunur). M5'teki 19 episodluk iptal edilmiş blok analize girmez | M5'te devam | M5 fansız, uzun yükte aşırı ısınma; tüm blok tek makinede olmalı | Hayır |`
3. Değişiklikleri commit'le (ağaç temiz olmalı, koşucu kirli ağaçta çalışmaz):
   ```bash
   git switch -c phase/6-main-<makine-kısa-adı>
   git add docs/ENVIRONMENT.md docs/DECISIONS.md && git commit -m "docs: phase 6 machine handoff record"
   ```
4. Yeni makinede kapalı-döngü yük kabulünü kısa bir koşuyla doğrula (domain `pilot`, analize girmez, ~10 dk):
   ```bash
   uv run python -m agentvar.runner.matrix --config configs/loadcheck.yaml --name loadcheck_handoff
   uv run python -m agentvar.runner.integrity loadcheck_handoff
   ```
   **Başarı ölçütü:** `runs/loadcheck_handoff/INTEGRITY.md` başında `**Sonuç: OK**` ve yük kuralı satırında bütün değerler `True`.

## 5. Ana deneyi başlat (⏳ ~9 saat; makineye göre değişir)
Ön koşullar: priz takılı, kapak açık (veya harici ekranla), uyku kapalı (`caffeinate` aşağıda), başka ağır uygulama yok,
OS güncellemesi bekletilmiş. Isınma: `pmset -g therm` ara ara kontrol et.
```bash
git status --porcelain --untracked-files=no   # BOŞ olmalı
make server                                      # çalışmıyorsa
mkdir -p runs/main
nohup caffeinate -dimsu uv run python -m agentvar.runner.matrix --config configs/main.yaml > runs/main/runner.out 2>&1 &
echo $! > runs/main/PID
```
İzleme (20–30 dk'da bir; sürekli döngüde bekleme yapma):
```bash
cat runs/main/progress.json        # done/total, eta_min
cat runs/main/HEARTBEAT            # 10 dk'dan eski ise koşucu takılmış olabilir
tail -3 runs/main/runner.out
pmset -g therm
```
- **Blok 0 bitince** (`done ≥ 192`) ara kontrol: `docs/` altında değil, geçici olarak şu komut:
  `uv run python -m agentvar.runner.integrity main` — tam blok bitmediği için "eksik birim" görmen normal; ama
  **seed uyuşmazlığı 0**, **kirli git False**, **yük kuralı True** olmalı. Değilse koşuyu durdur ve insana sor.
- **Kesinti olursa** (elektrik, uyku, çökme): `make server` → aynı `nohup caffeinate ... matrix --config configs/main.yaml` komutu.
  Koşucu `runs/main/schedule.json`'dan kaldığı yerden devam eder; **schedule.json'u silme/yeniden oluşturma**.
  Arada `docs/PROGRESS.md` gibi dosyaları değiştirdiysen önce commit'le (temiz ağaç şart; farklı commit'ler kod aynı olduğu sürece kabul edilir).
- `infra_error` episodları koşucu tarafından aynı seed'lerle otomatik yeniden denenir (en fazla 3); kayıtlar silinmez.
- `docs/PROGRESS.md` → "Uzun koşular" bölümüne: blok, PID, başlama, ilerleme, son heartbeat (Türkçe, tek satır).

## 6. Bitiş: bütünlük, arşiv, etiket (Faz 6 çıkış kapısı)
```bash
uv run python -m agentvar.runner.integrity main     # runs/main/INTEGRITY.md → "**Sonuç: OK**", 1152/1152
uv run python scripts/archive_block.py main          # *.jsonl.gz + runs/MANIFEST.json
```
- 90 MB'tan büyük `.gz` dosyası varsa (MANIFEST'te `release_asset_required: true`):
  `gh release create data-main-v1 runs/main/<dosya>.jsonl.gz --title "data-main-v1" --notes "Main block raw logs (see runs/MANIFEST.json)"`
  ve o `.gz`'yi git'e ekleme. Diğer `.gz` dosyaları ve `MANIFEST.json`, `INTEGRITY.md`, `integrity.json`, `schedule.json`,
  `progress.json`, `config_used.json`, `server_cmd.txt`, `server_restarts.log` (varsa) commit'lenir. Ham `.jsonl` git'e girmez (.gitignore).
- `docs/PROGRESS.md`: Faz 6'yı `DONE (<tarih>, tag data-main-v1)` yap; kanıt satırları (INTEGRITY sonucu, birim sayısı,
  yük kuralı, infra_error sayısı, medyan/p95 süre); "Sıradaki prompt: `PLAN.md Faz 7'yi yürüt.`".
```bash
git add -A && git commit -m "exp: main block complete (1152/1152), integrity OK, archive + manifest"
git switch main && git merge --no-ff phase/6-main-<makine-kısa-adı> -m "Merge phase 6: main experiment"
git tag -a data-main-v1 -m "Main experiment data (1152 episodes), integrity OK"
git push --follow-tags origin main
```
**Faz 6 bitti sayılmak için:** INTEGRITY OK (1152/1152, seed uyuşmazlığı 0, temiz git, yük kuralı True), MANIFEST var,
`data-main-v1` etiketi push'landı.

## 7. Yapma listesi
- Analizi koşup sonuçlara bakarak hiçbir şey değiştirme (Faz 7 ayrı; analiz dondurulmuş kodla yapılır).
- Tekrar sayısını (r=6) değiştirme, blok ekleme, görev/seed/konfig düzenleme.
- `runs/` altındaki hiçbir log'u silme veya üzerine yazma; `schedule.json`'u yeniden üretme.
- `scripts/serve.sh` bayraklarını veya `third_party/llama.cpp` commit'ini değiştirme; `brew upgrade` yapma.
- Başarısız/altyapı hatalı episodları elemek.

## 8. İnsana (kullanıcıya) rapor
Bitince Türkçe 5–8 satır: makine, toplam süre, 1152/1152 ve INTEGRITY sonucu, infra_error sayısı, yük kuralı, varsa
sapmalar, ve sıradaki adım: orijinal geliştiricinin (ya da senin) `PLAN.md Faz 7'yi yürüt.` demesi.
