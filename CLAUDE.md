# CLAUDE.md — agentvar (Bitirme Projesi 1, Ev-v3)

Bu dosya her oturumda otomatik yüklenir. Kısa tutulmuştur; ayrıntılar bağlantılı dosyalardadır.
**Önce oku:** `PLAN.md` (fazlar ve kapılar) → `docs/PROGRESS.md` (nerede kaldık) → `docs/PROTOCOL.md` (bilimsel protokol, tek doğru kaynak).
Ajan/skill listesi: `AGENTS.md`.

## 1. Proje tek paragrafta
Aynı görev aynı ajanla tekrar çalıştırıldığında sonuç ve eylem dizisi neden değişiyor? Sabit, yerel, kuantize bir
modelde (llama.cpp `llama-server`, Apple Silicon/Metal) üç müdahaleyi faktöriyel açıp kapatıyoruz:
**D** decoding (greedy / örnekleme), **S** sunucu yükü (tek odak episod / odak + arka plan yükü),
**E** ortam (temiz / sınırlı bileşik perturbasyon). 2×2×2 = 8 hücre, 24 görev, r=4 tekrar (pilot sonrası r=6 olabilir).
**Ana katkı (C1):** greedy altında **S×E etkileşimi** — `theta = [V(D0,S1,E1) − V(D0,S0,E1)] − [V(D0,S1,E0) − V(D0,S0,E0)]`,
`V` = iki bağımsız koşunun farklı başarı sonucu verme olasılığı. **C2** (uyarlanabilir tekrar) yalnız opsiyonel keşifsel fazdır,
ana iddiaya asla bağlanmaz. Test edilen ajan yerel modeldir; Claude kodu, görevleri, analizi ve raporu yazar.

## 2. Pazarlıksız bilimsel kurallar (ihlal = iş geri alınır)
1. **Sayı uydurma yok.** Rapordaki her sayı `results/` altındaki makine üretimli bir dosyadan gelir (LaTeX makrosu ile). Elle sayı yazılmaz.
2. **Literatür uydurma yok.** Erişemediğin makale için "erişilemedi" yaz. Atıf yalnız gerçekten okunan/doğrulanan kaynağa.
3. **Dondurulmuş protokol.** `protocol-v3` etiketinden sonra `docs/PREREGISTRATION.md`, `agentvar/analysis/confirmatory/` ve
   `docs/PROTOCOL.md` değişmez (hook engeller). Sonradan eklenen her analiz `agentvar/analysis/exploratory/` altına gider ve raporda "exploratory" diye etiketlenir.
4. **Seed alanları ayrık.** `H(domain, stream, task, rep, call)`; domain ∈ {`calib`,`pilot`,`main`,`diag`,`c2`}. Bir domain'in verisi başka amaçla kullanılmaz.
5. **Sessiz eleme yok.** Başarısız/altyapı hatalı episodlar silinmez; `outcome` alanıyla loglanır, sayıları raporlanır.
6. **LLM yargıç yok.** Başarıyı yalnız kod tabanlı son-durum doğrulayıcısı belirler.
7. **Gizli değişkenlik kaynağı yok.** Ajan döngüsünde çerçeve (LangChain vb.) yok; gerçek saat, ağ, seed'siz rastgelelik yok; `cache_prompt=false`; JSON kanonik (sıralı anahtar).
8. **"Gözlenmedi" ≠ "etki yok".** Sıfır ayrışma üst güven sınırıyla raporlanır; sonuç sınıflandırması `docs/PROTOCOL.md §8`'e göre yapılır.
9. **Nedensellik dili:** randomize müdahalelerin (D/S/E) toplam etkisi nedensel yorumlanabilir; "ilk farklı eylem başarısızlığa neden oldu" iddiası gözlemle kurulamaz.

## 3. Çalışma biçimi (otonom, uzun adımlar)
- Kullanıcı genelde yalnız şunu yazar: **"PLAN.md'deki sıradaki fazı yürüt"** veya **"Faz N'i yürüt"** veya **"devam"**.
  Bunu alınca `phase-execution` skill'ini yükle ve fazı **bitirene kadar** çalış. Ara onay isteme.
- **Durma koşulları yalnızca:** (a) PLAN.md'de 🧑 işaretli insan kapısı, (b) geri alınamaz ve iki yöne de makul giden karar,
  (c) dondurulmuş protokolü değiştirme ihtiyacı, (d) aynı hatada 3 farklı yaklaşım başarısız. Bunlar dışında **makul olanı seç,
  `docs/DECISIONS.md`'ye yaz, devam et.**
- Bağlam yönetimi: büyük/paralel işleri `AGENTS.md`'deki alt ajanlara ver. Her alt-adım sonunda `docs/PROGRESS.md`'yi güncelle;
  oturum `/clear` sonrası yalnız PROGRESS.md + PLAN.md ile devam edebilmeli.
- **Git dondurma penceresi (istisna):** temiz ağaç isteyen bir blok (`main`, `pilot`, `diag`, `c2`) koşarken, başlatmadan
  arşiv commit'ine kadar izlenen **hiçbir** dosya değiştirilmez/commit'lenmez — PROGRESS güncelleme kuralı bu sürede askıdadır,
  notlar koşu bitince yazılır. Sebep: `integrity.py` blokta tek ve temiz `git_sha` ister. Devredilen makinede tek giriş: `BASLA.md` → `docs/HANDOFF_PHASE6.md`.
- Her faz sonunda: testler yeşil → `methodology-reviewer` incelemesi (kapı fazlarında zorunlu) → PROGRESS güncel → commit → merge → push.
- Kullanıcıya rapor: faz sonunda 5–10 satır özet (ne bitti, kapı ölçütü sonucu, kullanıcının yapması gereken varsa o).

## 4. Ortam ve komutlar
- macOS, Apple Silicon (arm64), Metal. Python yönetimi `uv` (Python 3.12). R kullanılmaz.
- llama.cpp kaynaktan **sabit commit**'te derlenir (`third_party/llama.cpp`, commit `docs/ENVIRONMENT.md`'de). Model `models/` altında, SHA-256 kayıtlı, **git'e girmez**.
- Uzun koşular: `caffeinate -dimsu` altında, `nohup` ile, log `runs/<block>/` altına; runner **resume** eder.

```bash
make setup        # uv sync + pre-commit
make server       # llama-server'ı protokoldeki sabit bayraklarla başlat (scripts/serve.sh)
make test         # pytest -q (hızlı birim + doğrulayıcı + oracle testleri; sunucu gerektirmez)
make sanity       # D0·S0·E0 determinizm sağlaması (sunucu gerekir)
make calib        # kalibrasyon paketi → docs/CALIBRATION.md
make pilot        # ayrı pilot → docs/PILOT.md
make run BLOCK=main CONFIG=configs/main.yaml   # ana deney (resume eder)
make analysis     # dondurulmuş analiz → results/
make paper        # paper/ → paper/build/main.pdf
make check        # lint + test + check-numbers + check-integrity
```
Komutlar henüz yoksa ilgili fazda oluşturulur; Makefile tek giriş noktasıdır.

## 5. Kod kuralları
- Paket: `agentvar/` (`serving/ agent/ env/ runner/ tracelog/ analysis/{confirmatory,exploratory}/ reports/`). `logging` adı stdlib ile çakışır, kullanma.
- Ortam saf fonksiyon: `tool(state, args) -> (new_state, response)`; perturbasyon ortamın **etrafında** sarmalayıcıdır.
- Tip ipuçları, `ruff` + `pytest`. Her yeni modül testle gelir. Yavaş/sunuculu testler `@pytest.mark.server`.
- Config'ler YAML (`configs/`), her episod kaydında `config_hash` (kanonik YAML'ın sha256'sı).
- Log şeması: `docs/PROTOCOL.md §6`. Şema değişirse `schema_version` artar.

## 6. Git kuralları
- Tek kişi akışı: `main` korunur; her faz `phase/<N>-<slug>` branch'inde; faz kapısı geçince `--no-ff` merge + push.
- Küçük, anlamlı commit'ler (Conventional Commits: `feat:`, `fix:`, `exp:`, `docs:`, `analysis:`).
- **Global gitignore CLAUDE.md'yi gizliyor:** bu dosyayı ve `.claude/` altını her zaman zorla ekle:
  `git add -f CLAUDE.md .claude/` (gerekirse `git check-ignore -v CLAUDE.md` ile kontrol et).
- Kapılarda etiket: `env-v1`, `tasks-v1`, `protocol-v3` (dondurma), `data-main-v1`, `results-v1`, `v1.0`.
- `main` üzerinde force-push yapma; faz branch'lerinde gerekirse `--force-with-lease`.
- Commit edilmez: `models/`, `third_party/llama.cpp/build/`, `.venv/`, büyük ham log'lar (>90 MB parça → `runs/` gzip + GitHub Release asset, SHA `runs/MANIFEST.json`'da).

## 7. Raporlama dili
- Kod, yorumlar, makale: **İngilizce**. `docs/` altındaki çalışma notları ve kullanıcıya özetler: **Türkçe**.
- Makale LaTeX (`paper/`); Methods'ta "AI assistance" alt bölümü zorunlu (Claude'un hangi işleri yaptığı).
