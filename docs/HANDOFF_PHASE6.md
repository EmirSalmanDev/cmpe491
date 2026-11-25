# HANDOFF — Faz 6 (ana deney) + Faz 7 (analiz ve rapor) başka bir Mac'te, tek oturumda

> **Bu dosyayı okuyan AI ajanına:** Görevin bu Mac'te, dondurulmuş protokolle, şu işi **baştan sona tek oturumda** yapmak:
> ortamı sıfırdan kur → ana deneyi koş (Faz 6) → bütünlüğü doğrula ve arşivle → dondurulmuş analizle sonuçları ve
> Türkçe özeti üret (Faz 7) → teslim et → kullanıcıya rapor ver. Adımları (A–I) **sırayla** uygula. Her adımın
> **başarı ölçütü** sağlanmadan sonrakine geçme. Bu dosya ile `CLAUDE.md`/skill'ler çelişirse **bu dosya geçerlidir**.
>
> Önce şunları oku (bu sırayla): `CLAUDE.md` (kurallar), `PLAN.md` → "Faz 6" ve "Faz 7", `docs/PROGRESS.md`,
> `docs/PREREGISTRATION.md` (yalnız oku). Dondurma hook'u (`.claude/hooks/guard_frozen.py`) ve izin listesi
> (`.claude/settings.json`) Claude Code'u depo kökünde başlattığında otomatik yüklenir.

## 0. Bağlam
- Proje: yerel, kuantize bir modelde (llama.cpp `llama-server`, Metal) aynı ajan görevinin tekrarlarında sonuç/eylem
  değişkenliği; 2×2×2 faktöriyel (D decoding, S sunucu yükü, E ortam perturbasyonu). Fazlar 0–5 bitti; protokol ve
  analiz kodu **donduruldu** (etiketler `protocol-v3`, `analysis-v1`; kökte `FROZEN`), danışman onayı alındı.
- Ana deney ilk olarak fansız bir MacBook Air (Apple M5) üzerinde başlatıldı ve 19/1152 episodda **ısınma nedeniyle**
  durduruldu. Bu kısmi veri `runs/main_aborted_m5_20261117/` altındadır ve **asla analiz edilmez**. Ana deney bu
  bilgisayarda **sıfırdan** koşulur; 1152 episodun hepsi tek makinede.
- Donanım değişikliği ön kayıttan bir **sapmadır** (ön kayıt §13: "one machine (Apple M5, Metal)"). Tek makine ilkesi
  korunur, makine modeli değişir. Adım C'de `docs/DECISIONS.md`'ye yazılır ve raporda belirtilir.
- Bu Mac başlangıçta boştur. Kullanıcı yalnız Xcode Command Line Tools'u ve Claude Code'u kurdu, depoyu klonladı.
  Geri kalan her şeyi (uv, Python 3.12, CMake, llama.cpp, model) **sen** kurarsın. `sudo` ve Homebrew gerekmez.

## 1. Altın kurallar
1. **Sayı uydurma yok.** Kullanıcıya ve belgelere yazdığın her sayı `runs/main/` veya `results/` altındaki makine
   üretimli dosyalardan gelir. `docs/RESULTS_SUMMARY.md` elle yazılmaz, `make results-report` üretir.
2. **Dondurulmuş dosyalara dokunma:** `docs/PROTOCOL.md`, `docs/PREREGISTRATION.md`, `agentvar/analysis/confirmatory/`,
   `configs/main.yaml`, `agentvar/seeds.py`, `agentvar/env/tasks/`, `agentvar/env/faults.py`.
3. **Veri silme veya üzerine yazma yok.** `runs/` altındaki hiçbir log silinmez. `schedule.json` yeniden üretilmez.
   Başarısız ve `infra_error` episodlar elenmez.
4. **GİT DONDURMA PENCERESİ (çok önemli).** Adım E'de koşu başladığı andan Adım F'deki arşiv commit'ine kadar:
   - izlenen **hiçbir** dosyayı değiştirme (`docs/PROGRESS.md` dahil),
   - commit atma, dal değiştirme, `git pull` yapma.

   Neden: koşucu her başlatmada `git_sha`'yı okur. Bütünlük kontrolü (`agentvar/runner/integrity.py`) bütün blokta **tek
   ve temiz** bir `git_sha` ister. Araya giren bir commit, kesintiden sonraki devamı reddettirir
   (`scripts/start_main.sh`) ya da `INTEGRITY.md`'de "Sonuç: FAIL" verir. Böylece ~9 saatlik veri boşa gider.
   `CLAUDE.md`'deki "her alt adımda PROGRESS güncelle" kuralı bu pencerede **askıdadır**. Notlarını sohbette tut,
   PROGRESS'e Adım F'den sonra yaz. Bu sürede izlenmeyen dosyalar (ör. `runs/main/` içi) serbesttir.
5. **Bayrakları ve sürümleri değiştirme:** `scripts/serve.sh` bayrakları (`-t 4` dahil; bu makinede çekirdek sayısı
   farklı olsa bile), `third_party/llama.cpp` commit'i, `uv.lock`.
6. Uzun beklemeyi bir alt ajana devretme. Koşuyu ana oturumdan, aşağıdaki script'lerle yönet.

## 2. Ne zaman soru sorulur? (gece soru YOK)
Kullanıcı yalnız kurulum sırasında başındadır. Gece kimse cevap vermez. Soru bekleyen bir ajan izlemeyi ve yeniden
başlatmayı da bırakır. Bu yüzden kural üç zamana ayrılır:

**(a) Adım A–D, kullanıcı başında: dur ve Türkçe, kısa bir soru sor.**
1. Bilgisayar Apple Silicon değil (`uname -m` ≠ `arm64`), RAM < 16 GB ya da boş disk < 25 GB.
2. Fansız bir makine (MacBook Air): kullanıcıya ısınma riskini söyle ve onay iste.
3. Adım A–D'deki bir başarı ölçütü sağlanmıyor: testler, model SHA'sı, `--version`, flags_hash, smoke, sanity, yük kabulü.
4. Aynı hatada 3 farklı yaklaşım başarısız.

Gereken **bütün** soruları (git kimliği, fansız makine onayı vb.) Adım E'den **önce** sor. Adım E'yi başlatırken
kullanıcıya şunu söyle: "Koşu başladı; sabaha kadar soru sormayacağım, sorunları sabah raporunda toplayacağım."

**(b) Adım E (gece): ASLA soru sorup bekleme.** Aşağıdaki önceden verilmiş kararı uygula, ne olduğunu ve saati not et,
izlemeye devam et. Dosya düzenleyerek "tamir" etme; dondurma penceresi (kural 4) geçerlidir.

| Durum | Gece kararı |
|---|---|
| `RESULT: STALE` veya `RUNNER_NOT_RUNNING` | Logları incele, yeniden başlat (Adım E). En fazla **5** deneme, aralarında en az 10 dk (`scripts/watch_run.sh main 10` ile bekle). 5. denemeden sonra da düzelmezse `kill "$(cat runs/main/PID)"` ve `scripts/serve.sh stop` çalıştır, izlemeyi bırak, durumu sabah raporuna yaz. |
| Ara kontrolde (192) yük kuralı değerlerinden biri `False` | **Koşuyu sürdür.** Karar tam blokta verilir. Değerleri not al. |
| Ara kontrolde seed uyuşmazlığı > 0, `kirli git: True` ya da köken tek değerli değil | Blok bütünlükten zaten geçemez. Koşucuyu ve sunucuyu durdur (makineyi boşuna yorma), hiçbir dosyayı silme, sabah raporuna yaz. |
| `pmset -g therm` ısı veya güç kısıtı uyarısı | **Koşuyu sürdür** (macOS kendini korur). Uyarı satırlarını saatleriyle not al. |
| `start_main.sh` "resume only at the same commit" veya kirli ağaç hatası | Hiçbir şeyi değiştirme ve commit'leme. Sunucuyu durdur, sabah raporuna yaz. |
| Başka beklenmeyen bir durum | Koşucu çalışıyor ve heartbeat tazeyse **dokunma**, izlemeye devam et. Çalışmıyorsa ilk satırdaki 5 deneme kuralını uygula. |

**(c) Adım F–I (koşu bittikten sonra): durmadan önce yapılabilecek her şeyi yap.**
- `INTEGRITY.md` "OK" değilse arşivleme ve analiz yapma (Adım F). Raporu üret, Adım I'daki özete sorunu ve kullanıcıdan
  beklenen kararı yaz.
- Dondurulmuş bir dosyayı değiştirme ihtiyacı (analiz hatası veya inceleme BLOCK'u, Adım G): o adımda kal, yapılan
  her şeyi commit'le (kirli bırakma), bundle'ı üret (Adım H) ve özete soruyu yaz.
- Sorular bu durumda da tek bir yerde, Adım I'daki sabah raporunda toplanır.

## Adım A — Ortamı sıfırdan kur
Komutları depo kökünde çalıştır. `uv` ve `cmake` `~/.local/bin`'e kurulur. `Makefile` ve `scripts/start_main.sh` onları
orada bulur, bu yüzden aşağıda her şey `make ...` ile çalışır (izin listesinde). `uv`'yi doğrudan çağırman gerekirse
yolu tam yaz (`~/.local/bin/uv`). Pre-commit kancası `uv` çağırır. `.py` içeren bir commit "uv: command not found" ile
düşerse aynı komutun başına `export PATH="$HOME/.local/bin:$PATH";` ekle.
10 dakikayı aşabilecek komutları (`make llama`, `scripts/fetch_models.sh`, Adım D'deki `make run`) Bash
`run_in_background` ile çalıştır ve bitiş bildirimini bekle. Ön planda zaman aşımına uğrayabilirler.

```bash
# 0) Önkoşullar
uname -m                                   # arm64
xcode-select -p && git --version && make --version | head -1 && python3 --version
sysctl -n hw.memsize machdep.cpu.brand_string; df -h .
system_profiler SPHardwareDataType | grep -E "Model Name|Chip|Memory"
# 1) uv (kullanıcı dizinine kurulur, sudo istemez) ve CMake (PyPI paketi, uv tool ile)
command -v uv || ls ~/.local/bin/uv || curl -LsSf https://astral.sh/uv/install.sh | sh
~/.local/bin/uv --version
ls ~/.local/bin/cmake || ~/.local/bin/uv tool install cmake
~/.local/bin/cmake --version
# 2) llama.cpp (sabit commit), Python ortamı, testler
git submodule update --init --recursive
git -C third_party/llama.cpp rev-parse HEAD        # dd099a6bf30c50627f6ae18915fbb687539a704d
make setup        # uv sync (Python 3.12'yi uv indirir) + pre-commit
make check        # lint + testler: "... passed", hata yok
make llama        # Metal derlemesi, birkaç dakika
third_party/llama.cpp/build/bin/llama-server --version   # "build 12413" ve "dd099a6bf"
# 3) Model (~4.3 GB, sabit HF revizyonu, kesilirse aynı komutla devam eder)
scripts/fetch_models.sh qwen3-4b
shasum -a 256 models/Qwen_Qwen3-4B-Instruct-2507-Q8_0.gguf
# beklenen: 260b5b5b6ad73e44df81a43ea1f5c11c37007b6bac18eb3cd2016e8667c19662
```
- Xcode CLT yoksa (`xcode-select -p` hata veriyor): kullanıcıdan `xcode-select --install` çalıştırıp açılan pencerede
  kurulumu onaylamasını iste ve bitince devam et.
- SHA farklıysa `scripts/fetch_models.sh qwen3-4b` komutunu bir kez daha çalıştır (kaldığı yerden devam eder).
  Yine farklıysa §2(a) madde 3 geçerli.

**Başarı ölçütü:** `make check` geçti. Submodule commit'i, `--version` çıktısı ve model SHA'sı birebir yukarıdaki gibi.

## Adım B — Sunucu doğrulaması
```bash
make server      # "llama-server up on :8080 ... flags_hash 956a2dc5124b6057a82db25aa10a7cb57e22bfff0babc8615bbc982fcd7bd4c7"
make smoke       # "ALL PASS: True"
make sanity      # "SANITY IDENTICAL"
git status --porcelain --untracked-files=no         # BOŞ olmalı (smoke/sanity yalnız izlenmeyen dosya yazar)
```
**Başarı ölçütü:** dördü de sağlanır ve flags_hash tam olarak `956a2dc5…bd4c7`. Bu değer `configs/main.yaml`'da
`expected_flags_hash` olarak durur; farklıysa koşucu zaten başlamaz.

## Adım C — Makineyi kayda geçir (dondurma penceresinden önceki son commit)
1. Dal aç: `git switch -c phase/6-main-<makine-kısa-adı>` (ör. `phase/6-main-mbp-m4pro`).
2. `docs/ENVIRONMENT.md` sonuna `## 7. Faz 6 makinesi (devir)` bölümü ekle. İçerik:
   - `sysctl hw.memsize hw.ncpu machdep.cpu.brand_string hw.perflevel0.physicalcpu` çıktısı,
   - `system_profiler SPHardwareDataType` (seri numarası, UUID ve Provisioning UDID satırlarını **çıkar**),
   - `sw_vers`,
   - model SHA, llama.cpp commit'i, flags_hash, smoke ve sanity sonuç satırları,
   - uv ve cmake sürümleri.
3. `docs/DECISIONS.md` tablosuna bir satır ekle. Biçim: `Tarih | Faz | Karar | Alternatifler | Gerekçe | Geri alınabilir mi?`
   `| <bugün> | 6 | Ana deney <makine modeli> üzerinde sıfırdan koşuldu (ön kayıt §13'teki Apple M5'ten donanım sapması; tek-makine ilkesi korunur). M5'teki 19 episodluk iptal edilmiş blok analize girmez | M5'te devam | M5 fansız, uzun yükte aşırı ısınma; tüm blok tek makinede olmalı | Hayır |`
4. `docs/PROGRESS.md` → "Uzun koşular" bölümüne tek satır ekle:
   `main: <bugün> başlıyor, makine <model>; koşu sırasında bu dosya güncellenmez (git dondurma penceresi)`.
5. Commit'le:
   ```bash
   git add docs/ENVIRONMENT.md docs/DECISIONS.md docs/PROGRESS.md && git commit -m "docs: phase 6 machine handoff record"
   git status --porcelain --untracked-files=no      # BOŞ
   ```
   Git kimliği ayarlı değilse kullanıcıdan adını ve e-postasını iste, `git config user.name/user.email` ile **yalnız bu
   depo** için ayarla.

## Adım D — Yük kabulünü bu makinede yeniden doğrula (~10 dk, alan `pilot`, analize girmez)
```bash
make run CONFIG=configs/loadcheck.yaml NAME=loadcheck_handoff
make check-integrity BLOCK=loadcheck_handoff
```
**Başarı ölçütü:** `runs/loadcheck_handoff/INTEGRITY.md` başında `**Sonuç: OK**` ve yük kuralı satırındaki bütün
değerler `True`. (`runs/loadcheck_handoff/` izlenmeyen bir dizindir; Adım F'deki commit'e girer.)

## Adım E — Ana deney (⏳ ~9–10 saat) — GİT DONDURMA PENCERESİ BAŞLAR
Kullanıcıya bir kez hatırlat: Mac prizde kalsın, kapak açık olsun, Claude Code penceresi kapanmasın. Sonra başlat:
```bash
scripts/start_main.sh       # temiz ağaç + aynı commit kontrolü, sunucu, nohup+caffeinate, runs/main/PID
```
**İzleme döngüsü.** Şu komutu **arka planda** çalıştır (Bash `run_in_background`). Komut 25 dakikaya kadar bekler,
bitince sana bildirim gelir:
```bash
scripts/watch_run.sh main 25
```
Çıktının son satırına göre hareket et:
- `RESULT: TICK` → kullanıcıya tek satır durum yaz (done/total, eta, ısı), sonra komutu yeniden arka planda başlat.
  Kullanıcıya en fazla saatte bir yaz; arada sessizce döngüye devam et.
- `RESULT: DONE` → Adım F.
- `RESULT: STALE` (heartbeat 10 dakikadan eski) veya `RESULT: RUNNER_NOT_RUNNING` →
  `tail -40 runs/main/runner.out` ve `tail -40 runs/server/llama-server.log` ile incele, sonra:
  ```bash
  kill "$(cat runs/main/PID)" 2>/dev/null; scripts/serve.sh stop; scripts/serve.sh start; scripts/start_main.sh
  ```
  Koşucu `runs/main/schedule.json`'dan kaldığı yerden devam eder. Tamamlanan episodlar atlanır, yarım kalanlar yeni
  `attempt` ile yeniden koşar. Kaç deneme yapılacağı ve sonra ne olacağı §2(b) tablosundadır.

**Ara kontrol (zorunlu).** `done ≥ 192` olunca (ilk blok) bir kez şunu çalıştır:
```bash
make check-integrity BLOCK=main
```
Tam blok bitmediği için "eksik birim" görmek **normaldir**. Bakılacak üç şey:
- seed uyuşmazlığı `0`,
- `kirli git: False` ve köken sabitleri tek değerli `True`,
- yük kuralı değerlerinin hepsi `True`.

Değilse §2(b) tablosundaki kararı uygula, soru sorma. Bu komut yalnız `runs/main/` altına yazar; dondurma
penceresini bozmaz.

**Kesinti olursa** (elektrik, uyku, çökme, Claude oturumunun kapanması): koşucu `nohup` ile çalıştığı için oturum
kapansa da sürer. Mac yeniden başladıysa `scripts/start_main.sh` çalıştır; script aynı commit'te olduğunu doğrular ve
devam eder. `infra_error` episodlarını koşucu aynı seed'lerle en fazla 3 kez otomatik yeniden dener; kayıtlar silinmez.

## Adım F — Bütünlük, arşiv, `data-main-v1` (Faz 6 çıkış kapısı) — DONDURMA PENCERESİ BİTER
```bash
make check-integrity BLOCK=main
# runs/main/INTEGRITY.md → "**Sonuç: OK**", beklenen 1152, tamamlanan 1152, seed uyuşmazlığı 0
make archive BLOCK=main          # *.jsonl.gz + runs/MANIFEST.json
```
- `Sonuç: OK` değilse arşivleme ve Adım G'yi atla. Sorunu Adım I'daki rapora yaz ve oradan devam et (§2(c)). Eksik
  birimler yalnız `infra_error_final` ise de aynısını yap: kayıtlar silinmez, sayıları raporlanır ve kararı kullanıcı
  sabah verir.
- `runs/MANIFEST.json`'da `release_asset_required: true` olan bir `.gz` varsa (> 90 MB), o dosyayı git'e **ekleme**;
  Adım H'de ayrı teslim edilir. Ham `.jsonl` dosyaları zaten `.gitignore`'da.
- `docs/PROGRESS.md`'yi güncelle:
  - Faz 6 satırını `DONE (<tarih>, tag data-main-v1)` yap.
  - Kanıt satırlarını ekle: INTEGRITY sonucu, birim sayısı, yük kuralı, infra_error sayısı, toplam süre. Hepsi
    `runs/main/INTEGRITY.md` ve `runs/main/progress.json`'dan kopyalanır.
  - Koşu sırasında yaşanan müdahaleleri tek satırlık notlar olarak ekle.
```bash
git add -A && git status --short | head -40     # runs/main/, runs/loadcheck_handoff/, runs/smoke|sanity, runs/MANIFEST.json, docs/PROGRESS.md (> 90 MB .gz varsa: git rm --cached)
git commit -m "exp: main block complete (1152/1152), integrity OK, archive + manifest"
git tag -a data-main-v1 -m "Main experiment data (1152 episodes), integrity OK"
```

## Adım G — Faz 7: dondurulmuş analiz ve rapor
```bash
make analysis DATA=runs/main OUT=results
make analysis DATA=runs/main OUT=/tmp/agentvar_rerun          # determinizm kontrolü (depo dışı)
shasum -a 256 results/numbers.json /tmp/agentvar_rerun/numbers.json   # iki hash EŞİT olmalı
make results-report DATA=runs/main OUT=results SUMMARY=docs/RESULTS_SUMMARY.md
make check
```
- Analiz bir hata verirse dondurulmuş koda dokunma. §2(c)'ye göre ilerle.
- `DEMO=` parametresini **verme**: bu gerçek ana veridir.
- **İnceleme (zorunlu kapı):** `methodology-reviewer` alt ajanını çalıştır. İnceleyeceği belgeler: `docs/RESULTS_SUMMARY.md`,
  `results/` (`numbers.json`, tablolar, `exploratory/`), `runs/main/INTEGRITY.md`, `docs/PREREGISTRATION.md`.
  Kontrol edeceği sorular:
  - iddia düzeyleri PROTOCOL §8 sınıflandırmasıyla uyumlu mu,
  - nedensellik dili doğru mu,
  - keşifsel analizler etiketli mi,
  - sıfır ayrışma üst sınırla mı verilmiş,
  - donanım sapması belirtilmiş mi.

  Raporu `docs/reviews/phase7_main_review.md`'ye yazsın, `VERDICT: OK` veya `VERDICT: BLOCK` ile bitirsin.
- BLOCK gelirse yalnız dondurulmamış rapor katmanında düzelt (`agentvar/reports/`, `agentvar/analysis/exploratory/`,
  ardından `make results-report` ile yeniden üret), testleri koş ve yeniden incelet. En fazla 2 tur. Düzeltme dondurulmuş
  bir dosyayı gerektiriyorsa §2(c)'ye göre ilerle.
- `VERDICT: OK` alınca:
  - `docs/PROGRESS.md`'de Faz 7'yi `DONE (<tarih>, tag results-v1)` yap. Kanıt olarak `numbers.json` hash'ini, yeniden
    koşu eşitliğini ve inceleme sonucunu yaz. "Sıradaki" alanına `Faz 9 (makale) — proje sahibi` yaz.
  - `docs/DECISIONS.md`'ye satır ekle: Faz 6–7 devredilen makinede tek oturumda yürütüldü; birleştirmeyi proje sahibi yapar.
```bash
git add -A && git commit -m "analysis: phase 7 confirmatory analysis + report on main data (reviewer OK)"
git tag -a results-v1 -m "Confirmatory results on data-main-v1"
```

## Adım H — Teslim
Birleştirmeyi (`main`'e merge) proje sahibi yapar. Sen `main` dalına dokunma.
1. Önce push'u dene:
   ```bash
   GIT_TERMINAL_PROMPT=0 git push origin phase/6-main-<makine-kısa-adı> data-main-v1 results-v1
   ```
2. Push başarısız olursa (yetki yok, kimlik doğrulama yok, depo bundle'dan klonlanmış) ya da başarılı olsa bile, her
   durumda yedek bir paket üret:
   ```bash
   git bundle create ~/Desktop/Bitirme-faz6-7.bundle phase/6-main-<makine-kısa-adı> data-main-v1 results-v1
   git bundle verify ~/Desktop/Bitirme-faz6-7.bundle
   ```
   Adım F'de > 90 MB olduğu için git dışında bırakılan `.gz` varsa onu da `~/Desktop/`'a kopyala.
   `runs/MANIFEST.json`'da SHA'sı yazılıdır.
3. Kullanıcıya, Masaüstündeki dosyaları proje sahibine göndermesini söyle. Proje sahibi bunları şöyle alır:
   `git fetch <bundle> 'refs/heads/*:refs/remotes/devir/*' 'refs/tags/*:refs/tags/*'`.

## Adım I — Kullanıcıya rapor (Türkçe, 5–10 satır)
Raporda şunlar olsun:
- makine ve toplam süre,
- 1152/1152 ve INTEGRITY sonucu, infra_error sayısı, yük kuralı,
- `numbers.json` hash eşitliği ve inceleme sonucu,
- **ana sonucun sınıflandırması**: `docs/RESULTS_SUMMARY.md`'deki ifade ve sayılar aynen,
- varsa sapmalar ve gece verilen kararlar (saatleriyle, §2(b)),
- **kullanıcıdan beklenen kararlar** varsa, numaralı kısa sorular olarak,
- teslim yolu (push edildi mi, bundle nerede).

Sayıları dosyalardan kopyala, yuvarlama ya da yorum ekleme.

## Kapsam dışı (bu oturumda yapılmaz)
- Faz 8 (tanı bloğu, C2; opsiyonel) ve Faz 9 (LaTeX makale, `v1.0`): proje sahibi yapar.
- `main` dalına merge ve `main`'e push.
- Analizi koşup sonuca bakarak herhangi bir konfigürasyonu, görevi, tekrar sayısını (r=6) veya eşiği değiştirmek.
- `brew upgrade`, macOS güncellemesi, `scripts/serve.sh` veya llama.cpp değişikliği.

## Oturum koparsa
Kullanıcı Claude Code'u depo kökünde yeniden açıp şunu yazar:
`docs/HANDOFF_PHASE6.md'yi oku ve kaldığın yerden devam et.`
Yeni oturum hangi adımda kalındığını şuradan anlar:
- `git log --oneline -3` ve `git tag`,
- `runs/main/progress.json` ve `scripts/watch_run.sh main 1`.

Koşu sürüyorsa (dondurma penceresi açıksa) doğrudan Adım E'nin izleme döngüsüne döner; PROGRESS'e yazmaz.
