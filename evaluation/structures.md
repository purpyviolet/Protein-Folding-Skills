# Structural comparisons

[Project](../README.md) · [中文首页](../README.zh-CN.md) · [Evaluation protocol](README.md) · [Unit scores](official.json)

Of the 34 scored development pairs, **18 had valid first submissions in both conditions**. These are the pairs shown below. In this subset, GDT_TS increased on 16 targets and decreased on two. The [main comparison](../README.md#evaluation) also includes missing and invalid submissions.

## One target, four domains

T1239v1 had the largest increase in mean GDT_TS among these 18 targets. The four domains contributed unequally. Domain 4 gained 25.00 points; domain 2 gained 0.56. Each domain carries one quarter of the task score, so domain 4 alone accounts for 6.25 points of the 10.81-point increase.

[![Four domains of T1239v1. GDT_TS changes from domain 1 through 4 are +10.67, +0.56, +7.00 and +25.00.](../assets/structures/domains.jpg)](../assets/structures/domains.jpg)

**Figure 1. T1239v1 by evaluation unit.** Each row shows the same residues in both predictions and the experimental reference. Each domain is aligned independently. [See domain 4 in the full chain](../assets/structures/domain-context.png) or [rotate the view](../assets/structures/domain-context.gif).

## Paired predictions

**Figure 2. All 18 valid pairs, ordered by change in task GDT_TS.** Read left to right: Qwen4-35B-A3B without skills, the same model with all three skills, and the CASP16 reference. Blue to red follows residue number. Gray in these panels marks predicted residues outside reference coverage. The number below each reference is its coverage; the number under the target ID is the full sequence length.

[![T1239v1, T1239v2 and T1271s6. The reference covers only 93 of 587 residues for T1271s6.](../assets/structures/targets-1.jpg)](../assets/structures/targets-1.jpg)

[![T1228v2, T1244s1 and T1271s4.](../assets/structures/targets-2.jpg)](../assets/structures/targets-2.jpg)

[![T1271s5, T1266 and T1279.](../assets/structures/targets-3.jpg)](../assets/structures/targets-3.jpg)

[![T1246, T1245s1 and T1237. The T1246 reference covers all 168 residues.](../assets/structures/targets-4.jpg)](../assets/structures/targets-4.jpg)

[![T1280, T1272s8 and T1274.](../assets/structures/targets-5.jpg)](../assets/structures/targets-5.jpg)

[![T1271s1, T1214 and T1271s2. GDT_TS fell by 0.31 on T1214 and by 5.02 on T1271s2.](../assets/structures/targets-6.jpg)](../assets/structures/targets-6.jpg)

## Reading the figures

**Alignment.** We rendered the archived submissions with PyMOL. Each prediction was fitted to the reference by a rigid least-squares alignment of corresponding Cα positions. The three columns share an orthographic view and scale within each row and are centered separately. The full-chain views preserve the relative positions of the reference units as deposited. Missing coordinates are left blank.

**Scores.** We used the [official-reference regrade](official.json) of the [first attempts](results.csv). The displayed alignment is for visualization only. Task GDT_TS is the unweighted mean over evaluation units, not a score for a single whole-chain fit. Changes use unrounded scores, with the no-skills score subtracted from the skills score.

**Motion.** The two return archives contain final submissions, not intermediate coordinates. The animated close-up changes the camera angle synchronously in all three columns.

**Sources.** [Dream-Folding-Bench](../README.md#benchmark-citation), [CASP16 reference provenance](README.md#examiner-replay), [task definitions](tasks.json).
