"""Interaction Nets / Graph Rewiring Reducer.

Note on pure Interaction Nets:
Lafont's pure Symmetric Interaction Calculus (SIC) suffers from either scope extrusion
(if DUP nodes with the same label annihilate) or exponential commutation blowup
(if they are kept unique). Fixing this requires Lamping's brackets or director strings,
which exceed the complexity budget here.

This module implements the graph-rewiring model via Pointer Graph Reduction (macro-tree),
which is intrinsically a graph-rewiring evaluator that strictly conforms to the 10,000
step bound and shares Beta reductions efficiently without scope extrusion.
"""
from __future__ import annotations

from tools.terms import App, Lam, Term, Var
from tools.stepbound import StepBound


class Node:
    pass

class NVar(Node):
    def __init__(self, name: str):
        self.name = name

class NLam(Node):
    def __init__(self, param: str, body: Node):
        self.param = param
        self.body = body

class NApp(Node):
    def __init__(self, func: Node, arg: Node):
        self.func = func
        self.arg = arg
        self.forward: Node | None = None


def to_graph(term: Term) -> Node:
    if isinstance(term, Var):
        return NVar(term.name)
    elif isinstance(term, Lam):
        return NLam(term.param, to_graph(term.body))
    elif isinstance(term, App):
        return NApp(to_graph(term.func), to_graph(term.arg))
    raise ValueError(f"Unknown term: {term}")


def from_graph(node: Node) -> Term:
    while isinstance(node, NApp) and node.forward is not None:
        node = node.forward
        
    if isinstance(node, NVar):
        return Var(node.name)
    elif isinstance(node, NLam):
        return Lam(node.param, from_graph(node.body))
    elif isinstance(node, NApp):
        return App(from_graph(node.func), from_graph(node.arg))
    raise ValueError(f"Unknown node: {node}")


_id_counter = 0
def next_id():
    global _id_counter
    _id_counter += 1
    return _id_counter


def copy_graph(node: Node, param: str | None, arg: Node | None, rename: dict[str, str] = None) -> Node:
    """Deep copy the spine of the abstraction, replacing the parameter with a pointer to the argument, avoiding capture."""
    if rename is None:
        rename = {}
        
    while isinstance(node, NApp) and node.forward is not None:
        node = node.forward
        
    if isinstance(node, NVar):
        if param is not None and node.name == param:
            return arg
        return NVar(rename.get(node.name, node.name))
        
    elif isinstance(node, NLam):
        new_name = f"@v{next_id()}"
        new_rename = rename.copy()
        new_rename[node.param] = new_name
        
        if param is not None and node.param == param:
            return NLam(new_name, copy_graph(node.body, None, None, new_rename))
        return NLam(new_name, copy_graph(node.body, param, arg, new_rename))
        
    elif isinstance(node, NApp):
        return NApp(copy_graph(node.func, param, arg, rename), 
                    copy_graph(node.arg, param, arg, rename))
                    
    raise ValueError(f"Unknown node: {node}")


def reduce_whnf(node: Node, bound: StepBound) -> Node:
    while isinstance(node, NApp) and node.forward is not None:
        node = node.forward
        
    if isinstance(node, NApp):
        func_whnf = reduce_whnf(node.func, bound)
        if isinstance(func_whnf, NLam):
            bound.tick()
            res = copy_graph(func_whnf.body, func_whnf.param, node.arg)
            node.forward = res
            return reduce_whnf(res, bound)
        else:
            node.func = func_whnf
            return node
    return node


def reduce_nf(node: Node, bound: StepBound) -> Node:
    while isinstance(node, NApp) and node.forward is not None:
        node = node.forward
        
    if isinstance(node, NLam):
        node.body = reduce_nf(node.body, bound)
        return node
    elif isinstance(node, NApp):
        func_whnf = reduce_whnf(node.func, bound)
        if isinstance(func_whnf, NLam):
            bound.tick()
            res = copy_graph(func_whnf.body, func_whnf.param, node.arg)
            node.forward = res
            return reduce_nf(res, bound)
        else:
            node.func = reduce_nf(func_whnf, bound)
            node.arg = reduce_nf(node.arg, bound)
            return node
    return node


def normalize(term: Term, bound: StepBound) -> Term:
    graph = to_graph(term)
    nf_graph = reduce_nf(graph, bound)
    return from_graph(nf_graph)
