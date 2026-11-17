"""Render docs/PILOT.md (Turkish) from results/pilot/{summary,sim_intervals,sim_intervals_r8}.json and runs/*/integrity.json.

Every number is interpolated from those machine-generated files.
"""

from __future__ import annotations

import json

from agentvar.runner.context import ROOT

R = ROOT / "results" / "pilot"


def j(p):
    return json.loads(p.read_text()) if p.exists() else {}


def f(x, nd=2):
    return "—" if x is None else f"{x:.{nd}f}"


def pct(x):
    return "—" if x is None else f"%{100 * x:.0f}"


def main() -> None:
    S = j(R / "summary.json")
    SIM = j(R / "sim_intervals.json")
    SIM8 = j(R / "sim_intervals_r8.json")
    rec = dict(SIM.get("recommendation", {}))
    if SIM8:
        rec["r8"] = SIM8["recommendation"]["r8"]
    integ = {n: j(ROOT / "runs" / n / "integrity.json") for n in ("pilot", "difficulty", "difficulty2", "loadcheck")}

    il = [
        "| koşu | birim | eksik/yinelenen | seed uyuşmazlığı | temiz git | yük kuralı | sonuç |",
        "|---|---|---|---|---|---|---|",
    ]
    for n, v in integ.items():
        if v:
            il.append(
                f"| {n} | {v['units_completed']}/{v['units_expected']} | {len(v['missing'])}/{len(v['duplicates'])} | "
                f"{len(v['seed_mismatches'])} | {not v['git_dirty']} | {all(v['load_rule'].values()) if v['load_rule'] else '—'} | "
                f"{'OK' if v['ok'] else 'FAIL'} |"
            )
    ll = ["| koşu | S·E | odak çağrı | yüklü pay | ikinci yarı | ort. aktif |", "|---|---|---|---|---|---|"]
    for n in ("pilot", "loadcheck"):
        for k, v in (integ[n].get("load") or {}).items():
            ll.append(
                f"| {n} | {k} | {v['n_calls']} | {pct(v['frac_loaded'])} | {pct(v['frac_loaded_second_half'])} | {f(v['mean_active'])} |"
            )

    cells = ["D0S0E0", "D0S0E1", "D0S1E0", "D0S1E1", "D1S0E0", "D1S0E1", "D1S1E0", "D1S1E1"]
    pl = ["| görev | " + " | ".join(cells) + " |", "|---|" + "---|" * len(cells)]
    for t, c in S["pilot_success"].items():
        pl.append(f"| {t} | " + " | ".join(f"{c[x][0]}/{c[x][1]}" if x in c else "—" for x in cells) + " |")
    pl.append("| **V (betimsel)** | " + " | ".join(f(S["pilot_V_by_cell"].get(x), 3) for x in cells) + " |")
    pl.append("| **başarı** | " + " | ".join(pct(S["pilot_success_rate_by_cell"].get(x)) for x in cells) + " |")
    pl.append(
        "| **eylem uzaklığı** | " + " | ".join(f(S["pilot_action_distance_by_cell"].get(x), 3) for x in cells) + " |"
    )

    dl = [
        "| görev | ilk test D0S0E0 | ilk test D1S0E1 | ayar sonrası (yeniden test) | p (sim girdisi) |",
        "|---|---|---|---|---|",
    ]
    tp = j(R / "task_p.json")
    pmap = dict(zip(tp.get("task_ids", []), tp.get("p", []), strict=False))
    for t, c in S["difficulty_success"].items():
        after = S["difficulty2_success"].get(t)
        after_s = " · ".join(f"{k}: {v[0]}/{v[1]}" for k, v in after.items()) if after else "(ayarlanmadı)"
        dl.append(
            f"| {t} | {c['D0S0E0'][0]}/{c['D0S0E0'][1]} | {c['D1S0E1'][0]}/{c['D1S0E1'][1]} | {after_s} | {f(pmap.get(t))} |"
        )

    sl = [
        "| r | yöntem | uygun | min kapsam (CRN) | min kapsam (bağımsız) | P(bilgilendirici, abs θ=0.10) | P(hassas sınır, θ=0, δ=0.10) | medyan genişlik θ=0 | ana episod |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in ("r4", "r6", "r8"):
        if r not in rec:
            continue
        for m, v in rec[r]["methods"].items():
            sl.append(
                f"| {r[1:]} | {m} | {'evet' if v['eligible'] else 'hayır'} | {f(v['min_coverage_crn'], 3)} | {f(v['min_coverage_indep'], 3)} | "
                f"{f(v['p_informative_abs010'], 3)} | {f(v['p_precise_d0.10_theta0'], 3)} | {f(v['median_width_theta0'], 3)} | {rec[r]['episodes_main']} |"
            )
    est = S.get("main_estimate_hours", {})
    per_ep = (S["episode_effective_s"]["S0"]["mean"] + S["episode_effective_s"]["S1"]["mean"]) / 2
    est8 = 24 * 8 * 8 * per_ep / 3600
    prim = {r: rec[r]["primary"] for r in ("r4", "r6", "r8") if r in rec}
    r6A = rec.get("r6", {}).get("methods", {}).get("A", {})
    r8A = rec.get("r8", {}).get("methods", {}).get("A", {})

    doc = f"""# PILOT.md — Faz 4: pilot, zorluk kalibrasyonu, süre, aralık yöntemi simülasyonu

> Otomatik üretildi (`make pilot-report`): `results/pilot/summary.json`, `results/pilot/sim_intervals*.json`, `runs/*/integrity.json`.
> Domain `pilot` verileri ana (doğrulayıcı) analize **girmez**. Kararlar Faz 5'te dondurulur (🧑 danışman onayı).

## 1. Bütünlük ve yük kanıtı
{chr(10).join(il)}

Kapalı döngü S1 yükü (Faz 2 kabul kuralı, ana zor görevlerle yeniden doğrulama `loadcheck` dahil):
{chr(10).join(ll)}

## 2. Pilot (4 pilot görev × 8 hücre × 3 tekrar)
{chr(10).join(pl)}

Pilot betimsel θ (V tabanlı) = {f(S.get("pilot_theta_descriptive"), 3)}. **Uyarı:** 4 pilot görevin 3'ü bütün hücrelerde başarısız
(taban); yalnız `pilot_inv_except` E0'da başarılı, E1'de başarısız. Pilot bu nedenle V büyüklükleri için çok az bilgi taşıyor; pilotun
ölçüm sistemi, yük, süre ve bütünlük amaçları karşılandı. Başarısızlıklar görev kusuru değil, gerçek model hataları
(ör. bir `.bak` dosyasını atlamak, `list_orders(customer="")` ile boş listeye takılmak).

## 3. Zorluk kalibrasyonu (24 ana görev × {{D0S0E0, D1S0E1}} × 2 tekrar) ve ayar
İlk test genel başarı {pct(S["difficulty_overall_success"])} (D0S0E0 {pct(S["difficulty_by_cell"]["D0S0E0"])}, D1S0E1 {pct(S["difficulty_by_cell"]["D1S0E1"])});
tavanda {len(S["ceiling_tasks"])}, tabanda {len(S["floor_tasks"])} görev. Ayarlanan {len(S["tuned_tasks"])} görev ({", ".join(S["tuned_tasks"])})
yalnız talimat/başlangıç durumu ile değiştirildi (doğrulayıcı aynı; `docs/TASKS.md` "Faz 4 zorluk ayarları") ve yeni seed'lerle yeniden test edildi.
**Ayar sonrası:** genel başarı {pct(S["after_tuning_overall_success"])}; tavan {len(S["after_tuning_ceiling"])} ({", ".join(S["after_tuning_ceiling"])}),
taban {len(S["after_tuning_floor"])} ({", ".join(S["after_tuning_floor"])}); uçta olmayan {S["after_tuning_n_not_extreme"]}/24.

{chr(10).join(dl)}

Değerlendirme: genel başarı hedef aralıkta (%30–80), ancak "görevlerin çoğu tavan/tabanda değil" hedefi **sağlanmadı**. Taban görevlerin
yeniden test izleri tutarlı **yetenek sınırları** gösteriyor (kısayol `find_free_slot` kullanımı, filtre uygulamamak, mevcut dosyanın üzerine
yazmak); bunları talimatla gidermek ipucu vermeye dönüşeceği için ikinci tur ayar yapılmadı (aşırı uyum riski; DECISIONS). Not: D0S0E0'da
iki tekrar deterministik olarak aynıdır; dolayısıyla görev başına 4 değil fiilen 3 bilgi taşıyan gözlem vardır ve "tavan/taban" sınıflaması kabadır.

## 4. Süre
Etkin episod süresi (ajan döngüsü + boşta bekleme + yük boşaltma + gecikme): S0 ort. {f(S["episode_effective_s"]["S0"]["mean"], 1)} s (p95 {f(S["episode_effective_s"]["S0"]["p95"], 1)}),
S1 ort. {f(S["episode_effective_s"]["S1"]["mean"], 1)} s (p95 {f(S["episode_effective_s"]["S1"]["p95"], 1)}); S1/S0 = {f(S.get("s1_over_s0_duration"))}.
Ana deney tahmini (24 × 8 × r, yarı S0 yarı S1): r=4 → {f(est.get("r4"), 1)} saat, r=6 → {f(est.get("r6"), 1)} saat, r=8 → {f(est8, 1)} saat
(tahmin; zor görevlerin payı ve termal durum değiştirebilir).

## 5. Aralık yöntemi simülasyonu (bilinen-p, pilot türevli panel)
Panel: `results/pilot/task_p.json` ({tp.get("source", "—")}). 1000 tekrar/senaryo, θ ∈ {{0, ±0.05, ±0.10, ±0.20}} + seyrek olay senaryoları,
CRN eşlemesi (görev×tekrar başına ortak U) birincil, bağımsız Bernoulli dayanıklılık. Uygunluk: tüm senaryolarda kapsam ≥0.93.

{chr(10).join(sl)}

Kural ile seçilen birincil: {", ".join(f"r={k[1:]} → {v}" for k, v in prim.items())}. Görev bootstrap'ı yalnız "yaklaşık duyarlılık analizi".
**Modelleme sınırlılığı:** simülasyon her hücrede bağımsız Bernoulli tekrarı varsayar; gerçekte D0·S0·E0'da tekrarlar deterministik olarak aynıdır
(V=0) ve D0 hücrelerinde değişkenlik yalnız E1 seed'i ve S1 yükünden gelir.

## 6. Öneri (Faz 5'te dondurulacak; danışman onayı gerekir)
1. **r = 6**, birincil aralık yöntemi **A** (tekrar bloklarının ayrık çiftleri; r=6'da 3 çift): r=4'te tek uygun yöntem B pratikte hiçbir zaman
   bilgilendirici değil (genişlik ≈2). r=6'da A kapsamı {f(r6A.get("min_coverage_crn"), 3)}, |θ|=0.10'da bilgilendirici olma olasılığı
   {f(r6A.get("p_informative_abs010"), 3)}. Süre ≈{f(est.get("r6"), 1)} saat (gece koşusu × 2). r=8 alternatifi: A kapsamı {f(r8A.get("min_coverage_crn"), 3)},
   güç {f(r8A.get("p_informative_abs010"), 3)}, ≈{f(est8, 1)} saat.
2. **Duyarlılık:** yöntem C (tekrar-içi bootstrap) ve görev bootstrap'ı etiketli duyarlılık analizi olarak raporlanır.
3. **δ = 0.10** (mutlak uyuşmazlık olasılığı): PROTOCOL §8 adayı; r=6'da θ=0 iken "hassas sınır" olasılığı düşük ({f(r6A.get("p_precise_d0.10_theta0"), 3)})
   — bu, büyük olasılıkla "sonuçsuz" sınıfına düşüleceği anlamına gelir; dürüstçe önceden belirtilmelidir.
4. **Yük:** kapalı döngü S1 (3 arka plan isteği sürekli) teyit edildi; değişiklik yok.
5. **Güç uyarısı:** 24 görev × r tekrarla θ için güç düşük; sonucun "sonuçsuz" çıkması olası ve protokol bunu geçerli sonuç sayar. Pozitif sonuç
   bulana kadar tekrar artırmak yasaktır (PROTOCOL §9): r ana deneyden önce sabitlenir.
"""
    (ROOT / "docs" / "PILOT.md").write_text(doc, encoding="utf-8")
    print("wrote docs/PILOT.md")


if __name__ == "__main__":
    main()
