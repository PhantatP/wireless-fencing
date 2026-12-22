"""Static strength simulation (linear finite elements, 10-node tetrahedra).

Run:  python check_strength.py <output folder> <lid|base> [mesh size mm]
Reads assembled/lid.step and assembled/base.step.
Material: printed PETG, E = 1700 MPa. Limits: 40 MPa along the layers,
20 MPa taken as the safe value across them. These are typical figures, not
measurements of your filament.
"""

import sys
import time
from pathlib import Path

import gmsh
import numpy as np
from pypardiso import spsolve
from skfem import Basis, ElementTetP2, ElementVector, FacetBasis, LinearForm, MeshTet, asm, condense
from skfem.helpers import ddot, sym_grad, eye, trace
from skfem.models.elasticity import lame_parameters, linear_elasticity

import case as c

E, NU = 1700.0, 0.38


def mesh_of(step, size):
    t0 = time.time()
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.option.setNumber("General.NumThreads", 2)
    gmsh.model.occ.importShapes(str(step))
    gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", size)
    gmsh.option.setNumber("Mesh.MeshSizeMin", 0.5)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 6)
    gmsh.model.mesh.generate(3)
    tags, xyz, _ = gmsh.model.mesh.getNodes()
    _, _, conn = gmsh.model.mesh.getElements(3)
    gmsh.finalize()
    idx = np.zeros(int(tags.max()) + 1, int)
    idx[tags.astype(int)] = np.arange(len(tags))
    t = idx[conn[0].astype(int)].reshape(-1, 4)
    used, t = np.unique(t, return_inverse=True)
    print(f"  mesh {time.time() - t0:.0f} s")
    return MeshTet(xyz.reshape(-1, 3)[used].T, t.reshape(-1, 4).T)


def solve(m, cases):
    """cases: list of (name, facet test, total force vector, fixed dof function)"""
    lam, mu = lame_parameters(E, NU)
    # order 2 is exact here: strains are linear inside each element
    basis = Basis(m, ElementVector(ElementTetP2()), intorder=2)
    t0 = time.time()
    K = asm(linear_elasticity(lam, mu), basis)
    print(f"  assembly {time.time() - t0:.0f} s, {K.shape[0]} unknowns")
    for name, facets, force, fixed in cases:
        fb = FacetBasis(m, basis.elem, facets=facets)
        area = asm(LinearForm(lambda v, w: v[2]), fb).sum()
        q = np.asarray(force, float) / area
        f = asm(LinearForm(lambda v, w: q[0] * v[0] + q[1] * v[1] + q[2] * v[2]), fb)
        D = fixed(basis)
        A, b, x, I = condense(K, f, D=D)
        t0 = time.time()
        x[I] = spsolve(A.tocsr(), b)
        print(f"  solve {time.time() - t0:.0f} s")
        du = sym_grad(basis.interpolate(x))
        s = 2 * mu * du + lam * eye(trace(du), 3)
        dev = s - eye(trace(s) / 3, 3)
        vm = np.sqrt(1.5 * ddot(dev, dev)).mean(axis=1)
        vol = basis.dx.sum(axis=1)
        order = np.argsort(vm)[::-1]
        # ignore the top 0.1 % of volume: point peaks at sharp edges
        k = order[np.searchsorted(np.cumsum(vol[order]), 0.001 * vol.sum())]
        mid = m.p[:, m.t].mean(axis=1)[:, k]
        u = x[basis.nodal_dofs]
        yield name, x, basis, u, vm[k], abs(s[2, 2].mean(axis=1))[k], mid


def lid(size):
    m = mesh_of(OUT / "lid.step", size)
    print(f"lid: {m.nelements} elements, size {size} mm")
    top = m.facets_satisfying(lambda x: abs(x[2] - c.RIM - c.LID) < 1e-3, boundaries_only=True)

    def rim(basis):
        X = basis.doflocs
        # rests on the inner edge of the base walls only, free to lift elsewhere
        d = np.minimum.reduce([X[0], c.W - X[0], X[1], c.L - X[1]])
        on = (abs(X[2] - c.RIM) < 1e-3) & (d < 0.05) & (d > -0.8)
        on &= ~((X[0] < 1) & (abs(X[1] - c.USB_Y) < 4.9))  # no wall at the openings
        on &= ~((X[1] > c.L - 1) & (abs(X[0] - c.SW_X) < 2.8))
        dofs = np.nonzero(on)[0]
        z = np.intersect1d(dofs, np.concatenate([basis.nodal_dofs[2], basis.edge_dofs[2]]))
        n0 = np.argmin(np.linalg.norm(m.p.T - [-2, 30, c.RIM], axis=1))
        n1 = np.argmin(np.linalg.norm(m.p.T - [c.W + 2, 30, c.RIM], axis=1))
        return np.unique(np.concatenate([z, basis.nodal_dofs[:2, n0], basis.nodal_dofs[1:2, n1]]))

    load = 500.0
    for name, x, b, u, vm, sz, at in solve(m, [("someone falls on the lid, 500 N spread", top, (0, 0, -load), rim)]):
        P = m.p
        near = (abs(P[0] - (c.RP_X + 9)) < 4.5) & (abs(P[1] - (c.RP_Y + c.RP[1] - 3)) < 4) & (abs(P[2] - c.RIM) < 0.01)
        gap = c.RIM - (c.RP_Z + c.RP[2] + c.USB[1])
        usb = -u[2][near].min() if near.any() else -u[2][np.argmin(np.linalg.norm(P.T - [38.7, 45, c.RIM], axis=1))]
        yield name, vm, 40 / vm, -u[2].min(), at, [("lid stays clear of the sensing board", usb < gap, f"moves {usb:.2f}, gap {gap:.2f} mm")]


def base(size):
    m = mesh_of(OUT / "base.step", size)
    print(f"base: {m.nelements} elements, size {size} mm")

    def nuts(x):
        r = np.min([np.hypot(x[0] - px, x[2] - c.SOCKET_Z) for px in c.PIN_X], axis=0)
        return (abs(x[1]) < 1e-3) & (r < 5.6)

    f = m.facets_satisfying(nuts, boundaries_only=True)

    def strap(basis):
        X = basis.doflocs
        out = np.maximum(-c.WALL - X[0], X[0] - c.W - c.WALL)
        y0 = sum(c.EAR_Y) / 2
        on = (abs(out - 1.5 - c.STRAP_SLOT[0]) < 0.02) & (abs(X[1] - y0) < 12.5) & (X[2] <= c.EAR_T + 0.01)
        return np.nonzero(on)[0]

    for name, x, b, u, vm, sz, at in solve(m, [
        ("cord yanked straight out, 100 N", f, (0, -100, 0), strap),
        ("cord yanked away from the back, 60 N", f, (0, 0, 60), strap),
    ]):
        yield name, vm, 20 / vm, np.linalg.norm(u, axis=0).max(), at, []


if __name__ == "__main__":
    OUT = Path(sys.argv[1]) / "assembled"
    which = sys.argv[2]
    size = float(sys.argv[3]) if len(sys.argv) > 3 else 1.6
    ok = True
    for name, vm, sf, umax, at, extra in {"lid": lid, "base": base}[which](size):
        good = sf >= 1.5
        ok &= good
        print(f"{'PASS' if good else 'FAIL'} {name}: stress {vm:.1f} MPa, safety factor {sf:.1f}, "
              f"moves {umax:.2f} mm, worst at x={at[0]:.0f} y={at[1]:.0f} z={at[2]:.0f}")
        for n, g, info in extra:
            ok &= bool(g)
            print(f"{'PASS' if g else 'FAIL'} {n} ({info})")
    sys.exit(not ok)
