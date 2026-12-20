"""Mixed complementarity solver (replaces PATH): semismooth Newton on the Fischer-Burmeister reformulation.

Problem: find x with lo <= x <= up and for every i
    x_i = lo_i  ->  F_i(x) >= 0,     x_i = up_i  ->  F_i(x) <= 0,     lo_i < x_i < up_i  ->  F_i(x) = 0.
Free variables: Phi_i = F_i. Lower bound only: Phi_i = phi(x_i - lo_i, F_i). Upper bound only:
Phi_i = -phi(up_i - x_i, -F_i). Both: Phi_i = phi(x_i - lo_i, -phi(up_i - x_i, -F_i)) (Billups). phi(a, b) =
sqrt(a^2 + b^2) - a - b.

Iteration: Newton step on Phi with an element of the generalised Jacobian (sparse LU), Armijo backtracking on
psi = 0.5 ||Phi||^2 (non-finite trial points are rejected); if the Newton system is singular or the step fails,
a Levenberg-Marquardt step (J'J + mu I) d = -J'Phi is used instead.
"""
import time

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


class MCPResult:
    def __init__(self, x, status, iterations, residual, seconds, message=""):
        self.x = x
        self.status = status          # "Optimal", "IterationLimit", "Failed"
        self.iterations = iterations
        self.residual = residual      # max |Phi|
        self.seconds = seconds
        self.message = message

    @property
    def ok(self):
        return self.status == "Optimal"


def _phi(a, b):
    r = np.sqrt(a * a + b * b)
    return r - a - b, r


def _fb(x, F, J, lo, up, haslo, hasup):
    """Phi and its generalised Jacobian (CSR)."""
    Phi = F.copy()
    n = len(x)
    da = np.zeros(n)          # coefficient of e_i
    db = np.ones(n)           # coefficient of row i of J
    lo_only = haslo & ~hasup
    up_only = hasup & ~haslo
    both = haslo & hasup
    if lo_only.any():
        i = lo_only
        a = x[i] - lo[i]
        b = F[i]
        p, r = _phi(a, b)
        z = r < 1e-14
        ga = np.where(z, 1 / np.sqrt(2) - 1, a / np.where(z, 1, r) - 1)
        gb = np.where(z, 1 / np.sqrt(2) - 1, b / np.where(z, 1, r) - 1)
        Phi[i] = p
        da[i] = ga
        db[i] = gb
    if up_only.any():
        i = up_only
        a = up[i] - x[i]
        b = -F[i]
        p, r = _phi(a, b)
        z = r < 1e-14
        ga = np.where(z, 1 / np.sqrt(2) - 1, a / np.where(z, 1, r) - 1)
        gb = np.where(z, 1 / np.sqrt(2) - 1, b / np.where(z, 1, r) - 1)
        Phi[i] = -p
        # d(-phi)/dx = -(ga * -1) = ga ; d(-phi)/dF = -(gb * -1) = gb
        da[i] = ga
        db[i] = gb
    if both.any():
        i = both
        a2 = up[i] - x[i]
        b2 = -F[i]
        p2, r2 = _phi(a2, b2)
        z2 = r2 < 1e-14
        ga2 = np.where(z2, 1 / np.sqrt(2) - 1, a2 / np.where(z2, 1, r2) - 1)
        gb2 = np.where(z2, 1 / np.sqrt(2) - 1, b2 / np.where(z2, 1, r2) - 1)
        inner = -p2
        dinx = ga2            # d inner / dx (direct)
        dinF = gb2            # d inner / dF
        a = x[i] - lo[i]
        p, r = _phi(a, inner)
        z = r < 1e-14
        ga = np.where(z, 1 / np.sqrt(2) - 1, a / np.where(z, 1, r) - 1)
        gb = np.where(z, 1 / np.sqrt(2) - 1, inner / np.where(z, 1, r) - 1)
        Phi[i] = p
        da[i] = ga + gb * dinx
        db[i] = gb * dinF
    JP = sp.diags(db) @ J + sp.diags(da)
    return Phi, JP.tocsc()


def solve(tape, x0, lo=None, up=None, tol=1e-9, accept=1e-8, maxit=200, scale_tol=None, verbose=False):
    """Solve the MCP F(x) perp lo <= x <= up with F given by tape (expr.Tape). Returns MCPResult."""
    t0 = time.time()
    n = tape.n
    x = np.array(x0, dtype=float)
    lo = np.full(n, -np.inf) if lo is None else np.asarray(lo, dtype=float)
    up = np.full(n, np.inf) if up is None else np.asarray(up, dtype=float)
    haslo = np.isfinite(lo)
    hasup = np.isfinite(up)
    # project the start into the box
    lof = np.where(haslo, lo, -np.inf)
    upf = np.where(hasup, up, np.inf)
    x = np.minimum(np.maximum(x, lof), upf)
    F, J = tape.jacobian(x)
    if not np.all(np.isfinite(F)):
        return MCPResult(x, "Failed", 0, np.nan, time.time() - t0, "non-finite residual at the starting point")
    Phi, JP = _fb(x, F, J, lo, up, haslo, hasup)
    psi = 0.5 * Phi @ Phi
    it = 0
    mu = 1e-6
    stall = 0
    best = (np.max(np.abs(Phi)) if n else 0.0, x.copy())
    while it < maxit:
        res = np.max(np.abs(Phi)) if n else 0.0
        if res < best[0]:
            best = (res, x.copy())
        if verbose:
            print("it %3d  max|Phi| %.3e" % (it, res))
        if res <= tol:
            return MCPResult(x, "Optimal", it, res, time.time() - t0)
        it += 1
        d = None
        try:
            lu = spla.splu(JP, permc_spec="COLAMD", diag_pivot_thresh=0.1)
            d = lu.solve(-Phi)
            if not np.all(np.isfinite(d)):
                d = None
        except RuntimeError:
            d = None
        newton = d is not None
        accepted = False
        for attempt in range(2):
            if d is None:
                # Levenberg-Marquardt step
                g = JP.T @ Phi
                A = (JP.T @ JP + mu * sp.identity(n, format="csc")).tocsc()
                try:
                    d = spla.splu(A).solve(-g)
                except RuntimeError:
                    d = -g
                newton = False
            step = 1.0
            slope = -2 * psi if newton else float((JP.T @ Phi) @ d)
            while step > 1e-12:
                xn = x + step * d
                if haslo.any() or hasup.any():
                    xn = np.minimum(np.maximum(xn, lof), upf)      # projected search path
                Fn = tape.forward(xn)
                if np.all(np.isfinite(Fn)):
                    Pn, _r = _phi_only(xn, Fn, lo, up, haslo, hasup)
                    psin = 0.5 * Pn @ Pn
                    if psin <= psi + 1e-4 * step * min(slope, 0.0) or psin <= (1 - 1e-4 * step) * psi:
                        accepted = True
                        break
                step *= 0.5
            if accepted:
                break
            d = None
            mu = max(mu * 10, 1e-4)
        if not accepted:
            # stagnation: accept the best point if it meets the acceptance tolerance
            break
        x = xn
        F, J = tape.jacobian(x)
        Phi, JP = _fb(x, F, J, lo, up, haslo, hasup)
        psin = 0.5 * Phi @ Phi
        if psin > 0.999 * psi:
            stall += 1
        else:
            stall = 0
        psi = psin
        if not newton:
            mu = max(mu / 10, 1e-10)
        if stall > 20:
            break
    res = np.max(np.abs(Phi)) if n else 0.0
    if res < best[0]:
        best = (res, x.copy())
    if best[0] <= accept:
        return MCPResult(best[1], "Optimal", it, best[0], time.time() - t0)
    return MCPResult(best[1], "IterationLimit" if it >= maxit else "Failed", it, best[0], time.time() - t0,
                     "no convergence: max|Phi| = %.3e" % best[0])


def _phi_only(x, F, lo, up, haslo, hasup):
    Phi = F.copy()
    lo_only = haslo & ~hasup
    up_only = hasup & ~haslo
    both = haslo & hasup
    if lo_only.any():
        p, r = _phi(x[lo_only] - lo[lo_only], F[lo_only])
        Phi[lo_only] = p
    if up_only.any():
        p, r = _phi(up[up_only] - x[up_only], -F[up_only])
        Phi[up_only] = -p
    if both.any():
        p2, _ = _phi(up[both] - x[both], -F[both])
        p, _ = _phi(x[both] - lo[both], -p2)
        Phi[both] = p
    return Phi, None
