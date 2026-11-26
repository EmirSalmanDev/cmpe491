# ENVIRONMENT.md — Donanım, yazılım ve sunucu sabitleri

Kayıt tarihi: 2026-11-16 (Faz 0). Bu dosyadaki değerler ana deney öncesi (Faz 6 ön kontrol) yeniden doğrulanır.

## 1. Donanım
| Alan | Değer | Kaynak komut |
|---|---|---|
| Makine | MacBook Air (Mac17,3), **fansız** | `system_profiler SPHardwareDataType` |
| Çip | Apple M5 | `sysctl machdep.cpu.brand_string` |
| Çekirdek | 10 (4 performans "Super" + 6 verimlilik) | `sysctl hw.ncpu hw.perflevel0.physicalcpu hw.perflevel1.physicalcpu` |
| Bellek | 24 GB (`hw.memsize: 25769803776`) | `sysctl hw.memsize` |
| İşletim sistemi | macOS 27.0.1 (build 26A434) | `sw_vers` |
| Disk boş | ~595 GiB | `df -h` |

**Not (termal):** MacBook Air fansızdır; uzun koşularda termal kısma (throttling) tok/s'yi düşürebilir. Bu duvar saatini etkiler;
çıktı metnini etkileyip etkilemediği Faz 2 kalibrasyonunda ayrıca bakılır. Uzun koşular prizde, kapak açık, `caffeinate` altında.

## 2. Yazılım
| Bileşen | Sürüm |
|---|---|
| Xcode CLT / clang | Apple clang 17.0.0 (clang-1700.6.3.2) |
| cmake | 4.3.3 |
| uv | 0.12.21 |
| Python | 3.12 (uv yönetimli, `.python-version`) |

## 3. llama.cpp (sabit)
- Depo: `third_party/llama.cpp` (git submodule), **commit `dd099a6bf30c50627f6ae18915fbb687539a704d`** (build 12413, 2026-11-15) — revizyonun referans commit'i; sorunsuz derlendi.
- Derleme: `cmake -B build -DGGML_METAL=ON -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF && cmake --build build -j 8 --target llama-server llama-cli` (`make llama`).
- `llama-server --version`: `version: 1.0.0-dev (build 12413, commit dd099a6bf)`, `built with AppleClang 17.0.0.17000603 for Darwin arm64`.
- Tam `--help` çıktısı: `docs/llama-server-help.txt` (bayrak adları buradan doğrulandı).

## 4. Sunucu bayrakları (PROTOCOL §2; S0 ve S1'de aynı) — `scripts/serve.sh`
```
llama-server -m models/<model>.gguf --host 127.0.0.1 --port 8080
  --parallel 4 -c 32768 --no-kv-unified          # 4 slot × 8192 bağlam, slot başına ayrık KV
  -t 4 -tb 4 -ngl 99 -fa on -b 2048 -ub 512 --seed 0
  --cont-batching --no-context-shift
  --cache-ram 0 --no-cache-idle-slots --cache-reuse 0
  --jinja --reasoning off --metrics --slots
```
Gerekçeler (ayrıntı `docs/DECISIONS.md`):
- `-t 4`: performans çekirdeği sayısı. `-fa on`, `-b/-ub`: varsayılan `auto`/örtük değerler yerine açık sabit.
- `--no-kv-unified`: bu sürümde `--parallel` açık verildiğinde varsayılan zaten kapalı; açıkça yazıldı.
- `--cache-ram 0 --no-cache-idle-slots --cache-reuse 0`: sunucunun RAM'deki istem önbelleği (bu sürümde varsayılan 8192 MiB) ve
  boşta slot önbelleği **gizli değişkenlik kaynağı** olabilir; istek düzeyinde `cache_prompt=false` ile birlikte kapatıldı.
- `--reasoning off`: düşünme modu kapalı (PROTOCOL §3).
- Ortamdaki `LLAMA_ARG_*` değişkenleri `serve.sh` içinde temizlenir. Tam komut `runs/server/server_cmd.txt`, `flags_hash` = model yolu
  basename'e indirgenmiş bayrak listesinin sha256'sı (`runs/server/flags_hash.txt`).

## 5. Model
**Seçilen:** Qwen3-4B-Instruct-2507 (non-thinking), Q8_0 — `models/Qwen_Qwen3-4B-Instruct-2507-Q8_0.gguf`
- Kaynak: `bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF` @ revizyon `ae44f08e1392f39c0e474af10c3ff8355c8b6688`
- Boyut 4 280 405 216 bayt; **SHA-256 `260b5b5b6ad73e44df81a43ea1f5c11c37007b6bac18eb3cd2016e8667c19662`** (HF `X-Linked-ETag` ile eşleşti)
- Sohbet şablonu: ChatML (GGUF içi jinja), tarih/saat enjeksiyonu yok.

Değerlendirilen diğer adaylar (indirildi, kullanılmıyor):
| Model (Q8_0) | Revizyon | SHA-256 |
|---|---|---|
| Llama-3.2-3B-Instruct (bartowski) | `5ab33fa94d1d04e903623ae72c95d1696f09f9e8` | `b5607b5090a8280063fff2d706bb3408ca6542341b06aab39c3eca0a28575921` |
| Phi-4-mini-instruct (bartowski) | `7ff82c2aaa4dde30121698a973765f39be5288c0` | `a12f242c4ee379b9da91673e5d78b30bfacfe4fd86a0b2259d2ecad5d93cb6c7` |

Probe (`scripts/model_probe.py`, 10 sabit JSON-eylem istemi, greedy, domain `calib`; ham çıktı `runs/probe/*.json`):
| Model | Kısıtsız parse / doğru araç / doğru arg | `json_schema` ile | tok/s (ort.) | Not |
|---|---|---|---|---|
| Qwen3-4B-Instruct-2507 | 9 / 9 / 9 | 10 / 10 / 10 | 28.1 | 1 bozuk JSON (`"args:{}`) |
| Phi-4-mini-instruct | 9 / 9 / 9 | 10 / 10 / 10 | 28.0 | 1 bozuk JSON (`35.5"`) |
| Llama-3.2-3B-Instruct | 10 / 8 / 8 | 10 / 8 / 8 | 32.9 | Şablon **gerçek tarihi** enjekte ediyor (`Today Date: 16 Nov 2026`) |

## 6. Duman testi sonuçları (`make server && make smoke`; ham çıktı `runs/smoke/qwen3-4b.json`)
Model: Qwen3-4B-Instruct-2507 Q8_0, bayraklar §4, `flags_hash 956a2dc5124b6057a82db25aa10a7cb57e22bfff0babc8615bbc982fcd7bd4c7`. 2026-11-16: **12/12 PASS**.
| Kontrol | Sonuç |
|---|---|
| `/health`, `/metrics` (Prometheus, `llamacpp:` önekli) | 200 |
| `/slots` | 4 slot; alanlar yalnız `id, is_processing, n_ctx, speculative` (aktif slot sayımı için `is_processing` yeterli) |
| `/apply-template` ×3 | aynı dize (sha256 `ec94db2e…`); ChatML biçimi, varsayılan sistem istemi eklemiyor |
| Greedy ×3 aynı istem | birebir aynı metin; greedy'de seed değişimi metni değiştirmiyor |
| D1 seed | aynı seed → aynı metin; seed 42–45 → 4 farklı metin |
| `cache_prompt=false` | yinelenen istekte `timings.cache_n = 0` (önek yeniden kullanımı yok). Not: `generation_settings` bu alanı geri yansıtmıyor; kanıt `cache_n`. |
| `n_probs=5` | `completion_probabilities[i].top_logprobs` 5 aday (`id, token, logprob, bytes`) |
| `json_schema` kısıtı | D0 ve 5×D1'de geçerli JSON eylem |
| `POST /slots/<id>?action=erase` | **501** — bu sürümde `--slot-save-path` gerektiriyor. `cache_prompt=false` + `--cache-ram 0` ile önceki KV kullanılmadığı (`cache_n=0`) için slot silme kullanılmıyor; Faz 2 kalibrasyonunda (b) "farklı önceki istek geçmişi" ile ayrıca test edilecek. |

"Üç aynı çıktı determinizm kanıtı değildir" — bu yalnız işlevsellik testidir; determinizm Faz 1 sağlaması ve Faz 2 kalibrasyonunda ölçülür.

## 7. Faz 6 makinesi (devir)
Ana deney (1152 episod, alan `main`) bu makinede sıfırdan koşuldu (2026-11-25). Ön kayıttaki fansız MacBook Air (Apple M5)
yerine aynı yonga ailesinde (Apple M5) fanlı bir MacBook Pro; tek-makine ilkesi korunur (bkz. `docs/DECISIONS.md`).

```
$ sysctl hw.memsize hw.ncpu machdep.cpu.brand_string hw.perflevel0.physicalcpu
hw.memsize: 17179869184
hw.ncpu: 10
machdep.cpu.brand_string: Apple M5
hw.perflevel0.physicalcpu: 4

$ system_profiler SPHardwareDataType   (seri no, UUID, Provisioning UDID çıkarıldı)
      Model Name: MacBook Pro
      Model Identifier: Mac17,2
      Model Number: MDE54LL/A
      Chip: Apple M5
      Total Number of Cores: 10 (4 Super and 6 Efficiency)
      Memory: 16 GB
      System Firmware Version: 20457.1.29
      OS Loader Version: 18000.161.10.701.1

$ sw_vers
ProductName:		macOS
ProductVersion:		26.7.1
BuildVersion:		25G241
```
- Model SHA-256: `260b5b5b6ad73e44df81a43ea1f5c11c37007b6bac18eb3cd2016e8667c19662` (beklenenle aynı).
- llama.cpp: `dd099a6bf30c50627f6ae18915fbb687539a704d`; `llama-server --version` → `version: 1.0.0-dev (build 12413, commit dd099a6bf)`, AppleClang 21.0.0.21000334.
- `make server` → `llama-server up on :8080 ..., flags_hash 956a2dc5124b6057a82db25aa10a7cb57e22bfff0babc8615bbc982fcd7bd4c7`.
- `make smoke` → `ALL PASS: True -> runs/smoke/smoke.json`.
- `make sanity` → `SANITY IDENTICAL -> runs/sanity/run03`.
- `make check` → `798 passed, 1 skipped`.
- uv 0.13.10 (e3e7c1eac 2026-11-24, aarch64-apple-darwin); cmake 4.4.5 (`uv tool install cmake`). sudo/Homebrew kullanılmadı.
