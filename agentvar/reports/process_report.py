"""One-page Turkish process report (docs/SUREC_RAPORU.md). Every number is read from machine-generated files:
results/calib/summary.json, results/pilot/{summary,sim_intervals}.json, results/demo6/{numbers.json,
exploratory/s_identity.json}, runs/*/integrity.json, runs/main_aborted_*/progress.json.
Usage: uv run python -m agentvar.reports.process_report
"""

from __future__ import annotations

import json
from datetime import date

from agentvar.runner.context import ROOT


def j(rel: str) -> dict:
    p = ROOT / rel
    return json.loads(p.read_text()) if p.exists() else {}


def f(x, nd=2):
    return "—" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


def pct(x):
    return "—" if x is None else f"%{100 * x:.0f}"


def main() -> None:
    C = j("results/calib/summary.json")
    P = j("results/pilot/summary.json")
    SIM = j("results/pilot/sim_intervals.json")
    N = j("results/demo6/numbers.json")
    X = j("results/demo6/exploratory/s_identity.json")
    ab = j("runs/main_aborted_m5_20261117/progress.json")
    integ = {b: j(f"runs/{b}/integrity.json") for b in ("pilot", "difficulty", "difficulty2", "loadcheck", "demo6")}
    integ_ok = all(v.get("ok") for v in integ.values() if v)
    n_units = sum(v.get("units_completed", 0) for v in integ.values() if v)

    rep = C.get("c_repeats", [])
    rep_ident = sum(1 for r in rep if r["distinct_texts"] == 1)
    idle = C.get("lp_drift_idle_repeats", {})
    cl = C.get("e_closed_loop", {})
    drift = C.get("lp_drift_s1_vs_s0", {}).get("load_closed", {})
    r6A = SIM.get("recommendation", {}).get("r6", {}).get("methods", {}).get("A", {})
    inert = SIM.get("inert_load", {}).get("r6", {}).get("inert", {}).get("A_S", {})
    est = P.get("main_estimate_hours", {})
    d0, d1 = X.get("D0", {}), X.get("D1", {})

    doc = f"""# Süreç raporu — agentvar bitirme projesi (tek sayfa)

> {date.today().isoformat()} · Otomatik üretildi (`uv run python -m agentvar.reports.process_report`); sayılar makine üretimi
> dosyalardan okunur (kaynaklar belgenin sonunda). Ayrıntılı durum: `docs/PROGRESS.md`; kararlar: `docs/DECISIONS.md`.

## Soru ve tasarım
Aynı görev aynı yerel ajanla tekrar çalıştırıldığında sonuç ve eylem dizisi neden değişiyor? Sabit, kuantize bir modelde
(Qwen3-4B-Instruct-2507 Q8_0, llama.cpp Metal, Apple M5) üç müdahale 2×2×2 faktöriyel olarak açılıp kapatılıyor:
**D** decoding (greedy/örnekleme), **S** sunucu yükü (yalnız/3 eşzamanlı arka plan isteği), **E** ortam (temiz/sınırlı
perturbasyon: geçici hata + liste sırası). Ana ölçüt θ: greedy altında S×E etkileşimi; başarıyı yalnız kod tabanlı doğrulayıcı belirler.

## Ne yapıldı (Faz 0–7)
| Faz | Sonuç |
|---|---|
| 0–1 Altyapı | Sabit llama.cpp commit'i, model SHA kayıtlı; saf durum makinesi ortam (14 araç), çerçevesiz ajan döngüsü, JSONL log; greedy tekrarlar birebir aynı (sanity). |
| 2 Kalibrasyon | Boşta 10 tekrar: {rep_ident}/{len(rep)} koşulda tek metin; logprob kayması {idle.get("n_nonzero")}/{idle.get("n_pairs")}. S1 yükü (kapalı döngü) kabul: {"sağlandı" if cl.get("accepted") else "sağlanmadı"} (yüklü çağrı {pct(cl.get("frac_loaded_all"))}). Yük logprob'ları {drift.get("n_nonzero")}/{drift.get("n_calls")} çağrıda kaydırıyor, metni değiştirmiyor → sunucu batch-invariant değil. |
| 3 Görevler | 24 ana + 4 pilot görev; doğrulayıcı/oracle/bozuk çözüm testleri; iki bağımsız denetim PASS. |
| 4 Pilot | Zorluk: ilk başarı {pct(P.get("difficulty_overall_success"))}, ayar sonrası {pct(P.get("after_tuning_overall_success"))}; {P.get("after_tuning_n_not_extreme")}/24 görev uçta değil (tavan {len(P.get("after_tuning_ceiling", []))}, taban {len(P.get("after_tuning_floor", []))}). Simülasyon: r=6, yöntem A (kapsam {f(r6A.get("min_coverage_crn"), 3)}, θ=0.10'da güç {f(r6A.get("p_informative_abs010"), 2)}). |
| 5 Dondurma | Ön kayıt (EN) + analiz kodu donduruldu (`protocol-v3`, `analysis-v1`); denetim BLOCK → yük etkisizken dejenere aralık sorunu S-uyuşmazlık sınırıyla çözüldü (simülasyonda bu durumda "hassas sınır" olasılığı {f(inert.get("p_precise_d0.10"), 2)}) → OK. Danışman onayı alındı. |
| 6 Ana deney | **Yapılmadı.** M5'te {ab.get("done")}/{ab.get("total")} episodda ısınma nedeniyle durduruldu (veri saklandı, analize girmez). Yerine geçici demo: 3 görev × 8 hücre × r=4 = {N.get("n.units_kept")} episod, bütünlük {"OK" if integ.get("demo6", {}).get("ok") else "FAIL"}. |
| 7 Analiz | Rapor katmanı demo veriyle kuruldu ve denetlendi (OK); tekrar koşuda aynı `numbers.json`. |

Tüm koşu blokları ({n_units} birim; pilot, zorluk, yük kontrolü, demo) bütünlük kontrolünden {"geçti" if integ_ok else "geçemedi"}: seed, köken, temiz git, yük kuralı.

## Demo'nun gösterdikleri (bulgu DEĞİL — ölçek çok küçük)
- Ortam perturbasyonu koşular arası farklılık yaratıyor: V(D0,S0,E1) = {f(N.get("cells.D0S0E1.V"))}, temiz ortamda V(D0,S0,E0) = {f(N.get("cells.D0S0E0.V"))}.
- Yük, aynı seed'li koşuların metnini hiç değiştirmedi: D0 {d0.get("n_text_changed")}/{d0.get("n_pairs")}, D1 {d1.get("n_text_changed")}/{d1.get("n_pairs")} (üst sınır {f(d0.get("upper95_text_changed"))}); logprob'ları ise sayısal olarak kaydırdı.
- θ = {f(N.get("theta.point"))}, aralık [{f(N.get("theta.ci_low"))}, {f(N.get("theta.ci_high"))}] → **{N.get("theta.class")}** (3 görevle beklenen).

## Açık işler ve kararlar
1. **Ön kayıtlı ana deney** (24 × 8 × 6 = 1152 episod, tahmini {f(est.get("r6"), 1)} saat) koşulmalı: bu Mac'te gecelere bölerek ya da başka bir
   Apple Silicon Mac'te (`docs/HANDOFF_PHASE6.md`). Makaledeki sonuçlar yalnız bu veriden gelebilir.
2. Sonra Faz 7'yi gerçek veride koşmak (iki komut) ve Faz 9 makalesi (LaTeX, İngilizce; sayılar makrolardan, demo sızamaz).
3. Bilinen sınırlılıklar: tek küçük model ve makine; görevlerin bir kısmı hep başarılı/başarısız; r=6 ile güç sınırlı; yük
   bu görevlerde seçimi değiştirmiyorsa ana sonuç büyük olasılıkla "hassas sınır" (pratik önemsizlik) olur.

<sub>Kaynaklar: results/calib/summary.json · results/pilot/summary.json · results/pilot/sim_intervals.json · results/demo6/numbers.json ·
results/demo6/exploratory/s_identity.json · runs/{{pilot,difficulty,difficulty2,loadcheck,demo6}}/integrity.json ·
runs/main_aborted_m5_20261117/progress.json (yerel).</sub>
"""
    (ROOT / "docs" / "SUREC_RAPORU.md").write_text(doc, encoding="utf-8")
    print("wrote docs/SUREC_RAPORU.md")


if __name__ == "__main__":
    main()
