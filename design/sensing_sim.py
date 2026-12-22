"""Can a box tell "blade A is on lame B" with no wire between the fencers?

Each fencer is four conductors: body, lame, weapon (blade + guard), box ground.
Everything is linked by stray capacitance and sweat resistance. For random
values of those links we solve the AC circuit in every situation, then test
whether the measurable signals separate real hits from everything else.

Run: uv run --no-project --with numpy --with scikit-learn python sensing_sim.py lame 800
All stray values are estimates, to be replaced by measurements in Thailand.
"""

import sys

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

BA, LA, WA, GA, BB, LB, WB, GB = range(8)
SWEAT = {  # resistance ranges in ohm: lame-body, weapon-hand, blade-to-leg cloth
    "dry": ((1e6, 1e8), (1e6, 1e8), (1e6, 1e8)),
    "damp": ((1e4, 1e6), (3e4, 1e6), (3e4, 1e6)),
    "soaked": ((3e2, 1e4), (1e3, 3e4), (1e3, 3e4)),
}
HITS = ["hit", "hit+parry", "double hit"]
OTHERS = [
    "idle",
    "near miss",
    "parry",
    "own lame A",
    "own lame B",
    "off-target leg",
    "lame-lame",
    "blade on metal floor",
    "B hits A",
]


NOISE = {"mV": 2.0, "deg": 0.5}  # receiver noise and phase error per reading


def logu(rng, lo, hi, n):
    return np.exp(rng.uniform(np.log(lo), np.log(hi), n))


def draw(rng, n, sweat):
    r_lame, r_glove, r_leg = SWEAT[sweat]
    p = {}
    for s in "AB":
        p["Ce" + s] = logu(rng, 60e-12, 300e-12, n)  # body-earth (papers: 100-150 pF)
        p["Clb" + s] = logu(rng, 500e-12, 3e-9, n)  # lame-body through jacket
        p["Rlb" + s] = logu(rng, *r_lame, n)
        p["Cwb" + s] = logu(rng, 30e-12, 150e-12, n)  # weapon-hand through glove
        p["Rwb" + s] = logu(rng, *r_glove, n)
        p["Cwe" + s] = logu(rng, 4e-12, 15e-12, n)  # weapon-surroundings
        p["Cge" + s] = logu(rng, 1e-12, 6e-12, n)  # box-surroundings
        p["Cpad" + s] = logu(rng, 20e-12, 100e-12, n)  # box pad-body
        p["Cgl" + s] = logu(rng, 10e-12, 50e-12, n)  # box-lame stray
        p["Ccord" + s] = logu(
            rng, 50e-12, 200e-12, n
        )  # body cord, weapon wires-lame wire
    p["Cbb"] = logu(rng, 2e-12, 20e-12, n)  # body-body
    p["Rhit"] = logu(rng, 1, 200, n)  # blade on lame
    p["Rblade"] = logu(rng, 0.1, 20, n)
    p["Cnear"] = logu(rng, 2e-12, 20e-12, n)
    p["Rleg"] = logu(rng, *r_leg, n)
    p["Cleg"] = logu(rng, 5e-12, 40e-12, n)
    return p


def solve(p, state, arch, f, tx, Rs):
    """Node voltages with only fencer tx transmitting at frequency f."""
    n = len(p["Cbb"])
    w = 2j * np.pi * f
    Y = np.zeros((n, 8, 8), complex)
    I = np.zeros((n, 8, 1), complex)

    def link(a, b, y):  # b = None is earth
        Y[:, a, a] += y
        if b is not None:
            Y[:, b, b] += y
            Y[:, a, b] -= y
            Y[:, b, a] -= y

    for s, (B, L, W, G) in {"A": (BA, LA, WA, GA), "B": (BB, LB, WB, GB)}.items():
        link(B, None, w * p["Ce" + s])
        link(L, B, w * p["Clb" + s] + 1 / p["Rlb" + s])
        link(W, B, w * p["Cwb" + s] + 1 / p["Rwb" + s])
        link(W, None, w * p["Cwe" + s])
        link(G, None, w * p["Cge" + s])
        link(W, L, w * p["Ccord" + s])
        if arch["ground"] == "lame":
            link(G, L, 1.0)  # box ground wired to own lame
        else:
            link(G, B, w * p["Cpad" + s])
            link(G, L, w * p["Cgl" + s] + 1e-6)  # 1 Mohm input
        driving = s == tx
        rs = Rs if (driving or not arch["quiet"]) else 1e6
        link(W, G, 1 / rs + w * 10e-12)
        if driving:
            I[:, W, 0] += 1 / rs  # 1 V source
            I[:, G, 0] -= 1 / rs
    link(BA, BB, w * p["Cbb"])
    if state == "near miss":
        link(WA, LB, w * p["Cnear"])
    if state in HITS:
        link(WA, LB, 1 / p["Rhit"])
    if state in ("parry", "hit+parry"):
        link(WA, WB, 1 / p["Rblade"])
    if state == "own lame A":
        link(WA, LA, 1 / p["Rhit"])
    if state == "own lame B":
        link(WB, LB, 1 / p["Rhit"])
    if state == "off-target leg":
        link(WA, BB, 1 / p["Rleg"] + w * p["Cleg"])
    if state == "lame-lame":
        link(LA, LB, 1 / p["Rhit"])
    if state == "blade on metal floor":
        link(WA, None, 1 / p["Rhit"])
    if state in ("B hits A", "double hit"):
        link(WB, LA, 1 / p["Rhit"])
    return np.linalg.solve(Y, I)[:, :, 0]


def signals(rng, p, state, arch, f, Rs):
    """What the two boxes can really measure, as (level, phase) channels.

    3.3 V square wave, noise added. A box knows the phase of its own signal, but
    for the opponent's signal only lame relative to weapon.
    """
    amp = 2.1  # fundamental of a 0-3.3 V square wave
    levels, phases = [], []
    for tx, freq in (("A", f), ("B", 1.2 * f)):
        v = solve(p, state, arch, freq, tx, Rs) * amp
        for box, W, L, G in (("A", WA, LA, GA), ("B", WB, LB, GB)):
            ch = [v[:, W] - v[:, G]]
            if arch["ground"] != "lame":
                ch.append(v[:, L] - v[:, G])
            for i, c in enumerate(ch):
                noise = rng.normal(0, NOISE["mV"] / 1e3, (2, len(c)))
                turn = np.exp(1j * np.radians(rng.normal(0, NOISE["deg"], len(c))))
                ch[i] = (
                    c * turn * (1 + rng.normal(0, 0.01, len(c))) + noise[0] + 1j * noise[1]
                )
            levels += ch
            phases += ch if box == tx else [c * np.conj(ch[0]) for c in ch[1:]]
    return levels, phases


def features(rng, p, state, arch, f, Rs, drift):
    # Compare with the moment just before; drift is how much strays moved since.
    moved = {k: v * np.exp(rng.normal(0, drift, len(v))) for k, v in p.items()}
    now, now_ph = signals(rng, moved, state, arch, f, Rs)
    idle, idle_ph = signals(rng, p, "idle", arch, f, Rs)

    def db(x):
        return 20 * np.log10(np.abs(x) + 1e-3)

    cols = [db(x) for x in now] + [db(x) - db(y) for x, y in zip(now, idle)]
    for x, y in zip(now_ph, idle_ph):
        a = np.angle(x)
        cols += [np.cos(a), np.sin(a), np.angle(x * np.conj(y))]
    return np.column_stack(cols)


def dataset(arch, f, Rs, n, seed, drift, scale):
    X, y, s, c = [], [], [], []
    rng = np.random.default_rng(seed)
    for cond in SWEAT:
        p = draw(rng, n, cond)
        for key, factor in scale.items():
            for name in (key, key + "A", key + "B"):
                if name in p:
                    p[name] = p[name] * factor
        for st in HITS + OTHERS:
            X.append(features(rng, p, st, arch, f, Rs, drift))
            y += [st in HITS] * n
            s += [st] * n
            c += [cond] * n
    return np.vstack(X), np.array(y), np.array(s), np.array(c)


def evaluate(arch, f, drift=0.03, scale={}):
    """Learn the best rule on one random set, count its errors on a fresh one."""
    Rs = max(1 / (2 * np.pi * f * 100e-12), 100)
    X, y, _, _ = dataset(arch, f, Rs, 4000, 1, drift, scale)
    model = HistGradientBoostingClassifier(max_iter=300, class_weight="balanced")
    model.fit(X, y)
    X, y, s, c = dataset(arch, f, Rs, 2000, 101, drift, scale)
    wrong = model.predict(X) != y
    return {
        (cond, st): 100 * np.mean(wrong[(s == st) & (c == cond)])
        for cond in SWEAT
        for st in HITS + OTHERS
    }


ARCHS = {
    "pad": dict(ground="pad", quiet=False),
    "pad-turns": dict(ground="pad", quiet=True),
    "lame": dict(ground="lame", quiet=False),
    "lame-turns": dict(ground="lame", quiet=True),
}

if __name__ == "__main__":
    # sensing_sim.py [method] [kHz] [drift] [mV=noise] [deg=noise] [stray=factor ...]
    args = sys.argv[1:]
    scale = {k: float(v) for k, v in (a.split("=") for a in args if "=" in a)}
    args = [a for a in args if "=" not in a] + ["pad", "1000", "0.03"][len(args) - len(scale):]
    method, khz, drift = args[0], float(args[1]), float(args[2])
    NOISE.update({k: scale.pop(k) for k in list(scale) if k in NOISE})
    r = evaluate(ARCHS[method], khz * 1e3, drift, scale)
    print(f"\n{method}, {khz:.0f} kHz, drift {drift}, {NOISE}, {scale or 'normal strays'}: error %")
    print(f"{'':22s}" + "".join(f"{c:>9s}" for c in SWEAT))
    for st in HITS + OTHERS:
        print(f"{st:22s}" + "".join(f"{r[c, st]:9.1f}" for c in SWEAT))
