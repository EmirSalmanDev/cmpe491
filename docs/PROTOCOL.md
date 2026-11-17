# PROTOCOL.md — Ev-v3 deney protokolü (tek doğru kaynak)

> Kaynak: `docs/source/` altındaki üç belge (Bitirme.pdf = orijinal plan, Ev_Versiyonu_v2.pdf, son_revizyon.pdf = Ev-v3 önerisi).
> Çelişki olursa öncelik: **son_revizyon (Ev-v3) > Ev-v2 > orijinal plan**. Bu dosya `protocol-v3` etiketine kadar
> düzenlenebilir; etiketten sonra donar (hook). `[PILOT]` işaretli değerler pilotta kesinleşir ve dondurmadan önce doldurulur.

## 0. Katkı cümlesi (hedef, henüz kazanılmış değil)
"On a fixed local quantized model and a multi-step tool-using agent, we measure in a controlled way the effects of sampling,
concurrent server load and bounded environment perturbations on behavioral consistency and verified task success —
in particular the load × environment interaction."
Deney bitmeden "contribution achieved", "first in the literature" yazılmaz.

**Özgünlük sayılmayanlar:** JSON ajan döngüsü, yeni küçük görev seti, Levenshtein metriği, bootstrap, seed eşleme,
ilk ayrışma adımı, açık kaynak kod. Bunlar araçtır; katkı bunlarla üretilen sınırları belli bilgidir.

## 1. Araştırma soruları ve hipotezler
| Kod | Soru | Ev-v3 cevabı |
|---|---|---|
| RQ1 | Her müdahale tek başına ne kadar tutarsızlık üretir? | Tek faktör kontrastları (referans hücre diğerleri 0) |
| RQ2 (ANA) | Greedy altında yükün tutarsızlık etkisi perturbasyon varken değişiyor mu? | `theta` (S×E | D0) |
| RQ3 | Ayrışma nerede başlar, sonucu ne sıklıkla değiştirir? | **Yalnız betimsel**: ilk ayrışma adımı + eylem–sonuç kategorileri |
| RQ4 | (opsiyonel, keşifsel) Uyarlanabilir tekrar tasarruf sağlar mı? | C2 fazı, ayrı seed domain |

Hipotezler yönlüdür ama sonuç ne çıkarsa raporlanır:
- H1: D0 altında S1, S0'a göre >0 eylem ayrışması üretir (CPU/Metal ve küçük modelde sıfır çıkabilir — bulgu).
- H2: D1 en büyük tek kaynaktır; S etkisi D0'da görünür, D1'de örnekleme gürültüsü içinde kaybolur.
- H3: E1 tutarsızlığı **değiştirir**. Not: E1 başarı olasılığını düşürürse `2p(1−p)` artmak zorunda değil (p 0.5→0.1 iken 0.50→0.18). "Her zaman artırır" yazılmaz.
- H_main: `theta ≠ 0` — yük etkisi perturbasyon altında farklıdır (yön önceden iddia edilmez; iki yönlü).

## 2. Faktörler
| Faktör | Düzey 0 | Düzey 1 |
|---|---|---|
| D decoding | greedy: `temperature=0` | `temperature=0.7, top_p=0.95`, sabit ve kaydedilmiş sampler zinciri, per-call seed |
| S yük | tek odak episod, arka plan yok | 1 odak episod + önceden tanımlanmış bağımsız arka plan yükü |
| E ortam | temiz, sabit liste sırası | **E1-v3** sınırlı bileşik perturbasyon (aşağıda) |

**Sunucu sabitleri (her iki S düzeyinde aynı):** model dosyası, backend (Metal), `--parallel 4`, `-t <sabit>`, `-c <4×slot_ctx>`,
`-ngl 99`, continuous batching ayarı, `--metrics`, `--slots`. İstek başına `cache_prompt=false`. `--parallel 1` yalnız ayrı kalibrasyondur.
Cache aç/kapat ayrı bir faktördür ve bu deneyde **manipüle edilmez**. Not: `cache_prompt=false` önceki isteğin önek
kullanımını engeller, mevcut üretimin KV mekanizmasını kapatmaz.

**S1 arka plan yükü (Faz 2 sonrası, kapalı döngü):** 3 arka plan istemcisi (diğer 3 slot), önceden üretilmiş sabit istem
havuzundan (`configs/bg_prompts.jsonl`, değişken uzunluk) **ardışık** istek gönderir: her istemci bir istek bitince sıradakini
hemen gönderir, böylece odak episod boyunca sürekli 3 arka plan isteği uçuştadır (yük yoğunluğu episod uzunluğundan ve dolayısıyla
E düzeyinden bağımsızdır; Faz 2 inceleme bulgusu M2). İstem/seed dizisi deterministiktir: `bg_seed = H(domain,"bg",task,rep)`,
istemci c için `random.Random(f"{bg_seed}|client|{c}")` ile çekilir ve episoddan önce diske yazılır. Arka plan istekleri
T=0.7 + dizi seed'i, `cache_prompt=false`. Odak episod, arka plan başladıktan sabit `lead_s=1.0` s sonra başlar. Kaydedilen: her odak
LLM çağrısı sırasında aktif slot sayısı (`/slots` örneklemesi, S0'da da), arka plan token uzunlukları, blok kimliği.
Odak episoddan sonra yeni arka plan isteği gönderilmez, uçuştakiler boşaltılır ve sunucu boşta beklenir.
Gerçekleşen yükün zamanlaması duvar saatine bağlıdır ve S1 tedavisinin parçasıdır; S1 episodları bit düzeyinde yeniden oynatılamaz.
Odak episodlar **birbirine yük oluşturmaz** (aynı anda tek odak episod). (Faz 2'de kalibre edilen Poisson modu yalnız kayıt içindir.)
**Ön kayıtlı yük kontrolü:** gerçekleşen yük (yüklü çağrı payı, ortalama aktif slot) E düzeyine ve çağrı indeksine göre θ'nın yanında raporlanır.

### E1-v3 (sınırlı bileşik perturbasyon)
- Uygun (eligible) araç denemesinde, durum değişiminden **önce** `p=0.10` geçici hata (`{"error":"transient","retryable":true}`), durum değişmez.
- Episod başına **en fazla 2 hata**; 2'ye ulaşınca sonraki denemelerde hata olasılığı 0.
- Liste döndüren araçların sonuç **sırası** `H(domain,"env",task,rep)` ile karıştırılır; nesne kimlikleri ve görev anlamı korunur.
- Bileşik yorum: liste sırası ile hata etkisinin ayrı payları **çıkarılmaz**.
- **Oracle koşulu:** her görevin oracle'ı izin verilen **bütün** liste sıralamalarında ≤10 başarılı araç çağrısıyla çözer
  ⇒ ≤2 ek hatayla 12 deneme bütçesine sığar. Test: tüm sıralamalar (küçükse tam numaralandırma, değilse ≥200 rastgele + kenar durumlar) × tüm hata yerleşimleri.

## 3. Ajan döngüsü
- Kendi döngümüz (~200–300 satır). Her LLM çağrısı tek JSON eylem üretir: `{"tool": "<name>", "args": {...}}` veya `{"tool":"finish","args":{}}`.
- JSON, sabit bir json_schema (`{"tool": enum[araçlar+finish], "args": object}`) ile kısıtlanır (Faz 0 kararı); kısıt bütün hücrelerde aynıdır ve şema hash'i loglanır.
- Bütçe: **12 araç çağrısı denemesi** (hatalı dönenler dahil). JSON ayrıştırma hatasında aynı adım için ≤2 yeniden üretim;
  bunlar ayrı **LLM çağrısı bütçesinde** (≤ 30) ve token bütçesinde sayılır. Adım başına ≤256 çıktı tokeni.
- Sabit sistem istemi, araç tanımları sabit sırada, argümanlar kanonik JSON. Düşünme modu olan modelde mod kapalı.
- İstem render: sohbet şablonu sabit (server `/apply-template` ya da yerel jinja; Phase 0 kararı), her istemin sha256'sı loglanır.
- Episod sonucu (`outcome`): `success | fail_verifier | fail_budget | fail_parse | infra_error`.
  12 araç denemesi dolduktan sonra model yine `finish` diyebilir (finish deneme sayılmaz); başka bir araç çağrısı yürütülmez ve
  `fail_budget` verir. Bu noktadan sonra ayrıştırılamayan çıktılar `fail_parse` ile bitebilir (yalnız başarısızlık etiketi değişir, başarı değil). `infra_error` aynı seed ile yeniden koşulur, her iki kayıt tutulur.

## 4. Görevler
- **24 ana görev** (dosya, envanter, takvim; 8 kolay 2–3 adım, 8 orta 4–6, 8 zor 7–10 dallanma/hata kurtarma) + **4 ayrı pilot görevi**.
- Sadece isim/ürün değiştirilmiş şablon yeni görev **sayılmaz**; `env-auditor` farklılığı denetler.
- Her görev: `initial_state`, `instruction` (İngilizce), `verify(final_state) -> (bool, details)` (hedef **ve** yasak yan etkiler),
  `oracle` (modelsiz eylem dizisi), `broken_solutions` (en az: eksik çözüm, yinelenen işlem, zararlı yan etki).
- Doğrulayıcı testleri: oracle geçer; her bozuk çözüm kalır.

## 5. Rastgelelik, bloklar, kalibrasyon
- Seed: `H(domain, stream, task_id, rep, call_idx) = int(sha256("|".join(...))[:16],16) % (2**31-1)`.
  domain ∈ {`calib`,`pilot`,`main`,`diag`,`c2`}; stream ∈ {`decode`,`env`,`bg`}. Python `hash()` **kullanılmaz**.
- CRN: ana deneyde aynı (task, rep) bütün hücrelerde aynı decode/env/bg seed'lerini kullanır.
- **Blok = tekrar indeksi.** Blok r içinde 24×8 (görev, hücre) çifti `H("main","order",r)` ile rastgele sıralanır. Bloklar sırayla koşar.
- Her odak episod öncesi: ortam sıfırlanır, arka plan boşaltılır, (gerekirse) slot'lar `/slots/<id>?action=erase` ile temizlenir.
- Kalibrasyon (ana deneyden önce, domain `calib`): (a) `--parallel 1` vs `4` boşta, (b) farklı önceki istek geçmişleri,
  (c) daha uzun sabit-seed tekrarları (≥10), (d) **n_probs açık/kapalı eşleştirmesi** (logprob almak kod yolunu değiştirebilir;
  ana deneyde n_probs bütün hücrelerde aynı değerde sabitlenir), (e) S1'de yükün gerçekten uygulandığının kanıtı (aktif slot dağılımı).
  "Üç aynı çıktı determinizm kanıtı değildir" — kalibrasyon raporu bunu açıkça söyler.

## 6. Log şeması (JSONL, `schema_version: 2`)
Adım satırı: `run_id, schema_version, config_hash, git_sha, model{name,file_sha256,quant}, server{commit,flags_hash},
domain, block, cell{D,S,E}, task_id, difficulty, rep, seeds{decode_call,env,bg}, step, llm_call_idx, prompt_sha256, prompt_tokens,
completion{text, tokens, top_logprobs}, parse{ok, retries}, tool_call{name,args_canonical}, observation{text_sha256, fault, list_permuted},
serving{active_slots_samples, bg_inflight, queue_wait_ms}, virtual_time, wall_ms`.
Episod özeti satırı (`type: "episode"`): `outcome, success, n_tool_attempts, n_llm_calls, total_tokens, faults_injected,
action_sequence_canonical, verifier_details, wall_ms`.
Arka plan istekleri ayrı dosyada (`bg.jsonl`): istem id, nominal/gerçek geliş, token sayıları, bekleme.
v2 (Faz 2) ekleri: `serving.active_at_start` (istek gönderilmeden hemen önce işlenen slot sayısı), `serving.id_slot`, `serving.timings`;
episod satırında `load` bloğu (S düzeyi, arka plan oranı, istek/hata sayısı, boşaltma ve boşta-bekleme süreleri, `/metrics` önce/sonra).
`/slots` örneklemesi **S0 ve S1'de aynı şekilde** yapılır (ölçüm yükü iki düzeyde eşit).

## 7. Ölçütler ve analiz (dondurulacak)
- **Birincil:** `V_c = mean_i 2·p_ic(1−p_ic)`; görev tahmincisi `2k(r−k)/(r(r−1))` (i.i.d. tekrar altında yansız; yeni metrik diye sunulmaz).
- **Ana kontrast:** `theta = [V(D0,S1,E1) − V(D0,S0,E1)] − [V(D0,S1,E0) − V(D0,S0,E0)]`.
- **Destekleyici:** normalize eylem uzaklığı (kanonik araç çağrısı dizileri arası ortalama ikili Levenshtein / uzun dizi uzunluğu);
  aynı `theta` kontrastı uzaklık için de. Ortalama başarı, pass^k, maliyet (adım, token, duvar saati, tok/s), hata türleri.
- **Betimsel (RQ3):** ilk ayrışma adımı (araç çağrısı ve token düzeyi), ayrışma tokeninde ilk iki aday logprob farkı,
  eylem–sonuç kategorileri: {aynı yol & ikisi başarılı, farklı yol & ikisi başarılı, ikisi başarısız (aynı/farklı yol), uyuşmaz sonuç}.
  4 koşunun 6 çifti 6 bağımsız gözlem değildir.
- **Önceden belirlenmiş kontrast ailesi (≤6):** theta (birincil); S|D0,E0; E|D0,S0; D|S0,E0; S×D | E0; theta_distance. Holm (birincil hariç).
- **Çıkarım hedefi:** sabit 24 görevlik panel. Birincil aralık yöntemi **A** (Faz 4 bilinen-p simülasyonu ile seçildi: r=6'da tüm senaryolarda kapsam ≥0.93 olan ve en bilgilendirici yöntem; `docs/PILOT.md` §5), adaylar:
  (A) tekrar bloklarını ayrık çiftlere bölüp çift başına theta (r=4 → 2 çift; seyrek olayda kırılgan),
  (B) bağımsız Bernoulli altında görev×hücre p'leri için eşzamanlı Clopper–Pearson sınırları → V ve theta'ya muhafazakâr taşıma,
  (C) tekrar içi bootstrap (görevler sabit, tekrarlar görev×hücre içinde yeniden örneklenir).
  Görev bootstrap'ı yalnız **yaklaşık duyarlılık analizi** olarak etiketlenir (gelecek görevlere kapsama garantisi vermez).
  Seçilen yöntem bilinen-p sentetik senaryolarda kalibrasyon kontrolünden geçer (≥1000 sim/senaryo).
- Sıfır ayrışma gözlendiğinde sıfır genişlikli bootstrap aralığından "etki yok" çıkarılmaz; üst sınır (ör. "kural-3") verilir.

## 8. Önem eşiği ve sonuç sınıflandırması
- Pratik önem eşiği **`delta = 0.10`** (mutlak uyuşmazlık olasılığı farkı; gerekçe `docs/PREREGISTRATION.md` §6) ana deneyden önce donduruldu; sonuca bakarak değiştirilmez.
| Sınıf | Koşul | İzin verilen iddia |
|---|---|---|
| Bilgilendirici etki | Aralık 0'ı dışlar ve etki/görev örnekleri/sonuç ilişkisi açıklanabilir | Dar kapsamlı yeni ampirik bilgi |
| Hassas sınır | Aralık tamamen `[−delta, +delta]` içinde | Yalnız test edilen sistem için pratik önemsizlik sınırı |
| Sonuçsuz | Aralık hem ihmal edilebilir hem önemli değerleri içeriyor | "Etki yok" ve "katkı kesinleşti" **denemez**; kapsam/bütçe tartışılır |

## 9. Bütçe
| Aşama | Hesap | Episod | Domain |
|---|---|---|---|
| Kalibrasyon | değişken | ~50–100 | calib |
| Pilot (ayrı görevler) | 4 görev × 8 hücre × 3 tekrar | 96 | pilot |
| Zorluk kalibrasyonu (ana görevler) | 24 × {D0S0E0, D1S0E1} × 2 | 96 | pilot (analize girmez) |
| **Ana C1** | 24 × 8 × **r=6** (Faz 4 pilot/simülasyon sonrası; `docs/PILOT.md`) | **1152** | main |
| Sabit-seed tanı (ops.) | 6 görev × 2 yük × 6 tekrar, D1/E0, aynı decode seed | 72 | diag |
| C2 (ops., keşifsel) | `[C2 fazında]` | — | c2 |
r, ana deney başlamadan önce sabitlenir. **Pozitif sonuç bulana kadar tekrar artırmak yasaktır.**

## 10. Asgari teslim paketi
Öncüllerden farkı açıklayan bir sayfa; dondurulmuş protokol + sürümler; oracle/doğrulayıcı kontrolleri; eksiksiz 8 hücre;
ana kontrast + belirsizlik + sınıflandırma; eylem–sonuç örnekleri; tüm sayıların loglardan üretildiği analiz; genelleme sınırları.

## 11. Konumlandırma (related work iskeleti)
Yakın öncüller (son revizyon): Patodiya 2026 (llama.cpp/GGUF cache & kuantizasyon ayrışması; cache-hit/recompute oranları ≠ tekrar
kararsızlığı), Yagubyan 2026 (mini ofis, normalize araç dizisi uzaklığı, ilk ayrışma), Wiedmann vd. 2026 & MASEval (sistem düzeyi
değerlendirme), Shen vd. 2026 (pilot + Neyman — P1'in öncülü), Cheng vd. 2026 (tekrar bütçesi, sonlu havuz), Abichandani vd. 2026 (RSD).
Orijinal plandan: Durai vd. 2026, Thinking Machines 2025, Atil vd. 2024, Mustahsan vd. 2026, Miller 2024, τ-bench, Kapoor vd. 2024.
"Mevcut çalışmalar yalnız tek çağrıya veya toplam varyansa bakıyor" ifadesi **kullanılmaz** (revizyon: fazla geniş ve yanlış).
Dar alan: bu belirli D/S/E müdahalelerinin, doğrulanmış sonuçlarla birlikte, özellikle S×E koşullu etkisi.
