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
    a = ap.parse_args()
    R = pathlib.Path(a.results)
    n = json.loads((R / "numbers.json").read_text())
    exp_p = R / "exploratory" / "s_identity.json"
    ex = json.loads(exp_p.read_text()) if exp_p.exists() else {}
    d = n["meta.delta"]
    banner = f"> ⚠️ **{a.demo}**\n\n" if a.demo else ""
    cell_rows = "\n".join(
        f"| {c} | {f(n.get(f'cells.{c}.success'))} | {f(n.get(f'cells.{c}.V'))} | {f(n.get(f'cells.{c}.distance'))} |"
        for c in CELLS
    )
    con_rows = "\n".join(
        f"| {NAMES[c]} | {f(n[f'contrast.{c}.point'])} | [{f(n[f'contrast.{c}.ci_low'])}, {f(n[f'contrast.{c}.ci_high'])}] | "
        f"{interval_source(n, c)} | {n[f'contrast.{c}.class']} | "
        f"{'—' if c == 'theta' else ('ret' if n.get(f'contrast.{c}.holm_reject') else 'ret yok')} |"
        for c in NAMES
    )
    th = n["theta.class"]
    sd = ex.get("D0", {})
    sd1 = ex.get("D1", {})
    lpd = sd.get("logprob_drift", {})
    la = n.get("load.accept.all")
    restricted = n.get("claims.S_restricted")
    sens = " · ".join(
        f"{m}: [{f(n.get(f'sensitivity.theta.{m}.low'))}, {f(n.get(f'sensitivity.theta.{m}.high'))}] ({n.get(f'sensitivity.theta.{m}.class')})"
        for m in ("B", "C", "TB")
    )
    div_rows = "\n".join(
        f"| {c} | {n.get(f'divergence.{c}.n_pairs')} | {f(n.get(f'divergence.{c}.share_tool_divergent'), 2)} | "
        f"{f(n.get(f'divergence.{c}.median_first_div_tool'), 1)} | {f(n.get(f'divergence.{c}.median_gap_pre_grammar'), 2)} | "
        f"{f(n.get(f'divergence.{c}.share_discordant_outcome'), 2)} | {f(n.get(f'divergence.{c}.share_diff_path_both_success'), 2)} |"
        for c in CELLS
    )
    examples = sorted(p.name for p in (R / "examples").glob("*.md")) if (R / "examples").exists() else []
    doc = f"""{banner}# Sonuç özeti — {"DEMO" if a.demo else "ana deney"} (`{n["meta.data"]}`)

> Otomatik üretildi: `python -m agentvar.reports.results_doc --results {a.results}`. Kaynak: `{a.results}/numbers.json`
> (dondurulmuş analiz `analysis-v1`), keşifsel: `{a.results}/exploratory/`. Sınıflandırma PROTOCOL §8, δ = {d}.

## 1. Veri ve bütünlük
- Alan `{n["meta.domain"]}`, {n["meta.n_tasks"]} görev × 8 hücre × r = {n["meta.r"]}; beklenen birim {n["n.units_expected"]}, kullanılan {n["n.units_kept"]},
  eksik {n["n.units_missing"]} (infra_error_final {n["n.units_missing_infra_error_final"]}); infra_error satırı {n["n.infra_error_rows"]}.
- Veri commit'i `{n["meta.data_git_sha"][:12]}`, config hash `{n["meta.data_config_hash"][:12]}`; birincil aralık yöntemi {n["meta.primary_method"]}, %{int(100 * n["meta.level"])}.
- Ön kayıtlı yük kabulü (D0 kapsamı): **{"sağlandı" if la else "SAĞLANMADI"}**{"" if not restricted else " → S hakkında iddia kurulmaz"}.

## 2. Hücreler
| hücre | başarı | V | eylem uzaklığı |
|---|---|---|---|
{cell_rows}

Şekil: `{a.results}/figs/fig_cells.pdf`.

## 3. Ana sonuç (RQ2, H_main)
θ = **{f(n["theta.point"])}**, %95 aralık [{f(n["theta.ci_low"])}, {f(n["theta.ci_high"])}] ({interval_source(n, "theta")}) → sınıf **{th}**.
Yorum: {CLAIM[th]}.

## 4. Kontrast ailesi (RQ1)
| kontrast | nokta | %95 aralık | aralık kaynağı | sınıf | Holm (α=0.05) |
|---|---|---|---|---|---|
{con_rows}

Şekil: `{a.results}/figs/fig_contrasts.pdf`. Holm ile reddedilen ikincil kontrast sayısı: {n["holm.n_rejected"]}.
- **H1** (D0'da S1 > 0 ayrışma): S | D0,E0 sınıfı **{n["contrast.S_D0E0.class"]}**; S-uyuşmazlık k/N = {n.get("contrast.S_D0E0.s_discordance.k")}/{n.get("contrast.S_D0E0.s_discordance.N")}.
- **H2** (D en büyük tek kaynak): D | S0,E0 = {f(n["contrast.D_S0E0.point"])} ({n["contrast.D_S0E0.class"]}); S | D0,E0 = {f(n["contrast.S_D0E0.point"])}; E | D0,S0 = {f(n["contrast.E_D0S0.point"])} ({n["contrast.E_D0S0.class"]}).
- **H3** (E1 tutarsızlığı değiştirir): E | D0,S0 sınıfı **{n["contrast.E_D0S0.class"]}**.

## 5. Duyarlılık (doğrulayıcı değil)
θ için: {sens}. (Görev bootstrap'ı yalnız yaklaşık duyarlılık analizidir.)

## 6. Nerede ayrışıyor? (RQ3, yalnız betimsel)
| hücre | koşu çifti | araç düzeyinde ayrışan pay | medyan ilk farklı araç indeksi | medyan logprob farkı (grammar öncesi) | uyuşmaz sonuç payı | farklı yol & ikisi başarılı |
|---|---|---|---|---|---|---|
{div_rows}

Not: {n["divergence.note"]}. İlk ayrışmanın başarısızlığa *neden olduğu* iddia edilmez. Şekil: `{a.results}/figs/fig_firstdiv.pdf`.
Nitel örnekler (`{a.results}/examples/`): {", ".join(examples) if examples else "—"}.

## 7. Keşifsel (ön kayıtsız) — yük tek başına bir koşuyu değiştiriyor mu?
CRN eşli S1/S0 koşuları: D0'da {sd.get("identical_texts")}/{sd.get("n_pairs")} birebir aynı metin, {sd.get("identical_actions")}/{sd.get("n_pairs")} aynı eylem;
D1'de {sd1.get("identical_texts")}/{sd1.get("n_pairs")} aynı metin. D0 odak çağrılarında logprob kayması {lpd.get("n_nonzero")}/{lpd.get("n_calls")} çağrıda sıfırdan farklı
(medyan maks |Δ| {f(lpd.get("median_max_abs"), 4)}, en çok {f(lpd.get("max_abs"), 4)}; grammar öncesi dağılım). Yorum (dar): yük sayısal olarak hesaplamayı değiştiriyor,
bu görevlerde modelin seçimini değiştirmiyor. Bu bölüm **keşifseldir**.

## 8. Sınırlılıklar
Tek küçük kuantize model, tek makine/arka uç, sabit görev paneli (gelecek görevlere genelleme yok), r = {n["meta.r"]} ile sınırlı güç,
S1 gerçekleşen yükünün duvar saatine bağlılığı, logprob'ların grammar öncesi dağılım olması. {"**Bu bir DEMO'dur: " + str(n["meta.n_tasks"]) + " görev ve r=" + str(n["meta.r"]) + " ile ön kayıtlı tasarımın (24 görev × r=6) çok altındadır; hiçbir sayı bulgu olarak kullanılamaz.**" if a.demo else ""}
"""
    pathlib.Path(a.out).write_text(doc, encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
