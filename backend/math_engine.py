"""EchoMind AI — Verified Local Math, Matrix, Statistics & Unit Solver (Offline).

Uses Python AST-whitelisted arithmetic, quadratic/linear solvers, NumPy linear algebra,
statistics, common unit conversions, and polynomial calculus — plus optional SymPy when
installed locally. Never uses raw eval() or executes arbitrary user code.
"""

from __future__ import annotations

import ast
import cmath
from fractions import Fraction
import math
import operator
import re
import statistics
from typing import Any

import numpy as np

try:
    import sympy as _sp  # type: ignore

    SYMPY_AVAILABLE = True
except ImportError:
    _sp = None
    SYMPY_AVAILABLE = False


_SAFE_BINOPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_SAFE_UNARYOPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_SAFE_FUNCS: dict[str, Any] = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "log": math.log10,
    "log10": math.log10,
    "log2": math.log2,
    "ln": math.log,
    "exp": math.exp,
    "abs": abs,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
    "factorial": math.factorial,
    "gcd": math.gcd,
    "lcm": math.lcm,
    "comb": math.comb,
    "perm": math.perm,
    "rad": math.radians,
    "deg": math.degrees,
}
_SAFE_CONSTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
}


def get_math_capabilities() -> dict[str, Any]:
    return {
        "astArithmetic": True,
        "linearAndQuadratic": True,
        "numpyMatrices": True,
        "statistics": True,
        "unitConversions": True,
        "polynomialCalculus": True,
        "sympyInstalled": SYMPY_AVAILABLE,
    }


def _fmt_num(val: float | int | complex) -> str:
    if isinstance(val, complex):
        if abs(val.imag) < 1e-10:
            return _fmt_num(val.real)
        r = _fmt_num(val.real)
        im = _fmt_num(abs(val.imag))
        sign = "+" if val.imag >= 0 else "-"
        return f"{r} {sign} {im}i"
    if isinstance(val, bool):
        return str(val)
    if isinstance(val, int):
        return str(val)
    if not math.isfinite(val):
        return str(val)
    if abs(val - round(val)) < 1e-10:
        return str(int(round(val)))
    return f"{val:.6f}".rstrip("0").rstrip(".")


def _safe_eval_node(node: ast.AST) -> float | int:
    if isinstance(node, ast.Expression):
        return _safe_eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.Name):
        key = node.id.lower()
        if key in _SAFE_CONSTS:
            return _SAFE_CONSTS[key]
        raise ValueError(f"Unsupported symbol '{node.id}'")
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARYOPS:
        return _SAFE_UNARYOPS[type(node.op)](_safe_eval_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_BINOPS:
        left = _safe_eval_node(node.left)
        right = _safe_eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponent exceeds safe offline limit.")
        return _SAFE_BINOPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fname = node.func.id.lower()
        if fname not in _SAFE_FUNCS or node.keywords:
            raise ValueError(f"Unsupported function '{fname}'")
        args = [_safe_eval_node(a) for a in node.args]
        if fname == "factorial" and (len(args) != 1 or args[0] < 0 or args[0] > 170):
            raise ValueError("Factorial argument out of safe range (0..170).")
        return _SAFE_FUNCS[fname](*args)
    raise ValueError("Unsupported expression construct.")


def safe_eval_arithmetic(expr: str) -> float | int:
    normalized = (
        (expr or "")
        .strip()
        .replace("^", "**")
        .replace("×", "*")
        .replace("÷", "/")
        .replace("−", "-")
        .replace(",", "")
    )
    # Handle trailing factorial shorthand like 5!
    normalized = re.sub(r"\b(\d+)\s*!", r"factorial(\1)", normalized)
    if not normalized or len(normalized) > 180:
        raise ValueError("Expression length out of bounds.")
    tree = ast.parse(normalized, mode="eval")
    return _safe_eval_node(tree)


def _format_result_payload(
    *,
    domain: str,
    problem: str,
    exact_result: str,
    steps: list[str],
    verified_by: str,
) -> dict[str, Any]:
    step_lines = "\n".join(f"- {s}" for s in steps)
    note = (
        f"VERIFIED LOCAL COMPUTATION ({verified_by}):\n"
        f"Problem: {problem}\n"
        f"Verified Result: {exact_result}\n"
        f"Verified Steps:\n{step_lines}\n"
        "Use this exact verified result in your final answer and explain the steps cleanly. "
        "Do NOT alter, re-guess, or contradict the computed numbers."
    )
    return {
        "handled": True,
        "domain": domain,
        "problem": problem,
        "exactResult": exact_result,
        "steps": steps,
        "verifiedBy": verified_by,
        "promptNote": note,
    }


def _try_percentage(msg: str) -> dict[str, Any] | None:
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*%\s*of\s*(-?\d+(?:,\d{3})*(?:\.\d+)?)",
        msg,
        re.IGNORECASE,
    )
    if not m:
        return None
    pct = float(m.group(1))
    base = float(m.group(2).replace(",", ""))
    val = (pct / 100.0) * base
    return _format_result_payload(
        domain="percentage",
        problem=f"{_fmt_num(pct)}% of {_fmt_num(base)}",
        exact_result=_fmt_num(val),
        steps=[
            f"Convert percentage to decimal: {_fmt_num(pct)} / 100 = {_fmt_num(pct / 100.0)}",
            f"Multiply by {_fmt_num(base)}: {_fmt_num(pct / 100.0)} × {_fmt_num(base)} = {_fmt_num(val)}",
        ],
        verified_by="Python Arithmetic",
    )


_UNIT_CONVERSIONS: dict[str, tuple[str, float]] = {
    # Length -> meters
    "m": ("length", 1.0), "meter": ("length", 1.0), "meters": ("length", 1.0), "metre": ("length", 1.0), "metres": ("length", 1.0),
    "km": ("length", 1000.0), "kilometer": ("length", 1000.0), "kilometers": ("length", 1000.0), "kilometre": ("length", 1000.0),
    "cm": ("length", 0.01), "centimeter": ("length", 0.01), "centimeters": ("length", 0.01),
    "mm": ("length", 0.001), "millimeter": ("length", 0.001), "millimeters": ("length", 0.001),
    "in": ("length", 0.0254), "inch": ("length", 0.0254), "inches": ("length", 0.0254),
    "ft": ("length", 0.3048), "foot": ("length", 0.3048), "feet": ("length", 0.3048),
    "yd": ("length", 0.9144), "yard": ("length", 0.9144), "yards": ("length", 0.9144),
    "mi": ("length", 1609.344), "mile": ("length", 1609.344), "miles": ("length", 1609.344),
    # Mass -> kg
    "kg": ("mass", 1.0), "kilogram": ("mass", 1.0), "kilograms": ("mass", 1.0),
    "g": ("mass", 0.001), "gram": ("mass", 0.001), "grams": ("mass", 0.001),
    "mg": ("mass", 1e-6), "milligram": ("mass", 1e-6), "milligrams": ("mass", 1e-6),
    "lb": ("mass", 0.45359237), "lbs": ("mass", 0.45359237), "pound": ("mass", 0.45359237), "pounds": ("mass", 0.45359237),
    "oz": ("mass", 0.028349523125), "ounce": ("mass", 0.028349523125), "ounces": ("mass", 0.028349523125),
    # Speed -> m/s
    "m/s": ("speed", 1.0), "mps": ("speed", 1.0),
    "km/h": ("speed", 1.0 / 3.6), "kmph": ("speed", 1.0 / 3.6), "kph": ("speed", 1.0 / 3.6),
    "mph": ("speed", 0.44704),
    # Data -> bytes
    "b": ("data", 1.0), "byte": ("data", 1.0), "bytes": ("data", 1.0),
    "kb": ("data", 1024.0), "mb": ("data", 1024.0 ** 2), "gb": ("data", 1024.0 ** 3), "tb": ("data", 1024.0 ** 4),
    # Time -> seconds
    "s": ("time", 1.0), "sec": ("time", 1.0), "second": ("time", 1.0), "seconds": ("time", 1.0),
    "min": ("time", 60.0), "mins": ("time", 60.0), "minute": ("time", 60.0), "minutes": ("time", 60.0),
    "h": ("time", 3600.0), "hr": ("time", 3600.0), "hrs": ("time", 3600.0), "hour": ("time", 3600.0), "hours": ("time", 3600.0),
    "day": ("time", 86400.0), "days": ("time", 86400.0),
    # Energy -> joules
    "j": ("energy", 1.0), "joule": ("energy", 1.0), "joules": ("energy", 1.0),
    "kj": ("energy", 1000.0), "cal": ("energy", 4.184), "kcal": ("energy", 4184.0), "kwh": ("energy", 3_600_000.0),
}
_TEMP_ALIASES = {
    "c": "C", "°c": "C", "celsius": "C", "centigrade": "C",
    "f": "F", "°f": "F", "fahrenheit": "F",
    "k": "K", "kelvin": "K",
}


def _try_unit_conversion(msg: str) -> dict[str, Any] | None:
    m = re.search(
        r"\bconvert\s+(-?\d+(?:\.\d+)?)\s*([a-zA-Z°/]+)\s+(?:to|into|in)\s+([a-zA-Z°/]+)\b",
        msg,
        re.IGNORECASE,
    )
    if not m:
        m = re.search(
            r"\b(-?\d+(?:\.\d+)?)\s*([a-zA-Z°/]+)\s+(?:in|to|=)\s+([a-zA-Z°/]+)\b",
            msg,
            re.IGNORECASE,
        )
    if not m:
        return None
    val = float(m.group(1))
    src = m.group(2).lower().strip()
    dst = m.group(3).lower().strip()

    if src in _TEMP_ALIASES and dst in _TEMP_ALIASES:
        s_u, d_u = _TEMP_ALIASES[src], _TEMP_ALIASES[dst]
        if s_u == "C":
            c_val = val
        elif s_u == "F":
            c_val = (val - 32.0) * 5.0 / 9.0
        else:
            c_val = val - 273.15
        if d_u == "C":
            out = c_val
        elif d_u == "F":
            out = c_val * 9.0 / 5.0 + 32.0
        else:
            out = c_val + 273.15
        return _format_result_payload(
            domain="unit_conversion",
            problem=f"Convert {_fmt_num(val)} {s_u} to {d_u}",
            exact_result=f"{_fmt_num(out)} {d_u}",
            steps=[
                f"Convert to Celsius reference: {_fmt_num(c_val)} °C",
                f"Convert from Celsius to {d_u}: {_fmt_num(out)} {d_u}",
            ],
            verified_by="Python Unit Solver",
        )

    if src in _UNIT_CONVERSIONS and dst in _UNIT_CONVERSIONS:
        s_dim, s_factor = _UNIT_CONVERSIONS[src]
        d_dim, d_factor = _UNIT_CONVERSIONS[dst]
        if s_dim != d_dim:
            return None
        base_val = val * s_factor
        out = base_val / d_factor
        return _format_result_payload(
            domain="unit_conversion",
            problem=f"Convert {_fmt_num(val)} {m.group(2)} to {m.group(3)}",
            exact_result=f"{_fmt_num(out)} {m.group(3)}",
            steps=[
                f"Category: {s_dim}",
                f"{_fmt_num(val)} × ({_fmt_num(s_factor)} / {_fmt_num(d_factor)}) = {_fmt_num(out)} {m.group(3)}",
            ],
            verified_by="Python Unit Solver",
        )
    return None


def _try_matrix_math(msg: str) -> dict[str, Any] | None:
    mat_matches = re.findall(r"\[\s*\[[^\]]+\](?:\s*,\s*\[[^\]]+\])*\s*\]", msg)
    if not mat_matches:
        return None
    low = msg.lower()
    if not re.search(r"\b(?:matrix|determinant|det|inverse|inv|transpose|eigen|multiply|product|rank|trace)\b", low):
        return None
    try:
        mats = [np.asarray(ast.literal_eval(s), dtype=float) for s in mat_matches[:2]]
    except Exception:
        return None

    A = mats[0]
    if A.ndim != 2 or A.shape[0] > 8 or A.shape[1] > 8:
        return None

    if re.search(r"\b(?:determinant|det)\b", low) and A.shape[0] == A.shape[1]:
        det_val = float(np.linalg.det(A))
        return _format_result_payload(
            domain="matrix",
            problem=f"Determinant of {mat_matches[0]}",
            exact_result=_fmt_num(det_val),
            steps=[f"Shape: {A.shape[0]}×{A.shape[1]}", f"Computed via NumPy LU determinant: {_fmt_num(det_val)}"],
            verified_by="NumPy",
        )
    if re.search(r"\b(?:inverse|inv)\b", low) and A.shape[0] == A.shape[1]:
        det_val = float(np.linalg.det(A))
        if abs(det_val) < 1e-12:
            return _format_result_payload(
                domain="matrix",
                problem=f"Inverse of {mat_matches[0]}",
                exact_result="Singular matrix (determinant = 0, no inverse exists).",
                steps=[f"det(A) = {_fmt_num(det_val)}"],
                verified_by="NumPy",
            )
        inv_a = np.linalg.inv(A)
        formatted = [[_fmt_num(float(x)) for x in row] for row in inv_a.tolist()]
        return _format_result_payload(
            domain="matrix",
            problem=f"Inverse of {mat_matches[0]}",
            exact_result=str(formatted).replace("'", ""),
            steps=[f"det(A) = {_fmt_num(det_val)}", f"A^-1 computed via NumPy: {str(formatted).replace(chr(39), '')}"],
            verified_by="NumPy",
        )
    if "transpose" in low:
        tr = A.T
        formatted = [[_fmt_num(float(x)) for x in row] for row in tr.tolist()]
        return _format_result_payload(
            domain="matrix",
            problem=f"Transpose of {mat_matches[0]}",
            exact_result=str(formatted).replace("'", ""),
            steps=[f"Swapped rows and columns: {A.shape} -> {tr.shape}"],
            verified_by="NumPy",
        )
    if "eigen" in low and A.shape[0] == A.shape[1]:
        vals = np.linalg.eigvals(A)
        val_strs = [_fmt_num(complex(v)) for v in vals]
        return _format_result_payload(
            domain="matrix",
            problem=f"Eigenvalues of {mat_matches[0]}",
            exact_result=", ".join(val_strs),
            steps=[f"Shape: {A.shape[0]}×{A.shape[1]}", f"Characteristic roots via NumPy eigvals: [{', '.join(val_strs)}]"],
            verified_by="NumPy",
        )
    if "trace" in low and A.shape[0] == A.shape[1]:
        tr_val = float(np.trace(A))
        return _format_result_payload(
            domain="matrix",
            problem=f"Trace of {mat_matches[0]}",
            exact_result=_fmt_num(tr_val),
            steps=[f"Sum of diagonal elements = {_fmt_num(tr_val)}"],
            verified_by="NumPy",
        )
    if "rank" in low:
        rk = int(np.linalg.matrix_rank(A))
        return _format_result_payload(
            domain="matrix",
            problem=f"Rank of {mat_matches[0]}",
            exact_result=str(rk),
            steps=[f"Computed matrix rank via NumPy SVD: {rk}"],
            verified_by="NumPy",
        )
    if len(mats) == 2 and re.search(r"\b(?:multiply|product)\b|\*", low):
        B = mats[1]
        if A.shape[1] == B.shape[0]:
            prod = A @ B
            formatted = [[_fmt_num(float(x)) for x in row] for row in prod.tolist()]
            return _format_result_payload(
                domain="matrix",
                problem=f"{mat_matches[0]} × {mat_matches[1]}",
                exact_result=str(formatted).replace("'", ""),
                steps=[f"Dimensions: {A.shape} × {B.shape} -> {prod.shape}"],
                verified_by="NumPy",
            )
    return None


def _try_statistics(msg: str) -> dict[str, Any] | None:
    low = msg.lower()
    if not re.search(r"\b(?:mean|average|median|mode|standard\s+deviation|std\s*dev|variance|sum\s+of)\b", low):
        return None
    list_m = re.search(r"\[\s*-?\d+(?:\.\d+)?(?:\s*,\s*-?\d+(?:\.\d+)?)+\s*\]", msg)
    if list_m:
        raw_nums = re.findall(r"-?\d+(?:\.\d+)?", list_m.group(0))
    else:
        csv_m = re.search(r"(?:of|for|:)\s*(-?\d+(?:\.\d+)?(?:\s*,\s*-?\d+(?:\.\d+)?){2,})", msg, re.IGNORECASE)
        if not csv_m:
            return None
        raw_nums = re.findall(r"-?\d+(?:\.\d+)?", csv_m.group(1))
    nums = [float(x) for x in raw_nums[:200]]
    if len(nums) < 2:
        return None

    mean_v = statistics.mean(nums)
    med_v = statistics.median(nums)
    pop_var = statistics.pvariance(nums)
    samp_var = statistics.variance(nums)
    parts: list[str] = []
    if re.search(r"\b(?:mean|average)\b", low):
        parts.append(f"Mean = {_fmt_num(mean_v)}")
    if "median" in low:
        parts.append(f"Median = {_fmt_num(med_v)}")
    if "mode" in low:
        modes = statistics.multimode(nums)
        parts.append(f"Mode = {', '.join(_fmt_num(m) for m in modes)}")
    if re.search(r"variance", low):
        parts.append(f"Sample variance = {_fmt_num(samp_var)}, Population variance = {_fmt_num(pop_var)}")
    if re.search(r"standard\s+deviation|std\s*dev", low):
        parts.append(f"Sample std dev = {_fmt_num(math.sqrt(samp_var))}, Population std dev = {_fmt_num(math.sqrt(pop_var))}")
    if "sum" in low:
        parts.append(f"Sum = {_fmt_num(sum(nums))}")
    if not parts:
        return None

    return _format_result_payload(
        domain="statistics",
        problem=f"Statistics for n={len(nums)} values: {nums[:12]}{'...' if len(nums) > 12 else ''}",
        exact_result="; ".join(parts),
        steps=[f"Count (n) = {len(nums)}", f"Sum = {_fmt_num(sum(nums))}", *parts],
        verified_by="Python statistics",
    )


def _parse_poly_coeffs(expr: str, var: str = "x") -> dict[int, float] | None:
    """Parse simple single-variable polynomial like '2x^2 - 5x + 3' into {power: coeff}."""
    s = (expr or "").lower().replace("−", "-").replace("**", "^").replace(" ", "")
    s = re.sub(r"(\d)\*(" + re.escape(var) + r")", r"\1\2", s)
    if not s or not re.fullmatch(rf"[+\-0-9.{re.escape(var)}^]+", s):
        return None
    s = s.replace("-", "+-")
    terms = [t for t in s.split("+") if t]
    coeffs: dict[int, float] = {}
    for term in terms:
        if var in term:
            m = re.fullmatch(rf"([+\-]?[0-9.]*){re.escape(var)}(?:\^(\d+))?", term)
            if not m:
                return None
            raw_c = m.group(1)
            c = 1.0 if raw_c in ("", "+") else (-1.0 if raw_c == "-" else float(raw_c))
            p = int(m.group(2)) if m.group(2) else 1
            coeffs[p] = coeffs.get(p, 0.0) + c
        else:
            coeffs[0] = coeffs.get(0, 0.0) + float(term)
    return coeffs


def _format_poly(coeffs: dict[int, float], var: str = "x") -> str:
    items = [(p, c) for p, c in sorted(coeffs.items(), reverse=True) if abs(c) > 1e-12]
    if not items:
        return "0"
    out_parts: list[str] = []
    for idx, (p, c) in enumerate(items):
        sign = "-" if c < 0 else ("+" if idx > 0 else "")
        ac = abs(c)
        if p == 0:
            body = _fmt_num(ac)
        elif p == 1:
            body = f"{var}" if abs(ac - 1.0) < 1e-12 else f"{_fmt_num(ac)}{var}"
        else:
            body = f"{var}^{p}" if abs(ac - 1.0) < 1e-12 else f"{_fmt_num(ac)}{var}^{p}"
        out_parts.append(f"{sign} {body}".strip() if idx > 0 else (f"-{body}" if c < 0 else body))
    return " ".join(out_parts)


def _try_equation_or_calculus(msg: str) -> dict[str, Any] | None:
    low = msg.lower().strip()

    # Derivative (SymPy first if installed, polynomial power rule fallback)
    deriv_m = re.search(r"(?:derivative\s+of|differentiate|d/dx\s*(?:of)?)\s*([0-9a-zA-Z.+\-*/^()\s]+?)(?:\s+with\s+respect|\?|$)", msg, re.IGNORECASE)
    if deriv_m:
        raw_expr = deriv_m.group(1).strip().rstrip(".,")
        if SYMPY_AVAILABLE and _sp is not None:
            try:
                x = _sp.Symbol("x")
                parsed = _sp.sympify(raw_expr.replace("^", "**"))
                res = _sp.diff(parsed, x)
                return _format_result_payload(
                    domain="calculus",
                    problem=f"d/dx ({raw_expr})",
                    exact_result=str(res).replace("**", "^"),
                    steps=[f"Differentiated symbolically with respect to x using SymPy."],
                    verified_by="SymPy",
                )
            except Exception:
                pass
        poly = _parse_poly_coeffs(raw_expr, "x")
        if poly is not None:
            d_poly = {p - 1: c * p for p, c in poly.items() if p >= 1}
            res_str = _format_poly(d_poly, "x")
            return _format_result_payload(
                domain="calculus",
                problem=f"d/dx ({raw_expr})",
                exact_result=res_str,
                steps=[f"Applied power rule d/dx(a·x^n) = n·a·x^(n-1) term by term -> {res_str}"],
                verified_by="Symbolic Polynomial Rule",
            )

    # Indefinite integral (SymPy first, polynomial fallback)
    int_m = re.search(r"(?:integral\s+of|integrate)\s*([0-9a-zA-Z.+\-*/^()\s]+?)(?:\s+dx|\s+with\s+respect|\?|$)", msg, re.IGNORECASE)
    if int_m:
        raw_expr = int_m.group(1).strip().rstrip(".,")
        if SYMPY_AVAILABLE and _sp is not None:
            try:
                x = _sp.Symbol("x")
                parsed = _sp.sympify(raw_expr.replace("^", "**"))
                res = _sp.integrate(parsed, x)
                return _format_result_payload(
                    domain="calculus",
                    problem=f"∫ ({raw_expr}) dx",
                    exact_result=f"{str(res).replace('**', '^')} + C",
                    steps=["Integrated symbolically with respect to x using SymPy."],
                    verified_by="SymPy",
                )
            except Exception:
                pass
        poly = _parse_poly_coeffs(raw_expr, "x")
        if poly is not None:
            i_poly = {p + 1: c / (p + 1) for p, c in poly.items()}
            res_str = f"{_format_poly(i_poly, 'x')} + C"
            return _format_result_payload(
                domain="calculus",
                problem=f"∫ ({raw_expr}) dx",
                exact_result=res_str,
                steps=[f"Applied power rule ∫ a·x^n dx = (a/(n+1))·x^(n+1) + C -> {res_str}"],
                verified_by="Symbolic Polynomial Rule",
            )

    # Linear / Quadratic equation solver in x
    eq_m = re.search(r"([0-9xX.+\-*/^\s]+=[0-9xX.+\-*/^\s]+)", msg)
    if eq_m and "x" in eq_m.group(1).lower():
        raw_eq = eq_m.group(1).strip()
        lhs_s, rhs_s = raw_eq.split("=", 1)
        if SYMPY_AVAILABLE and _sp is not None:
            try:
                x = _sp.Symbol("x")
                eq = _sp.Eq(_sp.sympify(lhs_s.replace("^", "**")), _sp.sympify(rhs_s.replace("^", "**")))
                sols = _sp.solve(eq, x)
                sol_str = ", ".join(str(s) for s in sols)
                return _format_result_payload(
                    domain="algebra",
                    problem=raw_eq,
                    exact_result=f"x = {sol_str}",
                    steps=[f"Rearranged and solved symbolically using SymPy."],
                    verified_by="SymPy",
                )
            except Exception:
                pass
        lhs_p = _parse_poly_coeffs(lhs_s, "x")
        rhs_p = _parse_poly_coeffs(rhs_s, "x")
        if lhs_p is not None and rhs_p is not None:
            combined: dict[int, float] = {}
            for p, c in lhs_p.items():
                combined[p] = combined.get(p, 0.0) + c
            for p, c in rhs_p.items():
                combined[p] = combined.get(p, 0.0) - c
            max_deg = max((p for p, c in combined.items() if abs(c) > 1e-12), default=0)
            if max_deg == 1:
                a = combined.get(1, 0.0)
                b = combined.get(0, 0.0)
                root = -b / a
                frac_hint = ""
                try:
                    fr = Fraction(root).limit_denominator(1000)
                    if fr.denominator != 1 and abs(float(fr) - root) < 1e-9:
                        frac_hint = f" ({fr.numerator}/{fr.denominator})"
                except Exception:
                    pass
                return _format_result_payload(
                    domain="algebra",
                    problem=raw_eq,
                    exact_result=f"x = {_fmt_num(root)}{frac_hint}",
                    steps=[
                        f"Standard form: {_format_poly(combined)} = 0",
                        f"x = -({_fmt_num(b)}) / {_fmt_num(a)} = {_fmt_num(root)}{frac_hint}",
                    ],
                    verified_by="Python Algebra Solver",
                )
            if max_deg == 2:
                a = combined.get(2, 0.0)
                b = combined.get(1, 0.0)
                c = combined.get(0, 0.0)
                disc = b * b - 4.0 * a * c
                r1 = (-b + cmath.sqrt(disc)) / (2.0 * a)
                r2 = (-b - cmath.sqrt(disc)) / (2.0 * a)
                r_strs = [_fmt_num(r1)] if abs(r1 - r2) < 1e-10 else [_fmt_num(r1), _fmt_num(r2)]
                return _format_result_payload(
                    domain="algebra",
                    problem=raw_eq,
                    exact_result=f"x = {', '.join(r_strs)}",
                    steps=[
                        f"Standard form: {_format_poly(combined)} = 0 (a={_fmt_num(a)}, b={_fmt_num(b)}, c={_fmt_num(c)})",
                        f"Discriminant Δ = b² - 4ac = {_fmt_num(disc)}",
                        f"Roots using quadratic formula: x = {', '.join(r_strs)}",
                    ],
                    verified_by="Python Quadratic Solver",
                )
    return None


def _try_arithmetic(msg: str) -> dict[str, Any] | None:
    stripped = (msg or "").strip()
    # Extract candidate math expression from phrasing like "calculate ...", "what is ...", or bare expression
    expr = ""
    m = re.match(
        r"^(?:what\s+is|calculate|compute|evaluate|solve|find)\s+(?:the\s+value\s+of\s+)?(.+?)[?.=]*$",
        stripped,
        re.IGNORECASE,
    )
    if m:
        expr = m.group(1).strip()
    elif re.fullmatch(r"[0-9\s.+\-*/^()%!×÷−]+", stripped) and re.search(r"[+\-*/^×÷%!]", stripped):
        expr = stripped
    if not expr or re.search(r"\b(?:what|who|why|when|where|python|code|is|the|and|or)\b", expr, re.IGNORECASE):
        return None
    if not re.search(r"[+\-*/^×÷%!()]|\b(?:sqrt|sin|cos|tan|log|ln|factorial|gcd|lcm|comb|perm)\b", expr, re.IGNORECASE):
        return None
    # Skip equations (handled separately)
    if "=" in expr:
        return None
    try:
        val = safe_eval_arithmetic(expr)
    except Exception:
        return None
    return _format_result_payload(
        domain="arithmetic",
        problem=expr,
        exact_result=_fmt_num(val),
        steps=[f"Evaluated `{expr}` safely via Python AST evaluator -> {_fmt_num(val)}"],
        verified_by="Python AST Evaluator",
    )


def solve_verified_math(user_message: str) -> dict[str, Any]:
    """Attempt deterministic offline math, matrix, statistics, calculus, or unit solving."""
    msg = (user_message or "").strip()
    if not msg:
        return {"handled": False}
    for solver in (
        _try_percentage,
        _try_unit_conversion,
        _try_matrix_math,
        _try_statistics,
        _try_equation_or_calculus,
        _try_arithmetic,
    ):
        try:
            res = solver(msg)
            if res and res.get("handled"):
                return res
        except Exception:
            continue
    return {"handled": False}
