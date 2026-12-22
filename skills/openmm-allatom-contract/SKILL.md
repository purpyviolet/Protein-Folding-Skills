---
name: openmm-allatom-contract
description: Build full heavy atoms with OXT, run copy-ready two-stage restrained OpenMM 8.6.1 CPU cleanup (with true CA-C-N-CA omega restraint), strip hydrogens, and enforce fixed-column geometry and fold-quality gates.
---

Use OpenMM only for **final local all-atom relaxation**, never global folding.

## 1. Sidechains, `OXT`, and Serialization (`side.py`)

- Place `CB` via `l_cb` and remaining heavy atoms via `nerf` (`ILE` uses `CD1`, not `CD`; `TYR` includes `OH`; `PRO` ring closed `CD-N ~= 1.47 A`). Verify all expected heavy atoms exist per residue before OpenMM.
- **Pre-pack rotamers:** 2–4 coordinate-descent sweeps over `chi in {-65, +65, 178}` deg (`+-90` aromatic `chi2`), minimizing clashes against fixed backbone and placed neighbors (`10 A`, `cKDTree`).
- **Always add C-terminal `OXT` on residue `L`:** `nerf(N, CA, C, 1.250, 117.5, psi)` (opposite `O` at `psi + pi`).
- **Write via OpenMM** (never hand-format PDB columns): `app.Topology()`, `addChain('A')`, canonical 3-letter names (`id=str(i+1)`), `app.Element.getBySymbol(name[0])`, `top.createStandardBonds()`, `app.PDBFile.writeFile(top, coords*u.angstrom, out, keepIds=True)`.

## 2. Copy-Ready Two-Stage OpenMM 8.6.1 Cleanup (`refine.py`)

Never use `Reference`, `NoCutoff`, periodic boxes with `CutoffNonPeriodic`, or `k >= 1e5` kJ/(mol*nm^2). For `omega`, **always** use the 4 atoms `(CA_i, C_i, N_{i+1}, CA_{i+1})` — never `(N, CA, C, N_{i+1})` (which is `psi`!). Avoid `implicit/obc2.xml` for `L > 250`.

```python
import numpy as np
import openmm as mm
import openmm.app as app
import openmm.unit as u

def _clean_top(top, disulfides=()):
  nt = app.Topology(); ch = nt.addChain("A"); rm = {}
  for r in top.residues():
    nr = nt.addResidue(r.name, ch, id=r.id)
    rm[int(r.id)] = {a.name: nt.addAtom(a.name, a.element, nr) for a in r.atoms()}
  nt.createStandardBonds()
  for i, j in disulfides: nt.addBond(rm[i]["SG"], rm[j]["SG"])
  return nt

def _add_pos_res(sys_, top, pos_nm, ss, scale=1.0, k_cb=0.0):
  f = mm.CustomExternalForce("0.5*k*((x-x0)^2+(y-y0)^2+(z-z0)^2)")
  for p in ("k", "x0", "y0", "z0"): f.addPerParticleParameter(p)
  for a in top.atoms():
    s = int(ss[int(a.residue.id) - 1])
    if a.name == "CA": k = (1000.0 if s else 250.0) * scale
    elif a.name in ("N", "C", "O"): k = (200.0 if s else 80.0) * scale
    elif a.name == "CB" and k_cb > 0.0: k = k_cb * scale
    else: continue
    x, y, z = pos_nm[a.index]
    f.addParticle(a.index, (k, float(x), float(y), float(z)))
  sys_.addForce(f)

def _add_bb_torsions(sys_, top, k_omega=250.0, k_chiral=250.0):
  # Trans omega (CA_i-C_i-N_{i+1}-CA_{i+1} = +-pi) and L-CA chirality (N-C-CA-CB = +2.13 rad)
  fo = mm.CustomTorsionForce("0.5*k*(1.0+cos(theta))"); fo.addPerTorsionParameter("k")
  fc = mm.CustomTorsionForce("0.5*k*(1.0-cos(theta-2.13))"); fc.addPerTorsionParameter("k")
  res = [{a.name: a.index for a in r.atoms()} for r in top.residues()]
  for r in res:
    if "N" in r and "C" in r and "CA" in r and "CB" in r:
      fc.addTorsion(r["N"], r["C"], r["CA"], r["CB"], (k_chiral,))
  for r0, r1 in zip(res, res[1:]):
    if "CA" in r0 and "C" in r0 and "N" in r1 and "CA" in r1:
      fo.addTorsion(r0["CA"], r0["C"], r1["N"], r1["CA"], (k_omega,))
  sys_.addForce(fo); sys_.addForce(fc)

def refine_pdb(in_pdb, out_pdb, ss, steps0=250, steps1=300, scale=1.0, k_omega=250.0, disulfides=()):
  cpu = mm.Platform.getPlatformByName("CPU"); cpu.setPropertyDefaultValue("Threads", "1")
  pdb = app.PDBFile(in_pdb); ff = app.ForceField("amber14-all.xml")
  mod = app.Modeller(_clean_top(pdb.topology, disulfides), pdb.positions)
  mod.addHydrogens(ff, pH=7.0, platform=cpu)
  pos0 = mod.positions.value_in_unit(u.nanometer)
  # Stage 0: soft-core clash relief (prevents NaN)
  s0 = ff.createSystem(mod.topology, nonbondedMethod=app.CutoffNonPeriodic, nonbondedCutoff=1.2*u.nanometer, constraints=None)
  nf_i = next(i for i, f in enumerate(s0.getForces()) if isinstance(f, mm.NonbondedForce))
  nf = s0.getForce(nf_i)
  soft = mm.CustomNonbondedForce("0.5*2200*step(s-r)*(r-s)^2; s=b1+b2")
  soft.setNonbondedMethod(mm.CustomNonbondedForce.CutoffNonPeriodic); soft.setCutoffDistance(0.40*u.nanometer)
  soft.addPerParticleParameter("b")
  rad = {"C": 0.170, "N": 0.152, "O": 0.148, "S": 0.177, "H": 0.093}
  for a in mod.topology.atoms(): soft.addParticle((rad.get(a.element.symbol, 0.170),))
  for ei in range(nf.getNumExceptions()):
    a, b, *_ = nf.getExceptionParameters(ei); soft.addExclusion(a, b)
  s0.removeForce(nf_i); s0.addForce(soft); _add_pos_res(s0, mod.topology, pos0, ss, scale, k_cb=300.0); _add_bb_torsions(s0, mod.topology, k_omega, 1500.0)
  c0 = mm.Context(s0, mm.VerletIntegrator(0.001), cpu, {"Threads": "1"}); c0.setPositions(mod.positions)
  mm.LocalEnergyMinimizer.minimize(c0, 10.0*u.kilojoule_per_mole/u.nanometer, steps0)
  p1 = c0.getState(getPositions=True).getPositions(); del c0
  # Stage 1: Amber14 reaction-field polish + true trans-omega restraint
  s1 = ff.createSystem(mod.topology, nonbondedMethod=app.CutoffNonPeriodic, nonbondedCutoff=1.2*u.nanometer, constraints=None)
  next(f for f in s1.getForces() if isinstance(f, mm.NonbondedForce)).setReactionFieldDielectric(78.5)
  _add_pos_res(s1, mod.topology, pos0, ss, scale, k_cb=150.0); _add_bb_torsions(s1, mod.topology, k_omega, 1500.0)
  c1 = mm.Context(s1, mm.VerletIntegrator(0.001), cpu, {"Threads": "1"}); c1.setPositions(p1)
  mm.LocalEnergyMinimizer.minimize(c1, 10.0*u.kilojoule_per_mole/u.nanometer, steps1)
  pf = c1.getState(getPositions=True, getEnergy=True).getPositions(); del c1
  mod.positions = pf
  mod.delete([a for a in mod.topology.atoms() if a.element.symbol == "H"])
  with open(out_pdb, "w") as out: app.PDBFile.writeFile(mod.topology, mod.positions, out, keepIds=True)
```

For `L > 550`, checkpoint Stage 0 `p1` (`.npy`, nm) across separate calls if approaching 90 s. If `check_pdb` reports `ov > 8`, `om > 0`, `ang > 0`, or `D > 0`, re-run `refine_pdb` with `scale=0.4, k_omega=400.0, steps1=450` (skip Stage 0 on the retry if `ov <= 25`; if `D > 0` persists, inspect pre-refine `CA-CA >= 3.6 A` and re-run `assemble_linkers` with another seed). Keep `HID/HIE/HIP -> HIS`, `CYX -> CYS`, `ASH -> ASP`, `GLH -> GLU` canonicalization when reading/writing.

## 3. Strict `validate.py` (Geometry **AND** Fold-Quality Gates)

```python
import math, os
import numpy as np
from scipy.spatial import cKDTree
from core import dih

def check_pdb(path, seq, pred_H=0.0):
  res = {}; atoms = []
  for ln in open(path):
    if ln.startswith("ATOM  "):
      an = ln[12:16].strip(); rn = int(ln[22:26])
      xyz = np.array([float(ln[30:38]), float(ln[38:46]), float(ln[46:54])])
      assert np.all(np.isfinite(xyz)), "non-finite coord"
      res.setdefault(rn, {})[an] = xyz; atoms.append((rn, an, xyz))
  rns = sorted(res); n = len(seq); assert rns == list(range(1, n+1)), f"res ids {len(rns)} vs {n}"
  brk = om = ang = wrong_ca = pphi = hr = hl = eb = 0
  for i in range(n):
    r = res[i+1]; a = seq[i]
    v1, v2 = r["N"] - r["CA"], r["C"] - r["CA"]
    th = math.degrees(math.acos(np.clip(np.dot(v1, v2)/(np.linalg.norm(v1)*np.linalg.norm(v2)), -1, 1)))
    if not (99.0 <= th <= 123.0): ang += 1
    if a != "G" and dih(r["N"], r["C"], r["CA"], r["CB"]) < 0.0: wrong_ca += 1
    if i > 0:
      rp = res[i]
      if not (1.20 <= np.linalg.norm(rp["C"] - r["N"]) <= 1.46): brk += 1
      if not (3.6 <= np.linalg.norm(rp["CA"] - r["CA"]) <= 4.0): brk += 1
      w = abs(dih(rp["CA"], rp["C"], r["N"], r["CA"]))
      if w < 150.0 and not (a == "P" and w < 30.0): om += 1
    if 0 < i < n-1:
      phi = dih(res[i]["C"], r["N"], r["CA"], r["C"]); psi = dih(r["N"], r["CA"], r["C"], res[i+2]["N"])
      if a != "G" and phi > 0.0: pphi += 1
      ih = -110 <= phi <= -30 and -80 <= psi <= 10; hr += ih
      hl += (a != "G" and 25 <= phi <= 100 and -10 <= psi <= 85)
      eb += ((-180 <= phi <= -50 and (psi >= 80 or psi <= -140)) and not ih)
  coords = np.array([x[2] for x in atoms]); tree = cKDTree(coords); ov_p = 0
  for i, j in tree.query_pairs(2.6):
    ri, ai, _ = atoms[i]; rj, aj, _ = atoms[j]
    if ri == rj: continue
    if abs(ri - rj) == 1 and ai in ("C","O","CA") and aj in ("N","CA","CD"): continue
    if abs(ri - rj) == 1 and aj in ("C","O","CA") and ai in ("N","CA","CD"): continue
    if ai == "SG" and aj == "SG": continue
    d = float(np.linalg.norm(coords[i] - coords[j]))
    if d < 2.2 or not (ai[0] in "NO" and aj[0] in "NO"): ov_p += 1
  ov = 1000.0 * ov_p / len(atoms)
  ca = np.array([res[i+1]["CA"] for i in range(n)])
  O = np.array([res[i+1]["O"] for i in range(n)]); N = np.array([res[i+1]["N"] for i in range(n)])
  dON = np.linalg.norm(O[:,None,:] - N[None,:,:], axis=-1)
  hbH = sum(1 for i in range(n-4) if dON[i, i+4] <= 3.5) / n
  hbB = float(np.sum((dON <= 3.5) & (np.abs(np.arange(n)[:,None] - np.arange(n)[None,:]) >= 5))) / n
  rg0 = 2.2 * (n ** 0.38); rg_r = float(np.sqrt(np.mean(np.sum((ca - ca.mean(0))**2, 1)))) / rg0
  w = min(80, n); w0 = 2.2 * (w ** 0.38)
  w80 = float(np.median([np.sqrt(np.mean(np.sum((ca[i:i+w]-ca[i:i+w].mean(0))**2,1)))/w0 for i in range(0, max(1,n-w+1), 20)]))
  dc = np.linalg.norm(ca[:,None,:] - ca[None,:,:], axis=-1)
  i12, j12 = np.triu_indices(n, 12); lr12 = float(np.sum(dc[i12, j12] <= 8.0)) / n
  i24, j24 = np.triu_indices(n, 24); lrc24 = float(np.sum(dc[i24, j24] <= 8.0)) / n
  ng = max(1, sum(1 for a in seq[1:-1] if a != "G"))
  H_R, H_L, E_F, pphi_f = hr/(n-2), hl/ng, eb/(n-2), pphi/ng
  sz = os.path.getsize(path)
  g_ok = (brk==0 and wrong_ca==0 and om==0 and ang==0 and ov<=10.0 and pphi_f<=0.12 and H_L<=0.08 and sz<=2_000_000)
  w_lim = 1.55 if n <= 400 else 1.65
  f_ok = (0.80 <= rg_r <= 2.8 and w80 <= w_lim and lr12 >= 0.55 and (pred_H < 0.15 or H_R >= 0.65*pred_H))
  out = dict(PASS=g_ok and f_ok, g_ok=g_ok, f_ok=f_ok, brk=brk, D=wrong_ca, om=om, ang=ang,
             ov=round(ov,2), pphi=round(pphi_f,3), H_R=round(H_R,2), H_L=round(H_L,3), E=round(E_F,2),
             hbH=round(hbH,2), hbB=round(hbB,2), rg_r=round(rg_r,2), w80=round(w80,2),
             lr12=round(lr12,2), lrc24=round(lrc24,2), mrc=round(lr12-lrc24,2), bytes=sz)
  print("PASS" if out["PASS"] else "FAIL", out)
  return out
```
