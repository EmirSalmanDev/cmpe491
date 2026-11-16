# DECISIONS.md — Karar günlüğü (append-only)

Biçim: `Tarih | Faz | Karar | Alternatifler | Gerekçe | Geri alınabilir mi?`

| Tarih | Faz | Karar | Alternatifler | Gerekçe | Geri alınabilir? |
|---|---|---|---|---|---|
| 2026-11-16 | — | Hedef protokol Ev-v3 (son revizyon); ana katkı C1 S×E etkileşimi (greedy) | Ev-v2 olduğu gibi; orijinal 18 hücre | Revizyon: Ev-v2'de oracle bütçe hatası, seed sızıntısı riski, C2 öncülü (Shen vd.) | Hayır (dondurmadan sonra) |
| 2026-11-16 | — | C2 yalnız opsiyonel keşifsel faz (Faz 8), domain `c2` | Ana planda zorunlu; tamamen çıkar | Revizyon önerisi + kullanıcı tercihi | Evet |
| 2026-11-16 | — | Tek kişi, branch-per-phase, Claude merge eder | PR akışı | Kullanıcı tek kişi | Evet |
| 2026-11-16 | — | Makale İngilizce LaTeX; docs Türkçe | Türkçe Markdown | Kullanıcı tercihi; workshop makalesine dönüşebilir | Evet |
| 2026-11-16 | — | Platform macOS Apple Silicon, llama.cpp Metal, R yok (Python-only analiz) | GLMM (R) | Ev-v3 GLMM'i kaldırdı; tek dil daha az risk | Evet |
| 2026-11-16 | 0 | llama.cpp revizyon referans commit'i `dd099a6` (b12413) olduğu gibi kullanıldı; git submodule olarak sabitlendi | En yakın release tag; vendored kopya | Sorunsuz derlendi, gerekli bayraklar (`--slots`, `--metrics`, `--no-kv-unified`, `--cache-ram`) mevcut; submodule commit'i git'te izlenebilir kılar | Evet (Faz 5 öncesi) |
| 2026-11-16 | 0 | Sunucu bayraklarına PROTOCOL §2'ye ek olarak açık sabitler: `-fa on -b 2048 -ub 512 --seed 0 --no-kv-unified --no-context-shift --cache-ram 0 --no-cache-idle-slots --cache-reuse 0 --reasoning off -tb 4` | Varsayılanlara güvenmek | Bu sürümde `-fa auto` ve 8 GiB RAM istem önbelleği varsayılan; ikisi de gizli değişkenlik kaynağı olabilir. Açık bayrak = sürüm değişse de aynı davranış | Evet (Faz 5 öncesi) |
| 2026-11-16 | 0 | Model indirme: `hf download` yerine pinli HF revizyon URL'si + `curl -C -` (`scripts/fetch_models.sh`) | `hf download` | Yavaş/kesintili ağda `hf` (xet) 6 MB'ta takıldı; curl devam ettirilebilir ve revizyon URL'de sabit | Evet |
| 2026-11-16 | 0 | Kuantizasyon Q8_0 (bartowski GGUF'ları, revizyon hash'leri `scripts/fetch_models.sh`'te) | Q4_K_M | RAM 24 GB ≥ 16 GB (PLAN kuralı) | Evet |
| 2026-11-16 | 0 | Sampler zinciri her iki D düzeyinde açık ve aynı: `["top_k","top_p","min_p","temperature"]`, `top_k=0, min_p=0`, cezalar nötr; D0 `temperature=0, top_p=1`, D1 `0.7/0.95`; `n_probs=5` her hücrede (`agentvar/serving/params.py`) | Sunucu varsayılan zinciri | Varsayılan zincir sürümle değişebilir; açık liste loglanabilir ve D0/D1 yalnız iki parametrede farklı (testli) | Evet (Faz 5 öncesi) |
| 2026-11-16 | 0 | İstem render: sunucunun `/apply-template` uç noktası (modelin GGUF içi jinja şablonu, `--jinja`), render edilen dize sha256 ile loglanır | Yerel Python jinja2 render | Sunucu ile aynı şablon motoru → şablon uyumsuzluğu riski yok; duman testinde ×3 aynı dize; sabit commit ile şablon motoru sabit. Ek bağımlılık yok | Evet (Faz 5 öncesi) |
| 2026-11-16 | 0 | JSON kısıtı: her LLM çağrısında `json_schema` = `{"tool": enum[araçlar + finish], "args": object}` (sunucu GBNF'e çevirir), bütün hücrelerde aynı; şema hash'i loglanır | Kısıtsız + parse retry; elle GBNF | Probe: Qwen kısıtsız 9/10 (1 bozuk JSON: `"args:{}`), kısıtlı 10/10. Kısıt parse hatasını bir varyans kaynağı olmaktan çıkarır; args içi şema serbest bırakıldı (araç düzeyi hatalar ortamda kalsın). Kısıtın çıktıyı değiştirip değiştirmediği Faz 2'de ölçülür | Evet (Faz 5 öncesi) |
| 2026-11-16 | 0 | Slot silme (`/slots?action=erase`) kullanılmıyor | `--slot-save-path` eklemek | Bu sürümde erase 501 döndürüyor; `cache_prompt=false` + `--cache-ram 0` altında `cache_n=0`. Etkisi Faz 2 kalibrasyon (b) ile test edilecek | Evet |
