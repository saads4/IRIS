"""
GARCH(1,1) and EGARCH(1,1) volatility models, estimated with the `arch` library.

Without `fit` (or when a series is too short or the optimiser fails) standard
daily-equity parameters are used.
"""
from __future__ import annotations

import warnings

import numpy as np

_MIN_OBS = 100     # below this, maximum likelihood is unreliable


def _clean(returns: np.ndarray) -> np.ndarray:
    returns = np.asarray(returns, dtype=float)
    return returns[np.isfinite(returns)]


def _estimate(returns: np.ndarray, vol: str, o: int) -> dict[str, float] | None:
    """Maximum-likelihood parameters for returns in percent, or None."""
    if len(returns) < _MIN_OBS or np.std(returns) == 0:
        return None
    from arch import arch_model

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result = arch_model(returns * 100, mean="Zero", vol=vol, p=1, o=o, q=1, rescale=False).fit(
                disp="off", show_warning=False)
    except (ValueError, np.linalg.LinAlgError):
        return None
    if result.convergence_flag != 0 or not np.all(np.isfinite(result.params)):
        return None
    return dict(result.params)


class GARCHModel:
    """σ²_t = ω + α·ε²_{t-1} + β·σ²_{t-1}"""

    def __init__(self, omega: float = 1e-6, alpha: float = 0.09, beta: float = 0.90):
        self.omega, self.alpha, self.beta = omega, alpha, beta
        self._var_t = 0.0
        self._fitted = False

    def conditional_variance(self, returns: np.ndarray) -> np.ndarray:
        """
        Next-day variance as known at each close; length len(returns) + 1.
        Element 0 precedes any return and is the model's long-run variance.
        """
        out = np.empty(len(returns) + 1)
        persistence = self.alpha + self.beta
        out[0] = self.omega / (1 - persistence) if persistence < 1 else 1e-4
        for i, r in enumerate(returns):
            out[i + 1] = self.omega + self.alpha * r ** 2 + self.beta * out[i]
        return out

    def fit(self, returns: np.ndarray) -> "GARCHModel":
        returns = _clean(returns)
        params = _estimate(returns, "GARCH", o=0)
        if params and params["alpha[1]"] + params["beta[1]"] < 0.9999:
            self.omega = params["omega"] / 1e4      # percent² -> fraction²
            self.alpha, self.beta = params["alpha[1]"], params["beta[1]"]
        self._var_t = float(self.conditional_variance(returns)[-1])
        self._fitted = True
        return self

    def forecast_variance(self, horizon: int = 1) -> float:
        """Conditional variance of the single day `horizon` steps ahead."""
        if not self._fitted:
            raise RuntimeError("Call fit() before forecast_variance()")
        persistence = self.alpha + self.beta
        if persistence >= 1.0:
            return self._var_t
        long_run = self.omega / (1 - persistence)
        return float(max(long_run + persistence ** (horizon - 1) * (self._var_t - long_run), 1e-10))

    def forecast_annualised_vol(self, horizon: int = 1) -> float:
        return float(np.sqrt(self.forecast_variance(horizon) * 252))

    def average_annualised_vol(self, days: int) -> float:
        """Annualised volatility averaged over the next `days` days."""
        return float(np.sqrt(np.mean([self.forecast_variance(h) for h in range(1, days + 1)]) * 252))


class EGARCHModel:
    """ln(σ²_t) = ω + α·(|z_{t-1}| - E|z|) + γ·z_{t-1} + β·ln(σ²_{t-1}); γ < 0 is the leverage effect."""

    def __init__(self, alpha: float = 0.1, gamma: float = -0.05, beta: float = 0.95):
        self.alpha, self.gamma, self.beta = alpha, gamma, beta
        self._log_var_t = 0.0
        self._fitted = False

    def fit(self, returns: np.ndarray) -> "EGARCHModel":
        returns = _clean(returns)
        long_run = float(np.log(max(np.var(returns), 1e-8)))
        omega = (1 - self.beta) * long_run          # anchors the fallback at the sample variance
        params = _estimate(returns, "EGARCH", o=1)
        if params and abs(params["beta[1]"]) < 1:
            self.alpha, self.gamma, self.beta = params["alpha[1]"], params["gamma[1]"], params["beta[1]"]
            omega = params["omega"] - (1 - self.beta) * np.log(1e4)     # percent² -> fraction²

        log_var = long_run
        for r in returns:
            z = r / np.exp(log_var / 2)
            log_var = omega + self.alpha * (abs(z) - np.sqrt(2 / np.pi)) + self.gamma * z + self.beta * log_var
        self._log_var_t = float(log_var)
        self._fitted = True
        return self

    def forecast_annualised_vol(self) -> float:
        if not self._fitted:
            raise RuntimeError("Call fit() before forecast_annualised_vol()")
        return float(np.sqrt(np.exp(self._log_var_t) * 252))
