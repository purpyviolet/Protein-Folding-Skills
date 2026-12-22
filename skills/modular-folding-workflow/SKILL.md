---
name: modular-folding-workflow
description: Use the namespaced mcp__bench Python tool with persistent /work modules, run self-tests to prevent transcription slips, search multiple folding topologies via the Numba SA kernel, and stop only after geometry and fold-quality gates pass.
---

**Tool invocation (critical):** Always invoke Python execution under the **`mcp__bench` namespace** (its registered `execute_python` tool with `namespace: mcp__bench`, **never** a bare un-namespaced `execute_python` call). If any tool response ever reads `unsupported call: execute_python`, immediately switch to calling the tool through the `mcp__bench` namespace and continue; **never** stop with zero executed calls or without writing `/work/model.pdb`.

Each Python call resets globals while preserving `/work`. Maintain 6 small files in `/work` instead of one-off snippets:
1. `sequence.txt` — raw single-line uppercase 20-AA sequence (call 1).
2. `core.py` — thread limits, `nerf`, `l_cb`, `dih`, `predict_ss_domains`, `init_ang`, `make_sse_contacts`, `@njit` `build_bb6`, and `self_test()`.
3. `fold.py` — `@njit` `score_dom`, `fold_domain`, and `assemble_linkers`, saving `.npy` torsions and JSON summaries.
4. `side.py` — full heavy-atom builder (`CB` via `l_cb`), rotamer packer, C-terminal `OXT`, OpenMM PDB export.
5. `refine.py` — two-stage restrained OpenMM CPU cleanup (`refine_pdb` + retry, with true `omega` `CA-C-N-CA` restraint).
6. `validate.py` — fixed-column geometry **and** fold-quality checker (`check_pdb`).

- **Line 1 of every script** (before importing `numpy`/`scipy`/`openmm`/`numba`): set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`, `BLIS_NUM_THREADS`, `NUMEXPR_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `OPENMM_CPU_THREADS`, `NUMBA_NUM_THREADS` to `"1"`, plus `NUMBA_CACHE_DIR="/work/.numba"` (root filesystem is read-only; keep `@njit(cache=True)` inside saved `/work/*.py` files, never `<stdin>`).
- **Mandatory self-test (before folding):** Immediately after writing `core.py`, run `core.self_test()` and confirm it prints `SELF_TEST_OK`. This catches wrong `ss` integer mappings (`0=C, 1=H, 2=E`), dropped `phi`/`psi` arguments in `build_bb6`, inverted `CB` handedness, and broken H-bond geometry before spending a single second folding.
- **Child calls & logs:** Run heavy stages via `harness_run_python` (`timeout <= 90` s); print `<= 15` concise lines per call.
- **Early *folded* baseline (calls 1–12):** Save `sequence.txt`, write the 6 modules, pass `core.self_test()`, and run 1 full `fold_domain` (+ `assemble_linkers` if `L > 240`) + `side.py` + `refine.py` pass to write an initial valid `/work/model.pdb`. **Never** keep an extended/unfolded chain just because it has zero clashes.
- **Multi-topology search (calls 13+):** Do **not** stop right after the first `PASS` from a single seed! Per domain, explore **4 hypotheses x 4 seeds** (`30000–45000` steps each; see `torsion-domain-folding`), rank strictly by **restraint-free physical energy `e_phys`** (never raw restrained energy) among candidates passing fold-quality metrics (`rg_r <= 1.25`, `w80 <= 1.45`, `lr12 >= 0.55`, `H_R >= 0.65 * pred_H`), then run one targeted 4-seed polish wave on the top 2 topologies before final OpenMM cleanup.
- **Anti-loop:** Never re-run an identical read-only check unless a file changed on disk. On error or timeout, run one tiny 10–16 residue or 200-step probe, patch the `.py` module, and advance. Never alter `model.pdb` using ad-hoc per-residue torsion hacks for 1–4 isolated turn residues; write/promote only via `os.replace` after running `refine.py` and `validate.py`.
- **Promote & finish:** Log winning metrics in `/work/state.json`. Stop tool-free **only** after `validate.py` prints `PASS` on `/work/model.pdb` (both geometry and fold-quality gates, with `H_R` intact).
