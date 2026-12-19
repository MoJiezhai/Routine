"""Immutable, frame-local draw data with no references to simulation entities."""

from typing import NamedTuple
from types import MappingProxyType


class Item(NamedTuple):
    id: int
    pos: tuple
    radius: float
    kind: str
    hp: float = 0
    owner: int = 0
    h: float = 0
    eff: float = 0
    end: float = 0
    target: int = 0
    until: float = 0
    born: float = 0
    hub: bool = False
    duration: float = 0
    gear: str = ""
    generation: int = 0


class Scene(NamedTuple):
    time: float
    center: tuple
    radius: float
    c: object
    stage: int
    nodes: object
    ruins: object
    enemies: object
    edges: tuple
    committed: object
    geometry: object = None
    field_state: object = None
    pte: object = None
    explored: frozenset = frozenset()
    edge_values: object = None
    read_auras:tuple=()
    routes:object=None


def capture(w):
    from ..content import T
    from math import dist
    auras=[]
    if getattr(w,"modern",False):
        for reader in w.nodes.values():
            if reader.kind!="read" or not reader.owner:continue
            data=w.data[reader.id]
            if data["until"]<=w.time or not data["selected"] or not data["previous"]:continue
            radius=w.spec("read").attack_range
            targets=tuple(n.id for n in w.nodes.values() if n.kind==data["selected"] and dist(reader.pos,n.pos)<=radius and w.ledger.get(n.id,{}).get("gain",0)>0 and n.eff>0)
            auras.append((reader.id,data["selected"],T.read_gain*data["previous"],data["until"],radius,targets))
    edges = []
    for h in w.hubs:
        last = h
        for i in (*h.chain, *((h.id,) if h.kind == "daily" and h.chain else ())):
            n = w.nodes[i]
            edges.append(
                (
                    last.id,
                    i,
                    last.h if last.hub else last.out,
                    False,
                    5 if len(h.chain) == 1 else 0,
                )
            )
            last = n
    for n in w.nodes.values():
        if getattr(w, "modern", False):
            from ..campaign import targets

            for j in targets(w, n):
                edges.append((n.id, j, w.projections.get(n.id, {}).get(j, 0), True, 10))
        elif n.target in w.nodes:
            edges.append((n.id, n.target, w.committed.get(n.id, (0, 0))[1], True, 10))
    nodes = {
        n.id: Item(
            n.id,
            n.pos,
            n.radius,
            n.kind,
            n.hp,
            n.owner,
            n.h,
            n.eff,
            hub=n.hub,
            gear=w.data[n.id]["gear"] if getattr(w, "modern", False) else "",
        )
        for n in w.nodes.values()
    }
    ruins = {
        n.id: Item(
            n.id, n.pos, n.radius, n.kind, end=n.end, duration=getattr(n, "duration", 0)
        )
        for n in w.ruins.values()
    }
    enemies = {
        e.id: Item(
            e.id,
            e.pos,
            e.radius,
            e.kind,
            e.hp,
            target=e.target,
            until=e.until,
            born=e.born,
            generation=w.foes[e.id]["generation"] if getattr(w, "modern", False) else 0,
        )
        for e in w.enemies.values()
    }
    return Scene(
        w.time,
        w.center,
        w.radius,
        w.c,
        w.stage,
        MappingProxyType(nodes),
        MappingProxyType(ruins),
        MappingProxyType(enemies),
        tuple(edges),
        MappingProxyType(dict(w.committed)),
        getattr(w, "geometry", None),
        getattr(w, "field_state", None),
        w.pte,
        frozenset(getattr(w, "explored", ())),
        MappingProxyType(dict(getattr(w, "edge_values", {}))),
        tuple(auras),
        getattr(w,"routes",None),
    )
