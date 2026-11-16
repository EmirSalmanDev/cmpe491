"""Render docs/CALIBRATION.md (Turkish) from results/calib/summary.json. All numbers are interpolated."""

from __future__ import annotations

import json

from agentvar.runner.context import ROOT

S = json.loads((ROOT / "results" / "calib" / "summary.json").read_text())
SEL = json.loads((ROOT / "results" / "calib" / "selection.json").read_text())


def pct(x: float | None) -> str:
    return "—" if x is None else f"%{100 * x:.0f}"


def f(x: float | None, nd: int = 3) -> str:
    return "—" if x is None else f"{x:.{nd}f}"


def table(rows: list[dict], cols: list[str]) -> str:
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(out)


def main() -> None:
    rep = S["c_repeats"]
    npb = S["d_nprobs_single"]
    hist = S["b_history_single"]
    ov = S["mech_overlap_single"]
    rp = S["a_replay_p1_vs_p4"]
    th = S["thermal"]
    loads = S["e_load"]
    s1s0 = S["e_s1_vs_s0_d0_texts"]
    drift = S["lp_drift_s1_vs_s0"]
    idle = S["lp_drift_idle_repeats"]
    ovd = S["lp_drift_overlap_single"]
    n_s1s0 = len(s1s0)
    n_s1s0_same = sum(r["texts_identical"] for r in s1s0)
    load_rows = []
    for name, v in loads.items():
        if not v:
            continue
        load_rows.append(
            {
                "koşu": name,
                "episod": v["n_episodes"],
                "odak çağrı": v["n_focal_calls"],
                "medyan≥2 payı": pct(v["frac_calls_median_ge2"]),
                "tüm örnek≥2 payı": pct(v["frac_calls_all_ge2"]),
                "ort. aktif slot": f(v["mean_active_slots"], 2),
                "ort. episod s": f(v["episode_wall_s_mean"], 1),
                "S0'a oran": f(v.get("wall_ratio_vs_s0"), 2),
                "bg istek/hata": f"{v['n_bg_requests']}/{v['n_bg_errors']}",
                "ort. boşaltma s": f(v["drain_s_mean"], 1),
            }
        )
    drift_rows = [
        {
            "koşu": k,
            "eşleşen çağrı": v["n_calls"],
            "logprob farkı >0": v["n_nonzero"],
            "medyan maks abs Δ": f(v["median_max_abs_diff"], 4),
            "maks abs Δ": f(v["max_abs_diff"], 4),
        }
        for k, v in drift.items()
    ]
    par = S["a_parallel1_vs_repeats"]
    np0 = S["d_nprobs0_vs_repeats"]
    doc = f"""# CALIBRATION.md — Faz 2 kalibrasyon paketi (domain `calib`)

> Otomatik üretildi: `uv run python -m agentvar.reports.calib_summary && uv run python -m agentvar.reports.calib_doc`.
> Kaynak: `runs/calib/*` (ham JSONL git dışı) → `results/calib/summary.json`. Bu dosyadaki her sayı oradan gelir.
> Bu veriler **yalnız kalibrasyon** içindir (domain `calib`); doğrulayıcı analize girmez.
> **Üç (ya da on) aynı çıktı determinizm kanıtı değildir**: yalnız test edilen koşullarda farklılık gözlenmediğini söyler.

Kurulum: model Qwen3-4B-Instruct-2507 Q8_0, llama.cpp `dd099a6`, bayraklar `docs/ENVIRONMENT.md §4`, görevler: Faz 1'in iki
örnek görevi (`ex_files_easy`, `ex_inv_medium`; ana görevler Faz 3'te). Tekil çağrı kontrolleri, `repeats` koşusunda
toplanan {npb["n_prompts"]} farklı gerçek odak istemi üzerinde (`runs/calib/single_prompts.json`) yapıldı.

## (c) Uzun sabit-seed tekrarları (×10, `--parallel 4`, boşta)
{table(rep, ["task", "cell", "rep", "n", "distinct_texts", "distinct_actions", "outcomes"])}

Logprob düzeyinde kontrol: aynı boşta D0 çağrılarının {idle["n_pairs"]} tekrar çiftinde sıfırdan farklı logprob farkı
sayısı **{idle["n_nonzero"]}** (maks |Δ| = {f(idle["max_abs_diff"], 4)}). Boşta sistem bit düzeyinde tekrarlanabilir görünüyor; D1'de
sabit seed ile örnekleme de tekrarlanabilir (E1 dahil).

## (d) `n_probs` açık/kapalı eşleştirmesi
- Tekil çağrı: D0'da n_probs=5 ile 0 arasında aynı metin {npb["D0_np5_vs_np0_identical"]}/{npb["n_prompts"]}, D1 (sabit seed)
  {npb["D1_np5_vs_np0_identical"]}/{npb["n_prompts"]}; n_probs=5 kendi tekrarı D0 {npb["D0_np5_vs_np5_identical"]}/{npb["n_prompts"]},
  D1 {npb["D1_np5_vs_np5_identical"]}/{npb["n_prompts"]}.
- Episod düzeyi (n_probs=0, ×3) ile `repeats` (n_probs=5, ×10) karşılaştırması:
{table(np0, ["task", "cell", "n_a", "n_b", "texts_identical", "actions_identical"])}

Sonuç: test edilen koşullarda logprob istemek üretilen metni değiştirmedi. Protokol gereği `n_probs=5` bütün hücrelerde sabit.

## (b) Farklı önceki istek geçmişi
Her istem için: geçmişsiz / kısa önceki istek / uzun önceki istek / tekrar geçmişsiz (aralarda sunucu boşta beklenir).
Dört varyantın tümü aynı: {hist["all_identical"]}/{hist["n_prompts"]} istem (kısa: {hist["identical_D0_short_vs_none"]},
uzun: {hist["identical_D0_long_vs_none"]}). `cache_prompt=false` + `--cache-ram 0` altında önceki istek, sonrakini etkilemedi;
slot silme (bu sürümde 501) gerekmiyor.

## (a) `--parallel 1` ve `--parallel 4` (boşta)
- Tekil çağrı (aynı {rp.get("D0_n")} istem): D0 aynı {rp.get("D0_identical")}/{rp.get("D0_n")}, D1 aynı {rp.get("D1_identical")}/{rp.get("D1_n")}.
- Episod düzeyi (`--parallel 1`, ×3) ile `repeats` (`--parallel 4`, ×10):
{table(par, ["task", "cell", "n_a", "n_b", "texts_identical", "actions_identical"])}

Slot sayısı ayarı boşta çıktıyı değiştirmedi; dolayısıyla S0/S1 farkı "ayar farkı" ile karışmıyor (her iki düzey `--parallel 4`).

## (e) S1 yükünün gerçekten uygulandığının kanıtı ve oran seçimi
`/slots` her odak çağrı boyunca 100 ms aralıkla örneklendi (S0'da da). Bir çağrı "yüklü" ⇔ örneklerin medyanı ≥2 işlenen slot
(odak dahil; ölçüt veriden önce `docs/DECISIONS.md`'ye yazıldı).

{table(load_rows, list(load_rows[0].keys()) if load_rows else [])}

S0'da ≥2 aktif slot görülen çağrı payı: {pct(loads["load_s0"]["frac_calls_any_gt1"])} (beklenen 0).
Şekil: `docs/figs/calib_load.png` (çağrı sırasında aktif slot dağılımı).

**Seçim (önceden yazılmış kural):** ölçütü sağlayan en düşük oran → **{SEL["rate_per_s"]} istek/s/istemci**.
{SEL["note"]}

## Mekanizma: yük sayısal olarak etkiliyor mu? (keşifsel kalibrasyon gözlemi)
- **Metin düzeyi:** D0'da S1 odak episodları S0 karşılıklarıyla aynı metni üretti: {n_s1s0_same}/{n_s1s0} episod
  (3 oran × 2 görev × 3 rep). Kasıtlı prefill çakışması testinde (odak decode'u sırasında 3 uzun arka plan prefill'i)
  metin aynı: t=0 {ov["identical_D0_ov_t0_vs_none"]}/{ov["n_prompts"]}, kademeli {ov["identical_D0_ov_stagger_vs_none"]}/{ov["n_prompts"]}.
- **Logprob düzeyi:** yük altında logprob'lar **değişiyor**:

{table(drift_rows, list(drift_rows[0].keys()) if drift_rows else [])}

  Prefill çakışması testinde (ilk 3 token): t=0 {ovd["ov_t0"]["n_nonzero"]}/{ovd["ov_t0"]["n"]} çağrıda fark (maks |Δ| {f(ovd["ov_t0"]["max_abs_diff"], 4)}),
  kademeli {ovd["ov_stagger"]["n_nonzero"]}/{ovd["ov_stagger"]["n"]}, boşta tekrar {ovd["idle_repeat"]["n_nonzero"]}/{ovd["idle_repeat"]["n"]}.
- **Yorum (dar):** bu sürüm/donanımda sunucu **batch-invariant değil**: eşzamanlı yük, aynı istemin logprob'larını sayısal olarak
  kaydırıyor; boşta ise kayma yok. İki kolay örnek görevde model çok emin olduğu için (seçilen tokenların logprob'u ≈0) bu kayma
  argmax'ı değiştirmedi. Greedy altında S'nin eylem düzeyinde etkisi, büyük olasılıkla ilk iki aday arasındaki marjın küçük olduğu
  karar noktalarının sıklığına bağlı olacaktır (RQ3 "ayrışma tokeninde logprob farkı" bunu ölçer). Bu bir **hipotezdir**; ana görevlerdeki
  durum pilot (Faz 4) ve ana deneyde ölçülür. S etkisinin sıfır çıkması da protokol §8'e göre raporlanacak geçerli bir sonuçtur.

## Termal kontrol (MacBook Air, fansız)
`repeats` koşusundaki {th["n_calls"]} S0 odak çağrısında üretim hızı: ilk %10 ort. {f(th["tok_s_first_decile_mean"], 1)} tok/s, son %10 ort.
{f(th["tok_s_last_decile_mean"], 1)} tok/s (min {f(th["tok_s_min"], 1)}, maks {f(th["tok_s_max"], 1)}). Şekil `docs/figs/calib_thermal.png`.
Hız dalgalanması boşta metni değiştirmedi (bkz. (c)); uzun koşularda izlenmeye devam edilir.

## Açık noktalar (sonraki fazlar)
1. Kalibrasyon yalnız 2 kolay/orta örnek görevle yapıldı; episodlar kısa. Yük ölçütü ana görevlerde pilotta (Faz 4) yeniden doğrulanır
   (≥%80 yüklü çağrı); sağlanmazsa oran önceden belirlenen sırayla (0.1 → 0.2) yükseltilir ve DECISIONS'a yazılır.
2. `n_probs` + `json_schema` birlikteyken dönen top-k olasılıkların grammar öncesi mi sonrası mı olduğu doğrulanmadı (adaylarda grammar
   dışı tokenlar görülüyor → büyük olasılıkla öncesi). RQ3 logprob farkı yorumunda belirtilecek.
3. Tekil çağrı kontrolleri {npb["n_prompts"]} istemle sınırlı.
"""
    (ROOT / "docs" / "CALIBRATION.md").write_text(doc, encoding="utf-8")
    print("wrote docs/CALIBRATION.md")


if __name__ == "__main__":
    main()
