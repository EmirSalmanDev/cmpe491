# AGENTS.md — Alt ajanlar ve skill'ler

Ana oturum (orkestratör) planlar, karar verir, entegre eder ve commit'ler. Bağlamı şişirecek veya paralelleşebilir işler
alt ajanlara verilir. Tanımlar `.claude/agents/*.md`, skill'ler `.claude/skills/*/SKILL.md` altındadır. Tüm ajanlar `model: inherit`.

## Alt ajanlar
| Ajan | Ne zaman | Yazma yetkisi | Çıktı |
|---|---|---|---|
| `env-task-author` | Ortam araçları ve görev yazımı (Faz 1, 3). Faz 3'te alan başına 1 örnek paralel. | `agentvar/env/**`, `tests/**` | Görev dosyaları + testler, kısa özet |
| `env-auditor` | Görev/doğrulayıcı/oracle bağımsız denetimi (Faz 3, 4 sonrası). Görevleri **yazmamış** taze bağlam. | yalnız `docs/reviews/` | Bulgu listesi (kritik/orta/düşük) |
| `experiment-runner` | Uzun koşuları başlatma, izleme, resume, bütünlük (Faz 2, 4, 6). | `runs/**`, `docs/PROGRESS.md` | Durum raporu, süre, sorunlar |
| `stats-analyst` | Ölçüt/kontrast/aralık kodu ve simülasyonlar (Faz 4, 5, 7, 8). | `agentvar/analysis/**`, `results/**`, `tests/**` | Kod + sayısal özet (dosya yollarıyla) |
| `methodology-reviewer` | Her kapıda: protokol uyumu, gizli değişkenlik, iddia düzeyi, nedensellik dili. Salt okunur. | yalnız `docs/reviews/` | OK / BLOCK + gerekçeli bulgular |
| `paper-writer` | LaTeX bölümleri (Faz 9). Sayıları yalnız makrolardan kullanır. | `paper/**` | Bölüm taslakları |
| `lit-scout` | Literatür notları, aylık tarama, related-work doğrulama. Uydurmaz. | `docs/LITERATURE.md`, `paper/refs.bib` | Kaynak başına 3 satır not + erişim durumu |

**Delegasyon kuralları**
- Alt ajana her zaman: hedef, ilgili PROTOCOL bölümü, dokunabileceği dosyalar, bitiş ölçütü ve dönmesi gereken özet biçimi verilir.
- Denetçi ajanlar (`env-auditor`, `methodology-reviewer`) denetledikleri işi **üreten bağlamdan** gelmez; yalnız dosyalara bakarak değerlendirir.
- Aynı dosyalara iki ajan aynı anda yazmaz. Paralel yazım gerekiyorsa her ajana ayrı dizin verilir.
- Alt ajan sonucu ana oturumda `make test` ile doğrulanmadan commit'lenmez.

## Skill'ler
| Skill | İçerik |
|---|---|
| `phase-execution` | Bir PLAN fazını baştan sona otonom yürütme prosedürü (branch, task list, delegasyon, kapı, PROGRESS, merge). |
| `llama-server-ops` | llama.cpp derleme, sunucu bayrakları, istek parametreleri, determinizm teşhis listesi, kalibrasyon tarifleri. |
| `task-authoring` | Görev şablonu (5 parça), doğrulayıcı/oracle/bozuk çözüm kuralları, E1-v3 uyumluluk testi. |
| `experiment-ops` | macOS'ta uzun koşu: caffeinate/nohup, heartbeat, resume, bütünlük kontrolü, log arşivleme. |
| `stats-recipes` | V tahmincisi, theta, aralık yöntemleri A/B/C, bilinen-p kalibrasyonu, sınıflandırma, sıfır-olay sınırları. |
| `paper-provenance` | Sayı → makro hattı, check-numbers, LaTeX düzeni, AI assistance bölümü, iddia dili. |
