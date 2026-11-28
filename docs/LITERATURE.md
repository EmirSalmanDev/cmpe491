# LITERATURE.md — literatür notları (çalışma belgesi)

> Kapsam: `docs/PROTOCOL.md §11`'de adı geçen kaynaklar + aylık tarama bulguları.
> Başlıklar/URL'ler olduğu gibi; notlar Türkçe. Erişim tarihi (aksi belirtilmedikçe): **2026-11-16**.
> `paper/refs.bib` henüz yazılmadı (Faz 9). Aşağıdaki BibTeX blokları yalnız künyesi birincil sayfadan
> (arXiv abs / resmi sayfa) doğrulanan girişler içindir.

## Yöntem ve durum etiketleri

- `read (full text)`: tam metin (arXiv HTML / blog sayfası) çekildi ve hedefli sorularla (ne ölçtü / neyi sabitledi /
  S veya E manipülasyonu var mı) sorgulandı. **Uyarı:** okuma bir web-çekme aracı üzerinden yapıldı; satır satır insan
  okuması değildir. Makaleye konacak her sayı Faz 9'da PDF'den tekrar kontrol edilmelidir. Uzun sayfalarda
  okunmayan kuyruk kısmı ayrıca belirtilmiştir.
- `abstract only`: yalnız arXiv abs / konferans sayfasındaki özet görüldü. Özetin ötesinde bilgi yazılmaz.
- `erişilemedi`: kaynak sayfası açılamadı; içerik özetlenmez.

Her giriş 3 satır: **Ölçtü** / **Sabit tuttu** / **Bu projeden farkı**.

### Durum sayımı
| Durum | Sayı | Kaynaklar |
|---|---|---|
| read (full text) | 8 | Patodiya; Yagubyan; Wiedmann vd.; Shen vd.; Thinking Machines (He); Atil vd.; Mustahsan vd.; Rabanser vd. (ilk yarı) |
| abstract only | 8 | MASEval (Emde vd.); Cheng vd.; Abichandani vd.; Miller; τ-bench (Yao vd.); Kapoor vd.; Iannillo vd.; Bjarnason vd. (Faz 9'da abs sayfası açıldı) |
| erişilemedi | 1 | Durai vd. |

### Konumlandırma kuralları (son_revizyon'dan)
- "Mevcut çalışmalar yalnız tek çağrıya veya toplam varyansa bakıyor" ifadesi **kullanılmaz**. Çok adımlı tutarlılık
  (Yagubyan, Abichandani, Rabanser vd.) ve sistem düzeyi etkileşimler (Wiedmann vd., MASEval) çalışılmış durumda.
- Patodiya'nın %37,4 / %82,5 oranları **cache-hit ile recompute yolu arasındaki ayrışmadır**, tekrar kararsızlığı değildir.
- Shen vd. (HBN) **pilot + Neyman tahsisinin doğrudan öncülüdür**; C2/P1 yöntem yeniliği sayılamaz.

### Yeniden doğrulama (Faz 9, 2026-11-28) — `paper/refs.bib` oluşturuldu
- Patodiya, Yagubyan, Wiedmann, MASEval, Shen, Atil, Mustahsan, Miller, τ-bench, Kapoor, Abichandani: künye birincil sayfayla **uyumlu**, değişiklik yok.
- **Cheng vd. — UYUŞMAZLIK:** v2 (2026-11-18) başlığı değiştirdi: "Cost-Efficient LLM Evaluation: A Framework for Narrow Confidence Intervals Under Fixed Budgets". refs.bib anahtarı `cheng2026costefficient` (v2 başlığı, v1 başlığı note alanında). v2 özetinde %87,0 MSE rakamı yok → makalede kullanılmaz.
- **He/TML — güncelleme:** sayfanın önerdiği künye kullanıldı (`journal = Thinking Machines Lab: Connectionism`, DOI 10.64434/tml.20250910).
- **Bjarnason vd. (T6):** abs sayfası açıldı → durum `abstract only` (önceden not accessed); refs.bib'e eklendi (`bjarnason2026randomness`), ICLR venue doğrulanmadı.
- Rabanser vd. (T1, `rabanser2026reliability`, ICML 2026 arXiv yorumundan) ve Iannillo vd. (T4, `iannillo2026mcpfaults`) refs.bib'e eklendi; künye doğrulandı.
- Durai vd.: hâlâ erişilemedi, refs.bib'de yok.

---

## A. Yakın öncüller (son revizyon)

### A1. Patodiya (2026) — Same Request, Different Answer
- **Başlık:** Same Request, Different Answer: Quantization Amplifies Cache-Induced Divergence in LLM Serving
- **Yazar:** Aditi Patodiya (tek yazar)
- **Künye:** arXiv:2609.04748 (v1 2026-09-04, v2 2026-10-12, v3 2026-11-05). v3 yorum alanı: IEEE Access'te (Early Access)
  yayımlanmış nihai sürüm, DOI 10.1109/ACCESS.2026.3749922 (DOI yalnız arXiv yorum alanından görüldü; IEEE sayfası açılmadı).
- **URL:** https://arxiv.org/abs/2609.04748 ; tam metin https://arxiv.org/html/2609.04748v3
- **Durum:** read (full text) — HTML v3'ün ilk ~100k/129k karakteri sorgulandı; son ~29k karakter (ekler) okunmadı.
- **Ölçtü:** Önek yeniden kullanımı (llama.cpp `cache_prompt`, vLLM prefix caching) açık/kapalıyken, BFCL çok turlu 80
  ajan episodunda (+ GSM8K 500 madde köprü deneyi) cache-hit yolu ile recompute yolunun ayrışması (Qwen2.5-7B, 10 geçmiş
  ortalaması: F16'da %37,4, Q4_K_M'de %82,5) ve **ayrıca** tekrarlar arası ayrışma (Q4_K_M, sunucu düzeyi prompt cache
  varsayılan açıkken %20,0–28,7, ort. %24,5; sunucu cache kapalıyken 80 episodun 79'u eşleşti).
- **Sabit tuttu:** greedy (T=0), seed 42, **batch boyutu 1, seri istek, tek slot** (makale eşzamanlı yük altında ölçüm
  yapmadığını açıkça söylüyor), 16-bit KV cache, bağlam 16384; RTX 4090 GPU, llama.cpp b10434 / vLLM 0.11.0.
  Araç hatası / liste sırası perturbasyonu okunan kısımda görülmedi. Görev başarısında taban etkisi (%1,2–18,8) →
  başarı üzerine sonuç çıkarılmamış; GSM8K'da net doğruluk değişimi saptanmadı ("instability rather than degradation").
- **Farkımız:** Biz cache'i manipüle etmiyoruz (`cache_prompt=false` sabit); manipüle edilen şey **eşzamanlı yük (S)**
  ve **ortam perturbasyonu (E)**, Apple Silicon/Metal üzerinde, uygun zorlukta doğrulanmış başarı ile. Patodiya'nın
  GPU oranları bizim sisteme taşınamaz; "tekrar kararsızlığı %37/%83" diye aktarılmaz.
```bibtex
@misc{patodiya2026samerequest,
  author        = {Patodiya, Aditi},
  title         = {Same Request, Different Answer: Quantization Amplifies Cache-Induced Divergence in {LLM} Serving},
  year          = {2026},
  eprint        = {2609.04748},
  archivePrefix = {arXiv},
  note          = {v3; arXiv comment states IEEE Access (Early Access), doi:10.1109/ACCESS.2026.3749922},
  url           = {https://arxiv.org/abs/2609.04748}
}
```

### A2. Yagubyan (2026) — How Consistent Are LLM Agents?
- **Başlık:** How Consistent Are LLM Agents? Measuring Behavioral Reproducibility in Multi-Step Tool-Calling Pipelines
- **Yazar:** Abel Yagubyan
- **Künye:** arXiv:2605.28840 (v1, 2026-04-23), cs.CL
- **URL:** https://arxiv.org/abs/2605.28840 ; tam metin https://arxiv.org/html/2605.28840
- **Durum:** read (full text)
- **Ölçtü:** 6 barındırılan (API) modelde 19 görev × 10 tekrar = 1140 iz; Tool Sequence Similarity (araç adı dizileri
  üzerinde normalize Levenshtein; ort. 0,87), argüman tutarlılığı (ort. 0,69), ilk ayrışma noktası (ilk ayrışmaların
  ~%60'ı ilk iki adımda), çıktı birebir eşleşmesi (<%5), TSS ile doğruluk ilişkisi.
- **Sabit tuttu:** T=1,0 (değiştirilmedi), 10 deterministik simüle araç ("identical inputs always produce identical
  outputs"), minimal sabit sistem istemi, 10 iterasyon sınırı. Sunucu yükü veya araç hatası/sıra perturbasyonu yok;
  servis katmanı API'nin içinde, kontrol dışı.
- **Farkımız:** Metrik (normalize araç dizisi uzaklığı, ilk ayrışma) bizde özgünlük **değil**, destekleyicidir. Bizim
  farkımız yükü (S) ve ortamı (E) randomize müdahale olarak açıp kapatmak ve S×E etkileşimini doğrulanmış sonuçla ölçmek;
  yerel, sabit commit'li sunucuda.
```bibtex
@misc{yagubyan2026consistent,
  author        = {Yagubyan, Abel},
  title         = {How Consistent Are {LLM} Agents? Measuring Behavioral Reproducibility in Multi-Step Tool-Calling Pipelines},
  year          = {2026},
  eprint        = {2605.28840},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2605.28840}
}
```

### A3. Wiedmann vd. (2026) — Agents Are Systems, Not Models
- **Başlık:** Agents Are Systems, Not Models: Rethinking Agentic Evaluation
- **Yazarlar:** Luis Wiedmann, Leander Girrbach, Cordelia Schmid, Zeynep Akata
- **Künye:** arXiv:2610.01618 (v1, 2026-10-01), cs.AI
- **URL:** https://arxiv.org/abs/2610.01618 ; tam metin https://arxiv.org/html/2610.01618
- **Durum:** read (full text) — ilk ~100k/120k karakter sorgulandı.
- **Ölçtü:** 4 bilimsel görevde kodlama ajanı; beş eksenli tam faktöriyel (Information 4 × Reasoning 3 × Verification 4 ×
  Budget 3 [duvar saati] × Model 3 = 432 hücre × 5 tekrar), toplam 18.240 yörünge. Tek yönlü rastgele etkiler ANOVA/ICC;
  engel ("hurdle") geçen koşularda varyansın ~%54'ü aynı konfigürasyonun tekrarından. Etkileşimler betimsel
  (en büyük: Information×Model).
- **Sabit tuttu:** sistem istemi, sandbox (1 GPU), araç seti, görev verisi. Açık modeller yerel vLLM (FP8), Claude API.
  Sunucu yükü ve araç hataları **manipüle edilmedi**; makale 8'e kadar eşzamanlı koşunun aynı model sunucusunu
  paylaştığını ve araç hata oranlarını kaydettiğini belirtiyor (kontrolsüz yük; duvar saati bütçesiyle karışabilir —
  bu bizim çıkarımımız, makalede değil).
- **Farkımız:** Onlar ajan **konfigürasyonu** eksenlerini faktöriyel açıyor; biz konfigürasyonu sabit tutup servis yükü
  ve ortam perturbasyonunu açıyoruz. "Faktöriyel ajan varyansı" genel fikri yeni değil; dar alan S×E | D0.
```bibtex
@misc{wiedmann2026agentsaresystems,
  author        = {Wiedmann, Luis and Girrbach, Leander and Schmid, Cordelia and Akata, Zeynep},
  title         = {Agents Are Systems, Not Models: Rethinking Agentic Evaluation},
  year          = {2026},
  eprint        = {2610.01618},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2610.01618}
}
```

### A4. Emde vd. (2026) — MASEval
- **Başlık:** MASEval: Extending Multi-Agent Evaluation from Models to Systems
- **Yazarlar:** Cornelius Emde, Alexander Rubinstein, Anmol Goel, Ahmed Heakl, Sangdoo Yun, Seong Joon Oh, Martin Gubri
- **Künye:** arXiv:2603.08835 (v1, 2026-03-09). Arama sonuçları ACL 2026 System Demonstrations (2026.acl-demo.34)
  kaydını gösteriyor; ACL Anthology sayfası açılıp doğrulanmadı.
- **URL:** https://arxiv.org/abs/2603.08835
- **Durum:** abstract only
- **Ölçtü (özet):** Çerçeveden bağımsız kütüphaneyle bütün ajan sistemini birim alan değerlendirme; 3 benchmark × 3 model
  × 3 çerçeve karşılaştırmasında çerçeve seçimi model seçimi kadar önemli.
- **Sabit tuttu (özet):** Özette tekrar/tutarlılık ölçümü, servis yükü veya ortam perturbasyonu belirtilmiyor.
- **Farkımız:** Sistem düzeyi değerlendirme fikri öncül; biz tek sabit sistemde D/S/E müdahalelerinin koşullu etkisini ölçüyoruz.
```bibtex
@misc{emde2026maseval,
  author        = {Emde, Cornelius and Rubinstein, Alexander and Goel, Anmol and Heakl, Ahmed and Yun, Sangdoo and Oh, Seong Joon and Gubri, Martin},
  title         = {{MASEval}: Extending Multi-Agent Evaluation from Models to Systems},
  year          = {2026},
  eprint        = {2603.08835},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2603.08835}
}
```

### A5. Shen vd. (2026) — Speculative Evaluation of Stochastic LLMs
- **Başlık:** Speculative Evaluation of Stochastic LLMs
- **Yazarlar:** Qianli Shen, Xiang Li, Ruomeng Ding, Yanxi Chen, Daoyuan Chen, Yaliang Li
- **Künye:** arXiv:2609.28560 (v1, 2026-09-23). NeurIPS 2026 sanal sayfası mevcut (https://neurips.cc/virtual/2026/178318).
- **URL:** https://arxiv.org/abs/2609.28560 ; tam metin https://arxiv.org/html/2609.28560
- **Durum:** read (full text)
- **Ölçtü:** Sabit benchmark ortalamasının varyansı, kesin rollout bütçesi altında. HBN politikası: kısa uniform pilot
  (görev başına m) → hiyerarşik Beta-Binom ile pilot sayımlarının havuzlanması → posterior görev varyanslarıyla
  **tam sayılı Neyman tahsisi** (her göreve ≥1 devam) → pilot ve devam aşamalarının sabit ağırlık w ile birleştirilmesi;
  m ve w referans önsel altında önceden seçiliyor. HBN-async pilot senkronizasyon gecikmesini azaltıyor. 107 profilde,
  görev başına 8–64 bütçede uniform'a göre ort. %12,8–33,6 varyans azalması.
- **Sabit tuttu:** 6 Qwen checkpoint, 18 benchmark grubu (matematik, çoktan seçmeli, kod), T=0,6, top_p=0,95;
  varyans deneyleri önceden üretilmiş 1024 yanıtın **çevrimdışı replay**'i. Yalnız ikili başarı sayıları kullanılıyor
  (yörünge özelliği yok); çok adımlı ajan görevi yok.
- **Farkımız:** C2'deki P1 (iki aşamalı pilot + Neyman) bu ailenin **doğrudan öncülüdür**; P1 yöntem yeniliği sayılmaz
  ve HBN'nin ek unsurları (hiyerarşik paylaşım, gerekçeli aşama ağırlığı, async) doğru aktarılmalı. Kalan dar alan
  yalnız P2'nin ajan yörünge sinyalinin bağımsız ek faydası — keşifsel, C1'e bağlanmaz.
```bibtex
@misc{shen2026speculative,
  author        = {Shen, Qianli and Li, Xiang and Ding, Ruomeng and Chen, Yanxi and Chen, Daoyuan and Li, Yaliang},
  title         = {Speculative Evaluation of Stochastic {LLMs}},
  year          = {2026},
  eprint        = {2609.28560},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2609.28560}
}
```

### A6. Cheng vd. (2026) — Sharp Limits for Honest Uncertainty
- **Başlık:** Sharp Limits for Honest Uncertainty in Hard-Budget Repeated Evaluation
- **Yazarlar:** Yezhou Cheng, Runjia Du, Zeming Liu, Qibai Chen, Hang Lyu, Yilan Wei, Yankai Zeng, Bojun Lin
- **Künye:** arXiv:2609.29140 (v1, 2026-09-24), cs.AI / cs.IT
- **URL:** https://arxiv.org/abs/2609.29140
- **Durum:** abstract only
- **Ölçtü (özet):** M görev × L ikili yol ızgarasında sabit bütçeyle dar belirsizlik aralığı için gereken tekrar sayısının
  keskin oranları; alt sınırlar uyarlanabilir politikaları kapsıyor; ortak ortalama/uyuşmazlık aralığı.
  LiveCodeBench replay (16 model, 880 görev, görev başına 5 çıktı): görev kapsayan tasarım medyan MSE'yi %87,0 düşürüyor;
  ortak sertifika 16 panelin 15'inde daha dar.
- **Sabit tuttu (özet):** Sonlu havuz (önceden üretilmiş çıktılar) üzerinde replay; ajan/servis/ortam manipülasyonu yok.
- **Farkımız:** Tekrar bütçesi ve sonlu havuz hedefi öncül; bizim çıkarım hedefimiz (sabit 24 görevlik panel) açıkça
  tanımlanmalı. C2 için uyarı: "aynı havuz referansı" hedefe bağlıdır.
```bibtex
@misc{cheng2026sharplimits,
  author        = {Cheng, Yezhou and Du, Runjia and Liu, Zeming and Chen, Qibai and Lyu, Hang and Wei, Yilan and Zeng, Yankai and Lin, Bojun},
  title         = {Sharp Limits for Honest Uncertainty in Hard-Budget Repeated Evaluation},
  year          = {2026},
  eprint        = {2609.29140},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2609.29140}
}
```

### A7. Abichandani vd. (2026) — Recursive Semantic Divergence (RSD)
- **Başlık:** Recursive Semantic Divergence for LLM Agent Consistency
- **Yazarlar:** Harshavardhan Abichandani, Penny Chong, Atin Ghosh, Daniel Dahlmeier
- **Künye:** NeurIPS 2026 poster (sanal sayfa). OpenReview: https://openreview.net/forum?id=TNqJkEOsuA (açılmadı).
  son_revizyon "v2" diyor; arXiv kaydı aramada **bulunamadı** — arXiv id doğrulanmadı.
- **URL:** https://neurips.cc/virtual/2026/poster/152399
- **Durum:** abstract only
- **Ölçtü (özet):** Aynı durumdan iki bağımsız rollout arasında NLI ile çelişki tespitine dayalı, bisimülasyon
  metriklerinden uyarlanmış özyinelemeli yörünge düzeyi tutarsızlık metriği; öğrenilmiş tahminci her turda skor veriyor.
  Fine-tuning ödülü olarak τ²-bench ve ToolSandbox'ta görev ilerlemesi varyasyonunu düşürdüğü bildiriliyor.
- **Sabit tuttu (özet):** Özette servis yükü / ortam perturbasyonu manipülasyonu yok.
- **Farkımız:** Yeni semantik metrik iddiamız yok; biz kod tabanlı doğrulayıcı + kanonik eylem uzaklığıyla belirli
  müdahale etkileşimini ölçüyoruz, model eğitmiyoruz. Aynı-durumdan tutarlılık kavramı öncül.
```bibtex
@inproceedings{abichandani2026rsd,
  author    = {Abichandani, Harshavardhan and Chong, Penny and Ghosh, Atin and Dahlmeier, Daniel},
  title     = {Recursive Semantic Divergence for {LLM} Agent Consistency},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS) 2026, poster},
  year      = {2026},
  url       = {https://neurips.cc/virtual/2026/poster/152399},
  note      = {Bibliographic fields verified only from the NeurIPS virtual page; proceedings pages not yet verified}
}
```

## B. Orijinal plandan (Bitirme.pdf §18)

### B1. Durai vd. (2026) — The Noise Floor of Agent Evaluation
- **Başlık (plan §18'e göre):** The Noise Floor of Agent Evaluation: Live Generation, Replay, and Rerun Budgets
- **Künye (plan §18'e göre):** Preprints.org 202610.0961
- **URL:** https://www.preprints.org/manuscript/202610.0961 (ve /v1, /v1/download)
- **Durum:** **erişilemedi** — üç URL de HTTP 403 döndü (2026-11-16). Yazar listesi ve başlık birincil sayfadan
  doğrulanamadı; DOI araması (10.20944/preprints202610.0961) sonuç vermedi.
- **Ölçtü / Sabit tuttu / Farkımız:** Özetlenmez. Plan §3'teki tanım (HumanEval+/MBPP+, barındırılan API, determinizm
  merdiveni) doğrulanmamış ikincil bilgidir; atıfta kullanılmaz. Arama motoru parçacıkları bu tanımla çelişmiyor ama
  birincil kaynak görülmeden yazılmaz.
- **Yapılacak:** tarayıcıdan elle indirme veya yazarlardan PDF; erişilince bu giriş güncellenir. BibTeX yok.

### B2. He & Thinking Machines Lab (2025) — Defeating Nondeterminism in LLM Inference
- **Başlık:** Defeating Nondeterminism in LLM Inference
- **Yazar:** Horace He (Thinking Machines Lab ile işbirliği), blog yazısı, 2025-09-10
- **URL:** https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/
- **Durum:** read (full text)
- **Ölçtü:** Qwen3-235B-A22B-Instruct-2507, T=0, aynı istem, 1000 tamamlama × 1000 token: varsayılanda 80 farklı çıktı
  (ilk ayrışma 103. token); batch-invariant kernel'lerle 1000'i özdeş. Maliyet: deterministik vLLM 55 s vs varsayılan
  26 s (iyileştirilmiş attention ile 42 s).
- **Sabit tuttu:** istem, model, T=0, çıktı uzunluğu, donanım. Ana iddia: kaynak "concurrent atomics" değil
  **batch-invariance eksikliği**; sunucu yükü batch boyutunu değiştirir, bu da kullanıcı açısından çıktıyı nondeterministik yapar.
- **Farkımız:** Tek çağrı / tek istem düzeyi, GPU + vLLM. Biz bu mekanizmanın (yük→batch→sayısal fark) çok adımlı ajan
  yörüngesine ve doğrulanmış sonuca yayılıp yayılmadığını, ortam perturbasyonuyla etkileşimiyle, llama.cpp/Metal'de ölçüyoruz.
  Metal/llama.cpp'de etkinin sıfır çıkması mümkündür (H1 notu).
```bibtex
@online{he2025defeating,
  author  = {He, Horace and {Thinking Machines Lab}},
  title   = {Defeating Nondeterminism in {LLM} Inference},
  year    = {2025},
  month   = sep,
  url     = {https://thinkingmachines.ai/blog/defeating-nondeterminism-in-llm-inference/},
  urldate = {2026-11-16}
}
```

### B3. Atil vd. (2024) — Non-Determinism of "Deterministic" LLM Settings
- **Başlık:** Non-Determinism of "Deterministic" LLM Settings
- **Yazarlar:** Berk Atil, Sarp Aykent, Alexa Chittams, Lisheng Fu, Rebecca J. Passonneau, Evan Radcliffe,
  Guru Rajan Rajagopal, Adam Sloan, Tomasz Tudrej, Ferhan Ture, Zhe Wu, Lixinyu Xu, Breck Baldwin
- **Künye:** arXiv:2408.04667 (v1 2024-08-06 … v5 2025-04-02)
- **URL:** https://arxiv.org/abs/2408.04667 ; tam metin https://arxiv.org/html/2408.04667v5
- **Durum:** read (full text)
- **Ölçtü:** 5 API modeli (GPT-3.5 Turbo, GPT-4o, Llama-3-70B/8B-Instruct, Mixtral-8x7B) × 8 görev (4 BBH, 4 MMLU),
  zero/few-shot, 10 koşu: koşular arası doğruluk farkı (~%15'e kadar, en iyi–en kötü ~%70'e kadar), TARr@N / TARa@N.
- **Sabit tuttu:** T=0, top_p=1, sabit seed, girdiler; kontrol olarak yerel Llama-3-8B optimizasyonsuz deterministik.
  Nedenler (continuous batching, chunked prefill, prefix caching) yalnız **spekülasyon** — barındırılan API'ler gözlenemiyor.
- **Farkımız:** Tek adımlı görevler, kontrol edilemeyen sunucu. Biz sunucuyu yerelde sabitleyip yükü müdahale olarak uyguluyoruz.
```bibtex
@misc{atil2024nondeterminism,
  author        = {Atil, Berk and Aykent, Sarp and Chittams, Alexa and Fu, Lisheng and Passonneau, Rebecca J. and Radcliffe, Evan and Rajagopal, Guru Rajan and Sloan, Adam and Tudrej, Tomasz and Ture, Ferhan and Wu, Zhe and Xu, Lixinyu and Baldwin, Breck},
  title         = {Non-Determinism of ``Deterministic'' {LLM} Settings},
  year          = {2024},
  eprint        = {2408.04667},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2408.04667}
}
```

### B4. Mustahsan vd. (2025/2026) — Stochasticity in Agentic Evaluations (ICC)
- **Başlık:** Stochasticity in Agentic Evaluations: Quantifying Inconsistency with Intraclass Correlation
- **Yazarlar:** Zairah Mustahsan, Abel Lim, Megna Anand, Saahil Jain, Bryan McCann
- **Künye:** arXiv:2512.06710 (v1, 2025-12-07). Plan "AAAI 2026" diyor; bu venue birincil kaynaktan **doğrulanmadı**.
- **URL:** https://arxiv.org/abs/2512.06710 ; tam metin https://arxiv.org/html/2512.06710v1
- **Durum:** read (full text)
- **Ölçtü:** ICC(1,1) ile sorgular arası / sorgu içi varyans ayrımı; GAIA (seviye 1–3) ve FRAMES (50 soru), soru başına
  64 deneme (deep research için 8); ICC ~8–16 denemede (seviye 1–2) / ~32'de (seviye 3) stabilize; sabit bütçede daha çok
  görev × az tekrarın standart hatayı düşürdüğü gösterimi.
- **Sabit tuttu:** ortak ajan istemi, sorgu başına 120 s zaman aşımı (başarısızlıklar yanlış sayılıyor), o4-mini yargıç;
  modeller resmi API / fireworks.ai üzerinden. Sıcaklık metinde raporlanmamış. Varyans **kaynakları** (decoding, araç
  hatası, API gecikmesi, retry) sayılmış ama ayrıştırılmamış.
- **Farkımız:** Onlar toplam sorgu içi tutarsızlığı ölçüyor ve LLM yargıç kullanıyor; biz randomize müdahalelerle
  kaynak kontrastları ve S×E etkileşimi, kod tabanlı doğrulayıcı. ("Yalnız toplam varyans" genellemesi literatür için yapılmaz.)
```bibtex
@misc{mustahsan2025stochasticity,
  author        = {Mustahsan, Zairah and Lim, Abel and Anand, Megna and Jain, Saahil and McCann, Bryan},
  title         = {Stochasticity in Agentic Evaluations: Quantifying Inconsistency with Intraclass Correlation},
  year          = {2025},
  eprint        = {2512.06710},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2512.06710}
}
```

### B5. Miller (2024) — Adding Error Bars to Evals
- **Başlık:** Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations
- **Yazar:** Evan Miller
- **Künye:** arXiv:2411.00640 (v1, 2024-11-01), stat.AP / cs.CL, 14 sayfa
- **URL:** https://arxiv.org/abs/2411.00640
- **Durum:** abstract only
- **Ölçtü (özet):** Deneysel bir ölçüm değil; değerlendirme sorularını görünmeyen popülasyondan örnek sayan istatistiksel
  çerçeve: sonuç analizi, iki model karşılaştırması ve deney planlama formülleri, raporlama önerileri.
- **Sabit tuttu (özet):** — (yöntem makalesi)
- **Farkımız:** Bizim çıkarım hedefimiz **sabit 24 görevlik panel**; görev-popülasyonu çıkarımı (görev bootstrap'ı)
  yalnız yaklaşık duyarlılık analizi. Miller'ın çerçevesi farklı bir hedefi varsayar; bu ayrım Methods'ta yazılmalı.
```bibtex
@misc{miller2024errorbars,
  author        = {Miller, Evan},
  title         = {Adding Error Bars to Evals: A Statistical Approach to Language Model Evaluations},
  year          = {2024},
  eprint        = {2411.00640},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2411.00640}
}
```

### B6. Yao vd. (2024) — τ-bench
- **Başlık:** τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains
- **Yazarlar:** Shunyu Yao, Noah Shinn, Pedram Razavi, Karthik Narasimhan
- **Künye:** arXiv:2406.12045 (v1, 2024-06-17)
- **URL:** https://arxiv.org/abs/2406.12045
- **Durum:** abstract only
- **Ölçtü (özet):** LLM-simüle kullanıcı + alan API araçları + politika kuralları; başarı son veritabanı durumunun hedef
  durumla karşılaştırılmasıyla. pass^k metriği; gpt-4o perakende alanında pass^8 < %25.
- **Sabit tuttu (özet):** Özette servis/ortam manipülasyonu yok; kullanıcı simülatörü ikinci bir LLM (kontrolsüz değişkenlik kaynağı).
- **Farkımız:** pass^k ve son-durum doğrulaması öncül (biz pass^k'yı destekleyici raporluyoruz). Bizde kullanıcı
  simülatörü yok, LLM yargıç yok; ortam saf fonksiyon.
```bibtex
@misc{yao2024taubench,
  author        = {Yao, Shunyu and Shinn, Noah and Razavi, Pedram and Narasimhan, Karthik},
  title         = {$\tau$-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains},
  year          = {2024},
  eprint        = {2406.12045},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2406.12045}
}
```

### B7. Kapoor vd. (2024) — AI Agents That Matter
- **Başlık:** AI Agents That Matter
- **Yazarlar:** Sayash Kapoor, Benedikt Stroebl, Zachary S. Siegel, Nitya Nadgir, Arvind Narayanan
- **Künye:** arXiv:2407.01502 (v1, 2024-07-01), cs.LG
- **URL:** https://arxiv.org/abs/2407.01502
- **Durum:** abstract only
- **Ölçtü (özet):** Ajan benchmark pratiklerinin eleştirisi: yalnız doğruluk odaklılık, maliyetin göz ardı edilmesi,
  yetersiz holdout, tutarsız değerlendirme pratiklerinin tekrar üretilebilirliğe zararı; maliyet–doğruluk ortak optimizasyonu.
- **Sabit tuttu (özet):** — (pozisyon + ampirik örnekler; ayrıntı özette yok)
- **Farkımız:** Maliyeti (adım, token, duvar saati) birlikte raporlama gerekçesi; tutarlılık deneyi değil.
```bibtex
@misc{kapoor2024agentsthatmatter,
  author        = {Kapoor, Sayash and Stroebl, Benedikt and Siegel, Zachary S. and Nadgir, Nitya and Narayanan, Arvind},
  title         = {{AI} Agents That Matter},
  year          = {2024},
  eprint        = {2407.01502},
  archivePrefix = {arXiv},
  url           = {https://arxiv.org/abs/2407.01502}
}
```

---

## THREATS — S×E sorusuyla örtüşen / yaklaşan çalışmalar

Tarama sorguları (2026-11-16): "agent nondeterminism", "agent evaluation variance", "LLM serving determinism batch",
"llama.cpp determinism", "tool-calling agent reproducibility", "adaptive evaluation LLM repeats" (+ birleşik
"serving load × tool failures factorial"). **Sonuç: servis yükünü ve ortam perturbasyonunu aynı tasarımda randomize
eden, etkileşimlerini doğrulanmış ajan sonucu üzerinde ölçen bir çalışma bulunmadı.** Bu, literatürde olmadığının
kanıtı değildir; "first in the literature" yazılmaz.

| # | Çalışma | Örtüşme | Tehdit düzeyi | Durum |
|---|---|---|---|---|
| T1 | Rabanser, Kapoor, Kirgis, Liu, Utpala, Narayanan (2026), *Towards a Science of AI Agent Reliability*, arXiv:2602.16666, ICML 2026 — https://arxiv.org/abs/2602.16666 | Tutarlılık (K=5 tekrar, T=0; sonuç / yörünge [normalize Levenshtein] / kaynak tutarlılığı) **ve** hata enjeksiyonu robustluğu aynı çerçevede; GAIA + τ-bench airline (26 görev), 15 API modeli. "Concurrent server load"dan gelen batch-boyutu değişimini artık varyans kaynağı olarak **tartışıyor ama manipüle etmiyor**. Okunan kısımda tutarlılık temiz koşularda, robustluk ayrı ölçülüyor görünüyor (çıkarım). | **Orta** — E ve tutarlılık eksenini kapsıyor; S yok, S×E yok. Konumlandırmada mutlaka anılmalı. | full text kısmi (ilk ~100k/194k karakter) |
| T2 | Wiedmann vd. (2026), A3 | Ajan değerlendirmesinde tam faktöriyel + tekrar + etkileşimler; 8'e kadar koşu aynı vLLM sunucusunu paylaşıyor (kontrolsüz yük). | **Düşük–orta** — "faktöriyel ajan varyansı" çerçevesi alınmış; S ve E müdahale değil. | read (full text) |
| T3 | Patodiya (2026), A1 | llama.cpp servis yolu kaynaklı çok turlu ajan ayrışması; yük **ölçülmedi** (batch 1). | **Düşük** — S'ye en yakın öncül, ama boşluğu açıkça bırakıyor. v3 sonrası bir takip çalışması (eşzamanlı yük) gelirse yüksek tehdit; aylık izlenmeli. | read (full text) |
| T4 | Iannillo, Owotogbe, Natella, Avallone, Kudryavtseva, Kumara (2026), *Tool-Calling LLM Agents Under Realistic MCP Faults: Scale Does Not Purchase Fault Tolerance*, arXiv:2610.32555, NeurIPS 2026 poster — https://arxiv.org/abs/2610.32555 | Araç hatası enjeksiyonu (kalıcı/geçici/aralıklı) ile faktöriyel deney (backbone 20B/120B × 3 ajan yığını × 3 hata koşulu). Özette servis yükü ve tekrar-tutarlılığı belirtilmiyor. | **Düşük–orta** — E tarafı öncülü; S×E değil. | abstract only |
| T5 | Wang, Yue, Li, Zhou, Wang, Huang (2026), *Benchmarking LLM Serving Systems for Agentic AI Workloads with XPerf*, arXiv:2608.20370 — https://arxiv.org/abs/2608.20370 | Ajan iş yükleriyle servis sistemlerinin yük testi; run-to-run iş yükü farkını **azaltılacak gürültü** olarak ele alıyor (replay). Ajan sonucu/tutarlılığı ölçümü özette yok. | **Düşük** — S'nin performans tarafı; davranış/sonuç değil. | abstract only |
| T6 | Bjarnason, Silva, Monperrus (2026), *On Randomness in Agentic Evals*, arXiv:2602.07150, ICLR 2026 — https://arxiv.org/abs/2602.07150 | SWE-bench Verified'da 60k yörünge; T=0'da bile koşular arası varyans, erken token ayrışması. Servis/ortam manipülasyonu belirtilmiyor. | **Düşük** — motivasyon öncülü. | abstract only (2026-11-28 abs sayfası doğrulandı; ICLR venue doğrulanmadı) |
| T7 | llama.cpp bakımcı açıklaması (son_revizyon [8]: PR #16016) ve server test dosyasındaki FIXME | Slot sayısı / paralel istek sayısı değişince sabit seed'de çıktının değişebildiği (unified KV cache). | Tehdit değil, **H1 için mekanizma kaynağı**. Sabit commit `dd099a6…` üzerinden Faz 1/2'de birincil kaynaktan okunmalı. | not accessed (yalnız arama özeti) |

**Katkı iddiasına net etki:**
1. C1'in dar formu (greedy altında yük × sınırlı ortam perturbasyonu etkileşimi, doğrulanmış sonuçla, yerel kuantize
   llama.cpp/Metal) taranan kaynaklarda karşılanmış değil.
2. Ancak bileşenlerin her biri öncüllü: yük→batch mekanizması (He/TML), llama.cpp servis yolu ayrışması (Patodiya),
   ajan tutarlılık metrikleri ve ilk ayrışma (Yagubyan, Rabanser vd.), hata enjeksiyonu (Rabanser vd., Iannillo vd.),
   faktöriyel konfigürasyon varyansı (Wiedmann vd.). Related work bu öncülleri açıkça saymalı; katkı yalnız
   "bu kombinasyonun ürettiği sınırları belli bilgi" olarak çerçevelenmeli.
3. En yakın risk T1 (Rabanser vd.): bir sonraki sürümde "consistency under faults" + servis yükü eklenirse örtüşme artar.
   Aylık taramada izle.

## Taramada görülen, henüz giriş açılmamış adaylar (okunmadı)
- Gupta (2026), ReliabilityBench, arXiv:2601.06112 (plan §18 listesinde) — not accessed.
- "Same Command, Different Answer: vLLM's Runtime LoRA Path Breaks Within-Configuration Reproducibility" (NeurIPS 2026 sayfası,
  https://neurips.cc/virtual/2026/171257) — not accessed.
- "Evaluation of Multi-Turn Consistency in LLM Agents: Survival Analysis and Failure-Rationale Taxonomy", arXiv:2609.29508 — not accessed.
- "How Many Tasks Are Enough for Agent Benchmark Decisions?", arXiv:2607.12338 — not accessed (C2/görev sayısı için ilgili).
- Pilditch (2026), Knowing When to Stop, ICML 2026 (https://icml.cc/virtual/2026/74528); "Risk-Aware Adaptive Evaluation" (NeurIPS 2026) — C2 için, not accessed.
- vLLM Batch Invariance belgeleri (https://docs.vllm.ai/en/latest/features/batch_invariance/) — not accessed.
