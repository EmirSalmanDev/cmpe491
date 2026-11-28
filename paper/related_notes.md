# Related-work notes (input for the Related Work section)

Source of truth: `docs/LITERATURE.md` (working notes, Turkish) and `docs/PROTOCOL.md` §11.
Bibliography re-verified against primary pages on **2026-11-28** (see `paper/refs.bib` comments).
"Read (full text)" means the full text was fetched and queried with a web-fetch tool, not read line by line.
**Every number quoted in the paper must be re-checked against the PDF before use.**
For "abstract only" sources, the paper may state only what the abstract states.

## Positioning rules (binding)

1. Do **not** write "existing work only studies single calls" or "existing work only measures total variance".
   Multi-step consistency (Yagubyan; Abichandani et al.; Rabanser et al.) and system-level/factorial effects
   (Wiedmann et al.; MASEval) are already studied.
2. Patodiya's ~37.4% (F16) / ~82.5% (Q4_K_M) figures are **divergence between the cache-hit path and the
   recompute path**, not rerun instability. Never quote them as "37%/83% of reruns differ". Patodiya's
   rerun-to-rerun figure is a separate measurement (server prompt cache on; ~79/80 episodes matched with it off).
3. Shen et al. (HBN) is the **direct precedent** of pilot + Neyman allocation. Our C2/P1 is not a methodological
   novelty; describe HBN's extra components (hierarchical pooling, stage weight, async) correctly.
4. Do not write "first in the literature". Allowed framing: in the sources we screened, we found no study that
   randomizes serving load and environment perturbation in the same design and estimates their interaction on
   verified agent outcomes. That is a statement about our screen, not proof of absence.
5. Every ingredient has a precedent: load -> batch -> numerics (He/TML), llama.cpp serving-path divergence
   (Patodiya), agent consistency metrics and first divergence (Yagubyan; Rabanser et al.), fault injection
   (Rabanser et al.; Iannillo et al.), factorial configuration variance (Wiedmann et al.). The contribution is the
   narrow S×E | D0 contrast with verified outcomes on a local quantized llama.cpp/Metal stack.
6. Durai et al. (2026), "The Noise Floor of Agent Evaluation" (Preprints.org 202610.0961): **not accessible**.
   Not in `refs.bib`; do not cite or describe it.

## Entries

### patodiya2026samerequest. Status: read (full text, appendices not read)
- **Measured:** In BFCL multi-turn agent episodes (+ a GSM8K bridge experiment), how far the cache-hit path diverges
  from the recompute path when prefix reuse is on or off (llama.cpp `cache_prompt`, vLLM prefix caching), with
  quantization amplifying it. Rerun divergence is measured separately.
- **Held fixed:** Greedy (T=0), fixed seed, **batch size 1, serial requests, single slot** (the paper says it does
  not measure under concurrent load); RTX 4090, fixed llama.cpp/vLLM versions.
- **Differs:** We hold caching fixed (`cache_prompt=false`) and randomize concurrent load (S) and environment
  perturbation (E) on Apple Silicon/Metal, with verified task success at a workable difficulty.
- **Claim allowed in paper:** The closest serving-side precedent. llama.cpp serving-path choices can change multi-turn
  agent trajectories under greedy decoding, and quantization amplifies cache-induced divergence. The study ran
  without concurrent load. Its percentages are cache-hit vs recompute divergence (rule 2), and its GPU numbers do not
  transfer to our system.

### yagubyan2026consistent. Status: read (full text)
- **Measured:** Behavioural reproducibility of 6 hosted models over 19 tool-calling tasks × 10 repeats: tool-sequence
  similarity (normalized Levenshtein), argument consistency, first-divergence position, exact output match, link to accuracy.
- **Held fixed:** T=1.0, deterministic simulated tools, fixed system prompt, iteration cap. No load or tool-fault
  manipulation; the serving layer is inside the API and not controlled.
- **Differs:** We use similar trajectory metrics only as supporting measures. Our design variable is randomized S and
  E on a pinned local server, and our estimand is the interaction on verified outcomes.
- **Claim allowed in paper:** The precedent for the normalized action-sequence distance and first-divergence analysis,
  so those metrics are not our novelty. Repeated runs of hosted agents diverge, mostly early in the trajectory.

### wiedmann2026agentsaresystems. Status: read (full text, tail not read)
- **Measured:** A full-factorial evaluation of coding agents on scientific tasks over five configuration axes
  (information, reasoning, verification, wall-clock budget, model) with 5 repeats per cell. Variance decomposition
  (ICC/ANOVA) and descriptive interactions.
- **Held fixed:** System prompt, sandbox, tool set, task data. Serving load and tool faults were **not** manipulated.
  Concurrent runs shared one model server, so load was uncontrolled.
- **Differs:** They vary agent **configuration** and we hold it fixed. We vary **serving load and environment
  perturbation** as randomized interventions and target one pre-registered interaction contrast.
- **Claim allowed in paper:** A factorial view of agent-evaluation variance already exists. In their setup a large
  share of variance among runs that pass the hurdle comes from repeating the same configuration. Recheck the exact
  share against the PDF before quoting any number. Do not attribute the load confound to them; that inference is ours.

### emde2026maseval. Status: abstract only
- **Measured (abstract):** A framework-agnostic library that evaluates the whole (multi-)agent system. Across
  3 benchmarks × 3 models × 3 frameworks, the choice of framework matters about as much as the choice of model.
- **Held fixed (abstract):** Not stated. The abstract mentions no repeat consistency, serving load or perturbation.
- **Differs:** We study one fixed system under D/S/E interventions.
- **Claim allowed in paper:** System-level evaluation (framework as a factor) is an established framing. Nothing beyond
  the abstract. Cite as an arXiv preprint; the ACL 2026 demo venue is unverified.

### shen2026speculative. Status: read (full text)
- **Measured:** The variance of a benchmark-mean estimate under a fixed rollout budget, using HBN: a uniform pilot,
  hierarchical Beta-Binomial pooling, integer Neyman allocation of continuation rollouts, and a fixed-weight
  combination of the two stages (plus an async variant). Reported variance reduction over uniform allocation.
- **Held fixed:** Qwen checkpoints, math/MCQ/code benchmarks, T=0.6/top_p=0.95, offline replay of pre-generated
  responses, binary success only, no multi-step agents.
- **Differs:** Our C2/P1 (pilot + Neyman) belongs to this family and is **not novel** (rule 3). The only open niche
  is whether agent-trajectory signals (P2) add value. That question is exploratory and not part of C1.
- **Claim allowed in paper:** Shen et al. is the direct precedent for pilot + Neyman repeat allocation in LLM
  evaluation. It reports variance reductions over uniform allocation on non-agentic benchmarks (verify figures
  against the PDF).

### cheng2026costefficient. Status: abstract only (v1 and v2 abstracts)
- **Measured (abstract):** How to allocate a fixed evaluation budget across tasks and repeated runs. Error bounds use
  disagreement between repeats, with worst-case-optimal rates and matching lower bounds when repeats agree.
  On LiveCodeBench, intervals were narrower than uniform sampling in 15/16 configurations (median width −30.6%).
- **Held fixed (abstract):** Replay over pre-generated outputs. No agent, serving or environment manipulation.
- **Differs:** Our inferential target is a fixed 24-task panel and must be stated explicitly. Their task-coverage
  versus repeats trade-off informs C2 only.
- **Claim allowed in paper:** Only what the **v2** abstract says (above). The v1-only abstract figure (87.0% median MSE
  reduction) and the v1 title should not be used. Cite with the v2 title.

### abichandani2026rsd. Status: abstract only (NeurIPS 2026 virtual page)
- **Measured (abstract):** RSD, a recursive trajectory-level inconsistency metric between two rollouts from the same
  state. It uses NLI-detected contradictions, is adapted from bisimulation metrics and is approximated by a learned
  estimator. Used as a fine-tuning reward, it reduces task-progress variation on τ²-bench and ToolSandbox.
- **Held fixed (abstract):** No serving-load or environment manipulation is mentioned.
- **Differs:** We claim no new semantic metric and train no model. We use a code-based verifier and a canonical
  action distance for one intervention interaction.
- **Claim allowed in paper:** Same-state consistency across rollouts has been studied for multi-step agents, including
  as a training signal. No arXiv id; cite the NeurIPS 2026 poster.

### rabanser2026reliability. Status: read (full text, partial: ~first half)
- **Measured:** Agent reliability along several dimensions, including consistency over K repeats at T=0 (outcome,
  trajectory via normalized Levenshtein, resource) and robustness to injected faults. GAIA and τ-bench airline,
  many API models.
- **Held fixed:** API-served models. Batch-size variation from concurrent server load is **discussed as a residual
  noise source but not manipulated**. In the part we read, consistency is measured on clean runs and robustness
  separately; this is our reading and needs rechecking.
- **Differs:** We randomize serving load (which they do not) and estimate whether load and perturbation interact on
  consistency.
- **Claim allowed in paper:** The nearest framework. It covers both repeat consistency and fault robustness for agents
  and names concurrent load as a possible source. Do not claim it never combines the two axes unless that is rechecked
  in the unread half. **Must be cited** in Related Work (LITERATURE.md THREATS T1).

### iannillo2026mcpfaults. Status: abstract only
- **Measured (abstract):** Tool-call fault injection (MCP-Injector: permanent, transient and intermittent faults with
  seedable schedules, fault model mined from MCP repositories). A factorial design: 2 gpt-oss sizes × 3 agent stacks ×
  3 fault conditions. Permanent-heavy faults sharply degrade completion, and scale does not buy fault tolerance.
- **Held fixed (abstract):** Serving load and repeat consistency are not mentioned.
- **Differs:** Our E is a bounded composite perturbation that serves as one factor, crossed with S, for consistency
  rather than mean quality.
- **Claim allowed in paper:** A precedent for seeded fault injection in tool-calling agents and for factorial
  fault-condition designs. Only the abstract's claims.

### bjarnason2026randomness. Status: abstract only (first accessed 2026-11-28)
- **Measured (abstract):** Variability of single-run pass@1 over 60k SWE-bench Verified trajectories (3 models,
  2 scaffolds). Run choice shifts pass@1 by several points, the std exceeds 1.5 points even at T=0, and trajectories
  diverge early.
- **Held fixed (abstract):** Benchmark, models and scaffolds. No serving or environment manipulation is described.
- **Differs:** They quantify the evaluation noise. We randomize two candidate sources of it and estimate their
  interaction.
- **Claim allowed in paper:** Motivation: run-to-run variance in agentic evaluations is non-trivial even at T=0, so
  multiple runs and power analysis are recommended. Cite as an arXiv preprint; the ICLR 2026 venue is unverified.

### he2025defeating. Status: read (full text)
- **Measured:** Qwen3-235B-A22B-Instruct-2507, T=0, one prompt, 1000 completions. The default vLLM produced many
  distinct outputs; batch-invariant kernels made all of them identical, at some throughput cost.
- **Held fixed:** Prompt, model, T=0, output length, hardware. Main claim: the root cause is the **lack of batch
  invariance** (not concurrency atomics), because server load changes batch size.
- **Differs:** That work is at the level of a single request on GPU + vLLM. We test whether the load -> batch ->
  numerics mechanism reaches multi-step agent trajectories and verified outcomes on llama.cpp/Metal, and whether it
  interacts with environment perturbation. A null effect on Metal is a legitimate outcome.
- **Claim allowed in paper:** The mechanism reference for H1: load-dependent batching breaks bitwise reproducibility
  under greedy decoding on GPU inference servers.

### atil2024nondeterminism. Status: read (full text)
- **Measured:** Run-to-run accuracy and output variation of 5 hosted LLMs on 8 BBH/MMLU tasks over 10 runs under
  "deterministic" settings (TARr@N/TARa@N).
- **Held fixed:** T=0, top_p=1, fixed seed, fixed inputs. A local Llama-3-8B control was deterministic. The causes
  (batching, chunked prefill, prefix caching) are **speculated**, because the hosted servers could not be observed.
- **Differs:** Their tasks are single-step and the server was not controlled. We pin a local server and apply load
  as an intervention.
- **Claim allowed in paper:** Hosted LLMs at T=0 are not run-to-run deterministic, and the server-side causes were
  hypothesized, not tested.

### mustahsan2025stochasticity. Status: read (full text)
- **Measured:** ICC-based decomposition into between-query and within-query variance for agents on GAIA and FRAMES,
  with many trials per question. Also how many trials ICC needs to stabilize and the tasks-versus-repeats trade-off.
- **Held fixed:** Common agent prompt, a timeout, an LLM judge, API-served models. Variance sources are listed but
  not separated.
- **Differs:** We use randomized interventions to get source contrasts and the S×E interaction, and success comes
  from a code-based verifier, not an LLM judge.
- **Claim allowed in paper:** Within-query inconsistency of agents is substantial and measurable with ICC. Do **not**
  use it to support "existing work only measures total variance" (rule 1). Cite as an arXiv preprint; AAAI 2026
  is unverified.

### miller2024errorbars. Status: abstract only
- **Measured (abstract):** A statistical framework that treats eval questions as samples from a population, with
  formulas for analysis, two-model comparison, experiment planning and reporting recommendations.
- **Held fixed:** Not applicable (methods paper).
- **Differs:** Our target is the **fixed 24-task panel**. Task-population inference (task bootstrap) is only an
  approximate sensitivity analysis.
- **Claim allowed in paper:** A reference for treating evaluation as statistical estimation with error bars, and for
  stating that we use a different (fixed-panel) inferential target.

### yao2024taubench. Status: abstract only
- **Measured (abstract):** A tool-agent-user benchmark with an LLM-simulated user, domain API tools and policy rules.
  Success is checked by comparing the final database state with the goal state. It introduces pass^k, with gpt-4o
  below 25% pass^8 in retail.
- **Held fixed (abstract):** No serving or environment manipulation. The user simulator is itself an LLM.
- **Differs:** We have no user simulator and no LLM judge, and the environment is a pure function.
- **Claim allowed in paper:** The precedent for final-state verification and for the pass^k consistency metric (which
  we report as supporting).

### kapoor2024agentsthatmatter. Status: abstract only
- **Measured (abstract):** A critique of agent benchmarking practice: accuracy-only focus, cost ignored, weak
  holdouts, inconsistent practices that hurt reproducibility. It proposes joint cost–accuracy optimization.
- **Held fixed:** Not applicable.
- **Differs:** It is not a consistency experiment. It motivates reporting cost (steps, tokens, wall time).
- **Claim allowed in paper:** Agent evaluations should report cost alongside accuracy, and inconsistent evaluation
  practices undermine reproducibility.

### llamacpp. Software (repository page verified)
- **Use:** Inference server (`llama-server`) built from source at the pinned commit `dd099a6bf…` (build 12413). MIT license.
- **Claim allowed in paper:** Name it, give the commit and cite the URL. No claims about its internals beyond what we
  measured or what is in the pinned source.

### qwen3_4b_instruct_2507 / bartowski_qwen3_4b_gguf / qwen3technicalreport. Model provenance
- **Use:** The agent under test is Qwen3-4B-Instruct-2507 (model card: 4.0B parameters, Apache-2.0), served as the
  bartowski Q8_0 GGUF at the pinned revision. The technical report is cited only as the citation the model card
  requests. **Not read.**
- **Claim allowed in paper:** Model identity, size, license and quantization file. No claims drawn from the technical
  report's contents.

## Left out
- Durai et al. (2026): not accessible (see rule 6).
- Candidates found in the screen but not opened (ReliabilityBench, vLLM LoRA reproducibility, multi-turn survival
  analysis, "How Many Tasks Are Enough", Pilditch, Risk-Aware Adaptive Evaluation, vLLM batch-invariance docs,
  llama.cpp PR #16016): not accessed, not in `refs.bib`.
