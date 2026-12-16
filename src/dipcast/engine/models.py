"""The model registry: competing models, each a versioned spec whose hash is stamped on every row it issues.

The registry file (REGISTRY_PATH) lists each model: name, version, family, role, cadence, the features it requires,
those it may use, and its parameters, with `sha256` over all of that. A model whose stated hash does not match its
content is not run (the row logs why), so a parameter cannot change without a new version and hash. The stored hash
is checked, never recomputed and trusted.

Families (how a spec turns features into a forecast). Each gives the chance over 900 E. coli per 100 ml and, where it
has a spread, the 10th, 50th and 90th percentiles of log10 E. coli, from a normal distribution on the log scale: one
distribution, so the chance and the interval cannot disagree.

  production    the existing model's own chance, passed through. The reference every candidate is scored against,
                and the fallback when a candidate's inputs fail. No interval: production logs none.
  climatology   the place's base rate, as a log-normal with the stated spread
  log_linear    mean log10 E. coli = the base rate's mean + sum(coef x feature); missing optional features count 0
  ecoli_recipe  production's own frozen E. coli logistic model (params.model_file, checked against params.model_sha256),
                with the rain from params.rain ("om": the build's Open-Meteo rain, so it should give production's
                p_ecoli_plain back; "gfs": NOAA GFS) and the exposure named by params.exposure (default
                exposure_risk, production's; exposure_om or exposure_gfs for the end-to-end pipelines, exposure.py).
                Lake and season as production. Only the rain source
                differs between the two, so their difference is the weather provider's, not the model's. No interval:
                the logistic model gives a chance only

Roles: "reference" (production), "baseline" (climatology), "candidate" (anything under test). Adding a model is a new
registry entry with its own version; changing one is a new version. Old versions stay in the file, marked retired, so a
logged row can always be traced to the spec that made it.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

from dipcast.engine.features import FEATURES_VERSION

REGISTRY_PATH = Path(__file__).resolve().parents[3] / "data" / "research" / "engine" / "models.v1.json"
LOG10_900 = math.log10(900.0)
FAMILIES = ("production", "climatology", "log_linear", "ecoli_recipe")
ROOT = Path(__file__).resolve().parents[3]
CADENCES = ("15min", "hourly", "daily")


def _phi(z: float) -> float:
    return 0.5 * math.erfc(-z / math.sqrt(2))


def _phi_inv(p: float) -> float:
    """Inverse standard normal CDF (Acklam's rational approximation, |error| < 1.2e-9 after one Newton step)."""
    p = min(max(p, 1e-9), 1 - 1e-9)
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00)
    lo, hi = 0.02425, 1 - 0.02425
    if p < lo:
        q = math.sqrt(-2 * math.log(p))
        x = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    elif p > hi:
        q = math.sqrt(-2 * math.log(1 - p))
        x = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    else:
        q = p - 0.5
        r = q * q
        x = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
            (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    e = _phi(x) - p
    return x - e * math.sqrt(2 * math.pi) * math.exp(x * x / 2)


@dataclass(frozen=True)
class Prediction:
    p: float
    q10: float | None = None
    q50: float | None = None
    q90: float | None = None


def from_normal(mu: float, sigma: float) -> Prediction:
    z = _phi_inv(0.9)
    return Prediction(1 - _phi((LOG10_900 - mu) / sigma), mu - z * sigma, mu, mu + z * sigma)


@dataclass(frozen=True)
class ModelSpec:
    name: str
    version: str
    family: str
    role: str
    cadence: str
    required: tuple
    optional: tuple
    params: dict
    features_version: str
    provenance: str
    status: str               # active or retired
    stated_sha: str

    @property
    def key(self) -> str:
        return f"{self.name}@{self.version}"

    def content(self) -> dict:
        return {"name": self.name, "version": self.version, "family": self.family, "role": self.role,
                "cadence": self.cadence, "required": list(self.required), "optional": list(self.optional),
                "params": self.params, "features_version": self.features_version, "provenance": self.provenance}

    def sha(self) -> str:
        return content_sha(self.content())

    def verified(self) -> tuple[bool, str]:
        if self.sha() != self.stated_sha:
            return False, "registry entry is not at its stated sha256"
        if self.family not in FAMILIES:
            return False, f"unknown family {self.family!r}"
        if self.cadence not in CADENCES:
            return False, f"unknown cadence {self.cadence!r}"
        if self.features_version != FEATURES_VERSION:
            return False, f"made for features {self.features_version}, pipeline is {FEATURES_VERSION}"
        if self.family == "ecoli_recipe":
            p = ROOT / self.params["model_file"]
            if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != self.params["model_sha256"]:
                return False, f"{self.params['model_file']} missing or not at its stated sha256"
        return True, ""

    def predict(self, f: dict[str, float]) -> Prediction:
        if self.family == "production":
            return Prediction(float(f["p_production"]))
        if self.family == "ecoli_recipe":
            return Prediction(recipe_chance(self.params, f))
        sigma = float(self.params["sigma"])
        # The base rate as a mean on the log10 scale: the mean that gives that chance over 900 with this spread.
        mu = LOG10_900 - sigma * _phi_inv(1 - float(f["base_rate"]))
        if self.family == "log_linear":
            mu += float(self.params.get("intercept", 0.0))
            for name, coef in self.params["coef"].items():
                mu += float(coef) * float(f.get(name, 0.0))
        return from_normal(mu, sigma)


def content_sha(content: dict) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def load(path: Path = REGISTRY_PATH) -> list[ModelSpec]:
    doc = json.loads(Path(path).read_text())
    out = []
    for m in doc["models"]:
        out.append(ModelSpec(m["name"], m["version"], m["family"], m["role"], m["cadence"], tuple(m["required"]),
                             tuple(m.get("optional", ())), m["params"], m["features_version"], m["provenance"],
                             m.get("status", "active"), m["sha256"]))
    keys = [m.key for m in out]
    if len(set(keys)) != len(keys):
        raise ValueError("model registry: a name@version appears twice")
    if sum(m.role == "reference" and m.status == "active" for m in out) != 1:
        raise ValueError("model registry: exactly one active reference model (production) is needed")
    return out


_RECIPES: dict = {}


def recipe_chance(params: dict, f: dict[str, float]) -> float:
    """Production's E. coli chance (model/ecoli.py: features, then the logistic model) from the rain source named in
    params. The model file is read once and must be at its stated hash (ModelSpec.verified)."""
    import pandas as pd

    from dipcast.model import ecoli
    key = (params["model_file"], params["model_sha256"])
    if key not in _RECIPES:
        _RECIPES[key] = ecoli.EcoliModel.from_json(ROOT / params["model_file"])
    src = params["rain"]
    day = pd.Timestamp.fromordinal(int(f["target_day_ord"]))
    X = ecoli.features([f[f"{src}_rain_48h"]], [f[f"{src}_rain_24h"]], [f[params.get("exposure", "exposure_risk")]],
                       [f["lake"]],
                       pd.DatetimeIndex([day]))
    return float(_RECIPES[key].predict(X)[0])
