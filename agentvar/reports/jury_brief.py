# ruff: noqa: E501  (markdown template lines)
"""One-page Turkish jury brief (PLAN Faz 9 ``docs/JURY_BRIEF.md``), rendered from results/numbers.json and
results/paper/numbers_extra.json so that no number is hand-typed (CLAUDE.md rule 1).
Usage: python -m agentvar.reports.jury_brief --results results --out docs/JURY_BRIEF.md
"""

from __future__ import annotations

import argparse
import json
import pathlib

CLS_TR = {"informative effect": "bilgilendirici etki", "precise bound": "hassas sınır", "inconclusive": "sonuçsuz"}


def f(x: float, nd: int = 3) -> str:
    return f"{x:.{nd}f}"


def render(n: dict, x: dict) -> str:
    c = lambda k: CLS_TR[n[f"contrast.{k}.class"]]  # noqa: E731
    iv = lambda k: f"[{f(n[f'contrast.{k}.ci_low'])}, {f(n[f'contrast.{k}.ci_high'])}]"  # noqa: E731
    return f"""# Jüriye özet (1 sayfa)

> Otomatik üretildi (`python -m agentvar.reports.jury_brief`); sayılar `results/numbers.json` ve
> `results/paper/numbers_extra.json`'dan gelir. Makale: `paper/build/main.pdf` (İngilizce).

**Soru.** Aynı LLM ajanı aynı göreve tekrar çalıştırıldığında sonuç neden değişiyor? Yerel, kuantize bir model
(Qwen3-4B-Instruct-2507, Q8_0; llama.cpp, Apple Silicon/Metal) üzerinde üç müdahaleyi faktöriyel olarak açıp kapattık:
**D** decoding (greedy / örnekleme), **S** sunucu yükü (tek episod / eşzamanlı arka plan yükü), **E** ortam (temiz /
sınırlı bileşik perturbasyon: geçici araç hataları + liste sırası). 2×2×2 = 8 hücre, {n["meta.n_tasks"]} görev,
r = {n["meta.r"]} → {n["n.units_kept"]}/{n["n.units_expected"]} episod; başarıyı yalnız kod tabanlı son-durum
doğrulayıcısı belirler.

**Ölçüt ve ana hipotez (ön kayıtlı).** V = iki bağımsız koşunun farklı başarı sonucu verme olasılığı. Ana katkı:
greedy altında yük × ortam etkileşimi θ = [V(D0,S1,E1) − V(D0,S0,E1)] − [V(D0,S1,E0) − V(D0,S0,E0)]. Protokol ve analiz
kodu ana koşudan önce donduruldu (danışman onayı); sınıflandırma δ = {n["meta.delta"]} ile önceden tanımlıydı.

**Ana sonuç.** θ = {f(n["theta.point"])}, %95 aralık [{f(n["theta.ci_low"])}, {f(n["theta.ci_high"])}] →
**{CLS_TR[n["theta.class"]]}**: test edilen sistem için etkileşim ±{n["meta.delta"]} içinde. Bu sınır **kırılgandır**:
{x["conc.theta.n_tasks"]} görevin {x["conc.theta.n_tasks_zero"]}'ünde katkı sıfır, yalnız `{x["conc.theta.tasks_nonzero"]}`
katkı veriyor; birlikte raporlanan S-uyuşmazlık sınırı (±{f(n["theta.s_discordance.bound"])}) δ'dan geniş. "Etki yok"
denmez.

**İkincil sonuçlar (Holm).**
- Ortam (E | D0,S0): {f(n["contrast.E_D0S0.point"])} {iv("E_D0S0")} → **{c("E_D0S0")}** (tek bileşik perturbasyon; bu sistem ve panel için).
- Yük (S | D0,E0): temiz ortamda hiç ayrışma yok, {iv("S_D0E0")} → **{c("S_D0E0")}** (sıfır olay ≠ etki yok).
- Decoding (D | S0,E0): {f(n["contrast.D_S0E0.point"])} {iv("D_S0E0")} → **{c("D_S0E0")}**; "D en büyük kaynak" hipotezi desteklenmedi.

**Keşifsel (ön kayıtsız).** Yük greedy koşularda aynı istemli {x["explo.D0.drift.n_calls"]} çağrının
{x["explo.D0.drift.n_nonzero"]}'inde logprob'ları kaydırdı; {x["explo.D0.n_pairs"]} CRN çiftinin
{x["explo.D0.n_text_changed"]}'ünde metni, {x["explo.D0.n_outcome_changed"]}'ünde doğrulanmış sonucu değiştirdi — hepsi
bozulmuş ortamda (E1). Yani yük etkisiz değil; etkisi seyrek ve göreve yoğunlaşmış.

**Sınırlılıklar.** Tek küçük kuantize model, tek makine/Metal, sabit {n["meta.n_tasks"]} görevlik panel, r = {n["meta.r"]}
ile sınırlı güç, E1 bileşik, ön kayıttan donanım sapması (aynı M5 yongası, farklı fiziksel Mac; iptal edilen
{x["prov.aborted.done"]} episodluk blok analize girmez). Opsiyonel tanı/C2 fazı koşulmadı.

**Yeniden üretim.** `make reproduce`: arşivlenmiş loglardan tüm tablo/şekil/makroları yeniden üretir, commit'li
sonuçlarla birebir aynı olduğunu doğrular ve makaleyi derler. Claude (Anthropic) kod/metin yazımında kullanıldı;
test edilen ajan yerel modeldir (makale, "AI assistance").
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    R = pathlib.Path(a.results)
    n = json.loads((R / "numbers.json").read_text())
    x = json.loads((R / "paper" / "numbers_extra.json").read_text())
    pathlib.Path(a.out).write_text(render(n, x), encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
