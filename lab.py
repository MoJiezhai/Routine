"""Headless QA and diagnostic replay. Run with --help for options."""

import argparse, csv, platform, os, time, json
from pathlib import Path
from routine.world import World, Ruin, ordered, dist
from routine.session import replay, digest
from routine.config import load, fingerprint

SCENARIOS = (
    "starter",
    "double",
    "project",
    "feedback",
    "multi",
    "eat",
    "no_daily",
    "free",
)


def setup(seed, name, cfg):
    w = World(seed, cfg=cfg)

    def add(k, p, anchor=0):
        assert w.command("place", k, p) == "OK"
        i = w.serial
        if anchor:
            assert w.command("insert", anchor, i) == "OK"
        return i

    if name == "starter":
        for i, (k, p) in enumerate(
            zip(("eat", "sleep", "exercise"), [(-1, 1), (0, 2), (1, 1)])
        ):
            add(k, p, i + 1)
    elif name == "double":
        i = add("imagination", (2, 0))
        w.command("close", i, i)
        add("eat", (1, 1), 1)
        add("exercise", (1, -1), i)
    elif name in ("feedback", "multi", "project"):
        h = add("imagination", (2, 0)) if name == "project" else 1
        for i in range(3 if name == "multi" else 1):
            j = add("plan", (i - 1, 1), 1)
            w.command("project", j, h)
        if h != 1:
            add("exercise", (2, 1), h)
    elif name == "eat":
        for i in range(4):
            add("eat", (i - 2, 1), 1)
    elif name == "no_daily":
        w.command("destroy", 1)
    else:
        for i in range(-3, 4):
            for j in range(-3, 4):
                if (
                    0 < i * i + j * j <= 10
                    and w.placement("imagination", (i, j)) == "OK"
                ):
                    add("imagination", (i, j))
    return w


def simulate(args, cfg):
    (args.out / "rules.json").write_text(
        json.dumps(
            dict(
                version=cfg.self_state.version,
                config=fingerprint(cfg),
                seed=args.seed,
                seconds=args.seconds,
            )
        )
    )
    with open(args.out / "series.csv", "w", newline="") as f, open(
        args.out / "runs.csv", "w", newline=""
    ) as g:
        series = csv.writer(f)
        summary = csv.writer(g)
        series.writerow(
            "scenario seed t energy san daily total_nodes enemies real fake maxH injury dps kills broken load free vit str mood radius active passive direct broken_injury untargeted eligible".split()
        )
        summary.writerow(
            "scenario seed seconds failed injury kills breaks first_no_income_below_eat_cost recovered_at".split()
        )
        for name in args.scenario or SCENARIOS:
            for seed in range(args.seed, args.seed + args.seeds):
                w = setup(seed, name, cfg)
                lock = recovered = None
                stamp = 1
                while w.time < args.seconds and w.ended is None:
                    w.step()
                    if w.energy < cfg.action.eat.cost and not w.income and lock is None:
                        lock = w.time
                    if lock and not recovered and w.income:
                        recovered = w.time
                    if w.time >= stamp:
                        hs = w.hubs
                        series.writerow(
                            [
                                name,
                                seed,
                                w.time,
                                w.energy,
                                w.san,
                                sum(h.kind == "daily" for h in hs),
                                len(w.nodes),
                                len(w.enemies),
                                sum(h.real for h in hs),
                                sum(h.fake for h in hs),
                                max((h.h for h in hs), default=0),
                                w.injury,
                                sum(
                                    e[4]
                                    for e in w.events
                                    if e[1] == "hit" and e[0] > w.time - 1
                                ),
                                w.kills,
                                w.breaks,
                                w.state.load,
                                w.state.free,
                                w.state.vit,
                                w.state.strength,
                                w.state.mood,
                                w.radius,
                                w.income,
                                w.passive,
                                w.direct,
                                w.broken_injury,
                                w.untargeted,
                                sum(map(w.eligible, w.nodes.values())),
                            ]
                        )
                        stamp += 1
                summary.writerow(
                    [
                        name,
                        seed,
                        w.time,
                        bool(w.ended),
                        w.injury,
                        w.kills,
                        w.breaks,
                        lock,
                        recovered,
                    ]
                )


def bench(args, cfg):
    rows = []
    for n, m in [(n, m) for n in (50, 100, 500) for m in (50, 100, 500)] + [
        (100, 0),
        (0, 100),
    ]:
        w = World(args.seed, "sandbox", cfg)
        for i in range(n):
            a = w.create("exercise" if m else "plan", (i % 20, i // 20))
            h = w.nodes[1]
            if not m:
                h = w.create("daily", (i, 0))
                w.daily(h, 0)
                h.real = h.base = 1
                a.target = h.id - 2 if i else 2 * n + 1
            h.chain.append(a.id)
            a.owner = h.id
        if not m:
            w.committed = {
                a.id: (a.target, 25.0) for a in w.nodes.values() if a.kind == "plan"
            }
        for tower in w.nodes.values():
            tower.hp = 1e9
        for i in range(m):
            w.spawn(0).hp = 1e9
            if not n:
                idx = w.uid()
                w.ruins[idx] = Ruin(idx, (i, 0), 0.35, 1, 1000)
        samples = []
        for i in range(220):
            if n == 0:
                w.nodes[1].pos = (i * 0.1, 0)
            t = time.perf_counter()
            w.step()
            samples.append((time.perf_counter() - t) * 1000)
        samples.sort()
        rows.append(
            dict(
                setup=(
                    "chain"
                    if n and m
                    else "100 plan ring" if n else "100 broken moving center"
                ),
                actions=n,
                enemies=m,
                **{
                    "p" + str(p): round(samples[int(len(samples) * p / 100)], 4)
                    for p in [50, 95, 99]
                }
            )
        )
    report = dict(
        cpu=platform.processor(),
        python=platform.python_version(),
        seed=args.seed,
        units="ms per simulation step, no rendering",
        samples=220,
        results=rows,
    )
    (args.out / "performance.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=123)
    p.add_argument("--seeds", type=int, default=3)
    p.add_argument("--scenario", choices=SCENARIOS, action="append")
    p.add_argument("--seconds", type=float, default=120)
    p.add_argument("--replay", type=Path)
    p.add_argument("--config", type=Path)
    p.add_argument("--out", type=Path, default=Path("reports/v02"))
    p.add_argument("--bench", action="store_true")
    args = p.parse_args()
    cfg = load(args.config) if args.config else load()
    args.out.mkdir(exist_ok=True, parents=True)
    if args.replay:
        print(digest(replay(args.replay, cfg)))
    elif args.bench:
        bench(args, cfg)
    else:
        simulate(args, cfg)
