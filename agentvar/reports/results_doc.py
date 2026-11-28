"""Turkish results summary (PLAN Faz 7 `docs/RESULTS_SUMMARY.md`) rendered from <results>/numbers.json,
<results>/exploratory/s_identity.json and the figure/example files. Claim wording is chosen mechanically from the
PROTOCOL §8 class of each contrast; every number is interpolated (no hand-typed results).
Usage: python -m agentvar.reports.results_doc --results results --out docs/RESULTS_SUMMARY.md [--demo "<banner>"]
"""

from __future__ import annotations

import argparse
import json
import pathlib

CLAIM = {
    "informative effect": "aralık 0'ı dışlıyor → **bilgilendirici etki** (yalnız bu sistem ve görev paneli için dar kapsamlı ampirik bilgi)",
    "precise bound": 'aralık tamamen [−δ, +δ] içinde → **hassas sınır** (yalnız test edilen sistem için pratik önemsizlik sınırı; genel "etki yok" iddiası değildir)',
    "inconclusive": 'aralık hem ihmal edilebilir hem önemli değerleri içeriyor → **sonuçsuz** ("etki yok" da "katkı kesinleşti" de denemez)',
}
NAMES = {
    "theta": "θ = S×E ∣ D0 (birincil)",
    "S_D0E0": "S ∣ D0,E0",
    "E_D0S0": "E ∣ D0,S0",
    "D_S0E0": "D ∣ S0,E0",
    "SxD_E0": "S×D ∣ E0",
    "theta_distance": "θ (eylem uzaklığı)",
}
CELLS = ["D0S0E0", "D0S0E1", "D0S1E0", "D0S1E1", "D1S0E0", "D1S0E1", "D1S1E0", "D1S1E1"]


def f(x, nd=3):
    return "—" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))


S_CONTRASTS = {"theta", "S_D0E0", "SxD_E0", "theta_distance"}
RESTRICTED = "(yük kabulü sağlanmadı → S hakkında sınıf iddiası kurulmaz; PREREGISTRATION §8)"


def shown_class(n: dict, c: str) -> str:
    cls = n[f"contrast.{c}.class"]
    if c in S_CONTRASTS and n.get("claims.S_restricted"):
        return f"{cls} {RESTRICTED}"
    return cls


def interval_source(n: dict, c: str) -> str:
    if n.get(f"contrast.{c}.zero_event"):
        return "sıfır-olay sınırı"
    if n.get(f"contrast.{c}.s_discordance.used"):
        return f"S-uyuşmazlık sınırı (k={n[f'contrast.{c}.s_discordance.k']}/N={n[f'contrast.{c}.s_discordance.N']})"
    return "yöntem A"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--demo", default=None, help="banner text; marks the document as a DEMO")
    ap.add_argument("--data", default=None, help="block dir (optional): adds always/never-success task counts")
    a = ap.parse_args()
    R = pathlib.Path(a.results)
    n = json.loads((R / "numbers.json").read_text())
    exp_p = R / "exploratory" / "s_identity.json"
    ex = json.loads(exp_p.read_text()) if exp_p.exists() else {}
    d = n["meta.delta"]
    det_p = R / "details.json"
    det = json.loads(det_p.read_text()) if det_p.exists() else {}
    th_det = det.get("contrasts", {}).get("theta", {})
    th_pt, th_tasks = th_det.get("per_task") or [], th_det.get("tasks") or []
    nz = [(t, v) for t, v in zip(th_tasks, th_pt, strict=True) if v]
    if th_pt and th_tasks:
        sd_b = n.get("theta.s_discordance.bound")
        theta_conc = (
            f"\n- Yoğunlaşma (açıklama; sınıf değişmez): görev düzeyi (tüm-çift) θ katkıları {len(th_pt)} görevin "
            f"{len(th_pt) - len(nz)}'inde 0; sıfırdan farklı olanlar: "
            + (", ".join(f"{t} ({f(v)})" for t, v in nz) if nz else "yok")
            + ". Sınıf ön kayıtlı yöntem A'dan gelir; ancak sonuç az sayıda göreve dayanır"
            + (
                f" ve birlikte raporlanan S-uyuşmazlık sınırı (±{f(sd_b)}) δ = {d} değerinden geniştir"
                if sd_b is not None and sd_b > d
                else ""
            )
            + ". Bu durum makalede sınırlılık olarak belirtilmelidir."
        )
    else:
        theta_conc = ""
    hw_note = (
        ""
        if a.demo
        else "\n- Donanım sapması (ön kayıt §13): ana blok, ön kayıttaki fansız Apple M5 MacBook Air yerine tek bir "
        "Apple M5 MacBook Pro'da (Mac17,2) sıfırdan koşuldu; Air'de ısınma nedeniyle durdurulan 19 episodluk blok "
        "(`runs/main_aborted_m5_20261117/`) analize girmez (`docs/DECISIONS.md`, `docs/ENVIRONMENT.md` §7)."
    )
    banner = f"> ⚠️ **{a.demo}**\n\n" if a.demo else ""
    cell_rows = "\n".join(
        f"| {c} | {f(n.get(f'cells.{c}.success'))} | {f(n.get(f'cells.{c}.V'))} | {f(n.get(f'cells.{c}.distance'))} |"
        for c in CELLS
    )
    con_rows = "\n".join(
        f"| {NAMES[c]} | {f(n[f'contrast.{c}.point'])} | {f(n.get(f'contrast.{c}.point_allpairs'))} | "
        f"[{f(n[f'contrast.{c}.ci_low'])}, {f(n[f'contrast.{c}.ci_high'])}] | "
        f"{interval_source(n, c)} | {shown_class(n, c)} | "
        f"{'—' if c == 'theta' else ('ret' if n.get(f'contrast.{c}.holm_reject') else 'ret yok')} |"
        for c in NAMES
    )
    th = n["theta.class"]
    h1_zero = (
        " Sıfır olay gözlendi; bu, etki yokluğunun kanıtı değildir (üst sınır verildi)."
        if n.get("contrast.S_D0E0.zero_event")
        else ""
    )
    d_cls = n["contrast.D_S0E0.class"]
    if d_cls == "informative effect":
        h2_verdict = "D'nin etkisi bilgilendirici; kaynakların sıralaması için ön kayıtlı bir test yoktur (betimsel)."
    else:
        h2_verdict = (
            f"bu panelde **desteklenmedi** — D | S0,E0 {d_cls}. D ile E arasında ön kayıtlı bir karşılaştırma yoktur; "
            'E\'nin noktasal olarak büyük olması yalnız betimseldir, çıkarımsal bir "E > D" iddiası kurulmaz.'
        )
    lvl = int(round(100 * n["meta.level"]))
    theta_claim = RESTRICTED if n.get("claims.S_restricted") else CLAIM[th]
    sd = ex.get("D0", {})
    lpd = sd.get("logprob_drift", {})
    la = n.get("load.accept.all")
    restricted = n.get("claims.S_restricted")
    sens = " · ".join(
        f"{m}: [{f(n.get(f'sensitivity.theta.{m}.low'))}, {f(n.get(f'sensitivity.theta.{m}.high'))}] ({n.get(f'sensitivity.theta.{m}.class')})"
        for m in ("B", "C", "TB")
    )
    div_rows = "\n".join(
        f"| {c} | {n.get(f'divergence.{c}.n_pairs')} | {f(n.get(f'divergence.{c}.share_tool_divergent'), 2)} | "
        f"{f(n.get(f'divergence.{c}.median_first_div_tool'), 1)} / {f(n.get(f'divergence.{c}.median_first_div_token'), 1)} | "
        f"{f(n.get(f'divergence.{c}.median_gap_pre_grammar'), 2)} | {f(n.get(f'divergence.{c}.share_same_path_both_success'), 2)} | "
        f"{f(n.get(f'divergence.{c}.share_diff_path_both_success'), 2)} | "
        f"{f(n.get(f'divergence.{c}.share_both_fail_same_path'), 2)} / {f(n.get(f'divergence.{c}.share_both_fail_diff_path'), 2)} | "
        f"{f(n.get(f'divergence.{c}.share_discordant_outcome'), 2)} |"
        for c in CELLS
    )
    extremes = "Her zaman/hiçbir zaman başarılı görev sayısı: (blok verilmedi)"
    if a.data:
        from collections import defaultdict as _dd

        from agentvar.tracelog.writer import read_jsonl

        succ = _dd(list)
        for r in read_jsonl(pathlib.Path(a.data) / "episodes.jsonl"):
            if r["type"] == "episode" and r["outcome"] != "infra_error":
                succ[r["task_id"]].append(bool(r["success"]))
        always = sorted(t for t, v in succ.items() if all(v))
        never = sorted(t for t, v in succ.items() if not any(v))
        extremes = (
            f"Tüm hücrelerde her zaman başarılı görev: {len(always)} ({', '.join(always) or '—'}); "
            f"hiçbir zaman başarılı olmayan: {len(never)} ({', '.join(never) or '—'}) — panelde kalır, V'ye 0 katkı verir."
        )

    def _explo_line(dkey: str) -> str:
        dd = ex.get(dkey) or {}
        if not dd:
            return f"{dkey}: veri yok."
        k, nn = dd.get("n_text_changed"), dd.get("n_pairs")
        u = dd.get("upper95_text_changed")
        if k == 0:
            return (
                f"{dkey}: CRN eşli {nn} S1/S0 koşu çiftinin hiçbirinde yükün tamamlama metnini değiştirdiği gözlenmedi "
                f'(0/{nn}); bu oran için tek yönlü %95 üst sınır {f(u)}. (Gözlenmemesi "etki yok" anlamına gelmez.)'
            )
        return f"{dkey}: CRN eşli {nn} S1/S0 koşu çiftinin {k}'sinde metin değişti (tek yönlü %95 üst sınır {f(u)})."

    def _by_e(dkey: str) -> str:
        dd = ex.get(dkey) or {}
        be = dd.get("by_E") or {}
        if not be:
            return ""
        parts = [
            f"{e}: metin {v['n_text_changed']}/{v['n_pairs']}, eylem {v['n_action_changed']}, sonuç {v['n_outcome_changed']}"
            for e, v in be.items()
        ]
        tasks = sorted({c["task_id"] for c in dd.get("changed_pairs", [])})
        return (
            f"{dkey} E kırılımı — "
            + "; ".join(parts)
            + f". Değişen çiftler {dd.get('n_tasks_with_change')} göreve dağılıyor ({', '.join(tasks) or '—'}); "
            f"sonuç yönü S0 başarılı → S1 başarısız {dd.get('n_outcome_S0_success_S1_fail')}, "
            f"S0 başarısız → S1 başarılı {dd.get('n_outcome_S0_fail_S1_success')}."
        )

    explo_lines = [_explo_line("D0"), _by_e("D0"), _explo_line("D1"), _by_e("D1")]
    d0n = (ex.get("D0") or {}).get("n_pairs")
    d0o = (d0n or 0) - ((ex.get("D0") or {}).get("identical_outcomes") or 0)
    explo_lines = [x for x in explo_lines if x]
    explo_lines.append(
        "Çiftler görev içinde kümelenmiştir (aynı görevin tekrarları); yukarıdaki üst sınırlar bağımsızlık varsayar ve bu "
        "nedenle iyimserdir."
        + (
            f" Yük etkisizdir denemez: D0'da yük {d0o}/{d0n} CRN çiftinde doğrulanmış sonucu değiştirdi (randomize S "
            "müdahalesinin toplam etkisi; ilk farklı adımın sonucu belirlediği iddia edilmez)."
            if d0o
            else ""
        )
        if (ex.get("D0") or {}).get("by_E")
        else ""
    )
    explo_lines = [x for x in explo_lines if x]
    if lpd:
        explo_lines.append(
            f"D0 odak çağrılarında (aynı istem) logprob kayması {lpd.get('n_nonzero')}/{lpd.get('n_calls')} çağrıda sıfırdan farklı "
            f"(medyan maks |Δ| {f(lpd.get('median_max_abs'), 4)}, en çok {f(lpd.get('max_abs'), 4)}; grammar öncesi dağılım; aynı aday "
            "tokenlar karşılaştırıldığı için alt sınır)."
        )
    explo_lines.append("Bu bölüm **keşifseldir**; doğrulayıcı iddialara dayanak olmaz.")
    explo = "\n".join(f"- {x}" for x in explo_lines)
    examples = sorted(p.name for p in (R / "examples").glob("*.md")) if (R / "examples").exists() else []
    doc = f"""{banner}# Sonuç özeti — {"DEMO" if a.demo else "ana deney"} (`{n["meta.data"]}`)

> Otomatik üretildi: `python -m agentvar.reports.results_doc --results {a.results}`. Kaynak: `{a.results}/numbers.json`
> (dondurulmuş analiz `analysis-v1`), keşifsel: `{a.results}/exploratory/`. Sınıflandırma PROTOCOL §8, δ = {d}.

## 1. Veri ve bütünlük
- Alan `{n["meta.domain"]}`, {n["meta.n_tasks"]} görev × 8 hücre × r = {n["meta.r"]}; beklenen birim {n["n.units_expected"]}, kullanılan {n["n.units_kept"]},
  eksik {n["n.units_missing"]} (infra_error_final {n["n.units_missing_infra_error_final"]}); infra_error satırı {n["n.infra_error_rows"]}.
- Veri commit'i `{n["meta.data_git_sha"][:12]}`, config hash `{n["meta.data_config_hash"][:12]}`; birincil aralık yöntemi {n["meta.primary_method"]}, %{int(100 * n["meta.level"])}.
- Ön kayıtlı yük kabulü (D0 kapsamı): **{"sağlandı" if la else "SAĞLANMADI"}**{"" if not restricted else " → S hakkında iddia kurulmaz"}:
  en düşük yüklü çağrı payı {f(n.get("load.accept.min_loaded_share"), 2)} (ikinci yarı {f(n.get("load.accept.min_second_half_loaded_share"), 2)}),
  |E1−E0| ort. aktif slot farkı {f(n.get("load.accept.abs_E1_minus_E0_mean_active"), 3)}, S0 kontrolünde >1 slot payı {f(n.get("load.accept.s0_share_any_gt1"), 3)}.
- {extremes}{hw_note}

## 2. Hücreler
| hücre | başarı | V | eylem uzaklığı |
|---|---|---|---|
{cell_rows}

Şekil: `{a.results}/figs/fig_cells.pdf`.

## 3. Ana sonuç (RQ2, H_main)
θ = **{f(n["theta.point"])}**, %{lvl} aralık [{f(n["theta.ci_low"])}, {f(n["theta.ci_high"])}] ({interval_source(n, "theta")}) → sınıf **{th}**.
Yorum: {theta_claim}.
Ayrık-çift nokta tahmini {f(n["theta.point"])}, tüm-çift tahmini {f(n.get("theta.point_allpairs"))}; S-uyuşmazlık k/N = {n.get("theta.s_discordance.k")}/{n.get("theta.s_discordance.N")}
(sınır ±{f(n.get("theta.s_discordance.bound"))}); düşen/kullanılamayan çift {n.get("contrast.theta.pairs_dropped")}/{n.get("contrast.theta.pairs_unusable")}.{theta_conc}

## 4. Kontrast ailesi (RQ1)
| kontrast | nokta (ayrık-çift) | tüm-çift | %{lvl} aralık | aralık kaynağı | sınıf | Holm (α=0.05) |
|---|---|---|---|---|---|---|
{con_rows}

Şekil: `{a.results}/figs/fig_contrasts.pdf`. Holm ile reddedilen ikincil kontrast sayısı: {n["holm.n_rejected"]}.
Nokta tahmini, aralığın merkezlendiği ön kayıtlı ayrık-çift tahminidir (prereg §6.2/1); tüm-çift sütunu §2'deki hücre V
farklarıyla eşleşen betimsel U-istatistiğidir, bu yüzden ikisi farklı olabilir.
- **H1** (D0'da S1 > 0 ayrışma): S | D0,E0 sınıfı **{n["contrast.S_D0E0.class"]}**; S-uyuşmazlık k/N = {n.get("contrast.S_D0E0.s_discordance.k")}/{n.get("contrast.S_D0E0.s_discordance.N")}.{h1_zero}
- **H2** (D en büyük tek kaynak): D | S0,E0 = {f(n["contrast.D_S0E0.point"])} ({n["contrast.D_S0E0.class"]}); S | D0,E0 = {f(n["contrast.S_D0E0.point"])}; E | D0,S0 = {f(n["contrast.E_D0S0.point"])} ({n["contrast.E_D0S0.class"]}).
  Hüküm: {h2_verdict}
- **H3** (E1 tutarsızlığı değiştirir): E | D0,S0 sınıfı **{n["contrast.E_D0S0.class"]}**. E1 tek bir **bileşik perturbasyondur** (hata + sıra
  etkileri birlikte; bileşenlere ayrılmaz, prereg §3). V(D0,S0,E0) = 0 tasarım gereğidir (prereg §6.0); bu nedenle E | D0,S0, tekrarlar
  arasında değişen ortam seed'lerinin deterministik tabana eklediği ayrışmayı ölçer ve yalnız bu sistem/panel için geçerlidir.

## 5. Duyarlılık (doğrulayıcı değil)
θ için: {sens}. (Görev bootstrap'ı yalnız yaklaşık duyarlılık analizidir.)

## 6. Nerede ayrışıyor? (RQ3, yalnız betimsel)
| hücre | koşu çifti | araç düzeyinde ayrışan pay | medyan ilk farklı araç / token | medyan top-1 − top-2 logprob farkı (grammar öncesi) | aynı yol & ikisi başarılı | farklı yol & ikisi başarılı | ikisi başarısız aynı / farklı yol | uyuşmaz sonuç |
|---|---|---|---|---|---|---|---|---|
{div_rows}

Not: bir görev × hücre içindeki çiftler koşuları paylaşır (r koşudan r(r−1)/2 çift); bağımsız gözlem değildir.
Logprob farkı sütunu yalnız iki koşu ilk farklı tokende **aynı istemi** gördüğünde "örneklemede yakın eşitlik" anlamı taşır; E1
hücrelerinde ayrışma çoğunlukla farklı ortam gözlemlerinden (hata/sıra) kaynaklanır ve iki koşu farklı istem görür, bu yüzden oradaki
büyük farklar yakın eşitlik ölçüsü değildir. İlk ayrışmanın başarısızlığa *neden olduğu* iddia edilmez. Şekil: `{a.results}/figs/fig_firstdiv.pdf`.
Nitel örnekler (`{a.results}/examples/`): {", ".join(examples) if examples else "—"}.

## 7. Keşifsel (ön kayıtsız) — yük tek başına bir koşuyu değiştiriyor mu?
{explo}

## 8. Sınırlılıklar
Tek küçük kuantize model, tek makine/arka uç{"" if a.demo else " (ön kayıttan donanım sapması: M5 MacBook Air yerine M5 MacBook Pro)"}, sabit görev paneli (gelecek görevlere genelleme yok), r = {n["meta.r"]} ile sınırlı güç,
S1 gerçekleşen yükünün duvar saatine bağlılığı, logprob'ların grammar öncesi dağılım olması. {"**Bu bir DEMO'dur: " + str(n["meta.n_tasks"]) + " görev ve r=" + str(n["meta.r"]) + " ile ön kayıtlı tasarımın (24 görev × r=6) çok altındadır; hiçbir sayı bulgu olarak kullanılamaz.**" if a.demo else ""}
"""
    pathlib.Path(a.out).write_text(doc, encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
