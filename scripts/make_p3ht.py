#!/usr/bin/env python3
"""Build the P3HT model the hero shows and calculate its powder pattern; write p3ht.json.

The chain is regioregular (head to tail) with planar, alternating rings and stretched hexyl
chains, relaxed with the MMFF94 force field. For the pattern, eight-ring chains are packed
into a small crystallite with the spacings of the common crystal form: lamellae 16.0 angstrom
apart, and pi-stacked chains 3.9 angstrom apart. The rings are tilted about the chain, and the
tilt and the shifts along the chain are the ones that keep neighbouring chains furthest apart.
The intensity is the Debye sum over every pair of C and S atoms, so peak positions and widths
follow from the packing. It is a model, not a refined structure: heights are approximate.

Usage: make_p3ht.py OUTPUT_JSON   (needs RDKit and NumPy; run by hand, never in CI)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem
from rdkit.Chem import rdMolTransforms as geometry

LAMELLA, STACK = 16.0, 3.9  # angstrom
LAMELLAE, STACKED, RINGS = 8, 18, 8
SHOWN_RINGS = 7
WAVELENGTH = 1.5406
B_FACTOR = 5.0  # angstrom^2, thermal motion and static disorder together
# Cromer-Mann coefficients: a1..a4, b1..b4, c.
FORM = {
    "C": ((2.3100, 1.0200, 1.5886, 0.8650), (20.8439, 10.2075, 0.5687, 51.6512), 0.2156),
    "S": ((6.9053, 5.2034, 1.4379, 1.5863), (1.4679, 22.2151, 0.2536, 56.1720), 0.8669),
}


def smiles(rings):
    after = f"(-{smiles(rings - 1)})" if rings > 1 else ""
    return f"c{rings}sc{after}cc{rings}CCCCCC"


def chain(rings):
    """Return (symbols, xyz, bonds) without H: x along the chain, y along the side chains, z normal to the rings."""
    mol = Chem.AddHs(Chem.MolFromSmiles(smiles(rings)))
    if AllChem.EmbedMolecule(mol, randomSeed=11, useRandomCoords=True) != 0:
        raise SystemExit("RDKit could not embed the chain.")
    conf = mol.GetConformer()
    fixed = [(m, 180.0) for m in mol.GetSubstructMatches(Chem.MolFromSmarts("s:c-c:s"))]
    fixed += [(m, 180.0) for m in mol.GetSubstructMatches(Chem.MolFromSmarts("[c;$(cs)]:[c;$(c[CH2])]-[CH2]-[CH2]")) if mol.GetAtomWithIdx(m[0]).GetDegree() == 3 or m[0] == 0]
    fixed += [(m, 180.0) for m in mol.GetSubstructMatches(Chem.MolFromSmarts("[c,C]-[CH2]-[CH2]-[CH2,CH3]"))]
    for m, angle in fixed:
        geometry.SetDihedralDeg(conf, *m, angle)
    props = AllChem.MMFFGetMoleculeProperties(mol)
    field = AllChem.MMFFGetMoleculeForceField(mol, props)
    for m, angle in fixed:
        field.MMFFAddTorsionConstraint(*m, False, angle, angle, 200.0)
    for _ in range(20):
        if field.Minimize(maxIts=2000) == 0:
            break
    heavy = [a.GetIdx() for a in mol.GetAtoms() if a.GetSymbol() != "H"]
    index = {old: new for new, old in enumerate(heavy)}
    xyz = conf.GetPositions()[heavy]
    symbols = [mol.GetAtomWithIdx(i).GetSymbol() for i in heavy]
    bonds = [(index[b.GetBeginAtomIdx()], index[b.GetEndAtomIdx()]) for b in mol.GetBonds() if b.GetBeginAtomIdx() in index and b.GetEndAtomIdx() in index]
    sulfur = np.array([p for p, s in zip(xyz, symbols) if s == "S"])
    along = (sulfur[2:] - sulfur[:-2]).mean(axis=0)
    repeat = np.linalg.norm(along)
    x = along / repeat
    normal = np.linalg.svd(xyz - xyz.mean(axis=0))[2][2]
    normal -= normal @ x * x
    z = normal / np.linalg.norm(normal)
    xyz = (xyz - sulfur.mean(axis=0)) @ np.array([x, np.cross(z, x), z]).T
    return symbols, xyz, bonds, repeat


def tilted(xyz, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return xyz @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]])


def closest_contact(xyz, offsets):
    return min(np.sqrt((((xyz[:, None] - xyz[None] - np.array(o)) ** 2).sum(-1)).min()) for o in offsets)


def packing(xyz, repeat):
    """Return (contact, tilt, stack shift, lamella shift) with the widest closest contact."""
    best = (0,)
    for degrees in range(0, 41, 4):
        turned = tilted(xyz, degrees)
        stacks = [(closest_contact(turned, [(u, 0, STACK), (-u, 0, STACK)]), u) for u in np.arange(0, 1, 0.1) * repeat]
        for near, u in sorted(stacks, reverse=True)[:3]:
            if near <= best[0]:
                continue
            for v in np.arange(0, 1, 0.1) * repeat:
                # Chains alternate between 0 and u up a stack, so a lamella meets both steps.
                sides = [(v + w, LAMELLA, k * STACK) for k in (-2, -1, 0, 1, 2) for w in ((0,) if k % 2 == 0 else (u, -u))]
                contact = min(near, closest_contact(turned, sides))
                if contact > best[0]:
                    best = (contact, degrees, u, v)
    return best


def crystallite():
    symbols, xyz, _, repeat = chain(RINGS)
    xyz = xyz - xyz.mean(axis=0)
    contact, degrees, u, v = packing(xyz, repeat)
    print(f"tilt {degrees} deg, shifts {u:.2f} A in the stack and {v:.2f} A between lamellae, closest contact {contact:.2f} A")
    turned = tilted(xyz, degrees)
    copies = [turned + [(k % 2) * u + (i % 2) * v, i * LAMELLA, k * STACK] for i in range(LAMELLAE) for k in range(STACKED)]
    return np.array(symbols * len(copies)), np.concatenate(copies), len(symbols)


def pattern(symbols, xyz, two_theta):
    """Debye sum over a histogram of pair distances."""
    width, kinds = 0.01, ("C", "S")
    bins = int(np.linalg.norm(np.ptp(xyz, axis=0)) / width) + 2
    r = (np.arange(bins) + 0.5) * width
    s = np.sin(np.radians(two_theta / 2)) / WAVELENGTH  # sin(theta) / lambda
    q = 4 * math.pi * s
    form = {k: sum(a * np.exp(-b * s * s) for a, b in zip(*FORM[k][:2])) + FORM[k][2] for k in kinds}
    total = sum((symbols == k).sum() * form[k] ** 2 for k in kinds)
    groups = {k: xyz[symbols == k].astype(np.float32) for k in kinds}
    sinc = np.sinc(np.outer(q, r) / math.pi)
    for a, b in (("C", "C"), ("S", "S"), ("C", "S")):
        histogram = np.zeros(bins)
        for start in range(0, len(groups[a]), 400):
            block = groups[a][start : start + 400]
            d2 = (block**2).sum(1)[:, None] + (groups[b] ** 2).sum(1)[None] - 2 * block @ groups[b].T
            histogram += np.bincount((np.sqrt(np.maximum(d2, 0)) / width).astype(int).ravel(), minlength=bins)[:bins]
        if a == b:
            histogram[0] = 0  # an atom with itself is already in total
        total = total + (1 if a == b else 2) * form[a] * form[b] * (sinc @ histogram)
    theta = np.radians(two_theta / 2)
    lorentz = (1 + np.cos(2 * theta) ** 2) / (np.sin(theta) ** 2 * np.cos(theta))
    return total * np.exp(-2 * B_FACTOR * s * s) * lorentz


def main(path):
    symbols, xyz, per_chain = crystallite()
    first = xyz[:per_chain]
    others = xyz[per_chain:]
    closest = min(np.sqrt(((others - p) ** 2).sum(1)).min() for p in first)
    two_theta = np.arange(4.0, 52.01, 0.08)
    intensity = pattern(symbols, xyz, two_theta)
    shown = chain(SHOWN_RINGS)
    top = intensity[(two_theta > 4.6) & (two_theta < 7)].max()
    Path(path).write_text(json.dumps({
        "symbols": "".join(shown[0]),
        "xyz": [[round(float(v), 3) for v in p] for p in shown[1]],
        "bonds": shown[2],
        "two_theta": [round(float(two_theta[0]), 2), 0.08],
        "intensity": [round(float(v / top), 5) for v in intensity],
    }) + "\n", encoding="utf-8")
    print(f"{len(xyz)} atoms, repeat {chain(4)[3]:.2f} A, closest contact between chains {closest:.2f} A")
    for i in range(1, len(intensity) - 1):
        if intensity[i] > intensity[i - 1] and intensity[i] >= intensity[i + 1] and intensity[i] / top > 0.004:
            print(f"  peak 2θ={two_theta[i]:.2f}  d={WAVELENGTH / 2 / math.sin(math.radians(two_theta[i] / 2)):.2f} A  I={intensity[i] / top:.3f}")


if __name__ == "__main__":
    main(sys.argv[1])
