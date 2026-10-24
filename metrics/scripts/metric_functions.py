"""The 14 Zhou legacy discharge definitions, with explicit undefined results.

Inputs are observed then simulated discharge. Calculations use float64; all
metrics use the same jointly valid samples. No station-selection policy is used.
"""
from dataclasses import dataclass

import numpy as np

DEFINITION_VERSION = "zhou-legacy-daily-v1"
VALIDITY_POLICY = "Finite, unmasked discharge in [0, 1e9] m3/s; zero valid; paired validity is intersection"
METRIC_DEFINITIONS = {
    "pc_max": "(max(s)-max(o))/max(o)",
    "pc_min": "(min(s)-min(o))/min(o)",
    "pc_amplitude": "(max(s)-min(s))/(max(o)-min(o))-1",
    "bias": "mean(s-o)",
    "pc_bias": "sum(s-o)/sum(o); ratio, not percent",
    "rmse": "sqrt(mean((s-o)**2))",
    "rmse_nor": "rmse/mean(o)",
    "rv": "std(s,ddof=0)/std(o,ddof=0)-1",
    "correlation": "Pearson correlation(o,s)",
    "NS": "1-sum((s-o)**2)/sum((o-mean(o))**2)",
    "kge": "1-sqrt((r-1)**2+(std(s)/std(o)-1)**2+(mean(s)/mean(o)-1)**2); ddof=0",
    "corr_RM": "correlation after subtracting min(min(s),min(o)) from both",
    "NS_RM": "NS after subtracting min(min(s),min(o)) from both",
    "kge_RM": "kge after subtracting min(min(s),min(o)) from both",
}
METRIC_NAMES = tuple(METRIC_DEFINITIONS)
VALUE_NAMES = ("mean_obs", "mean_sim", *METRIC_NAMES)


def discharge_array(values):
    """Decode masks into NaN without replacing valid zeros or modifying inputs."""
    return np.ma.asarray(values, dtype="f8").filled(np.nan)


def valid_discharge(values):
    """Central evaluation-only validity policy; observations themselves are unchanged."""
    values = discharge_array(values)
    return np.isfinite(values) & (values >= 0) & (values <= 1e9)


@dataclass
class MetricResult:
    values: dict[str, float]
    undefined: dict[str, str]


def calculate_metrics(observation, simulation) -> MetricResult:
    """Calculate defined metrics even for one pair, constants, or zero means."""
    o, s = discharge_array(observation), discharge_array(simulation)
    if o.ndim != 1 or o.shape != s.shape:
        raise ValueError("Metric inputs must be equally sized one-dimensional arrays")
    paired = valid_discharge(o) & valid_discharge(s)
    o, s = o[paired], s[paired]
    values = dict.fromkeys(VALUE_NAMES, float("nan"))
    undefined = {}
    if not len(o):
        return MetricResult(values, dict.fromkeys(VALUE_NAMES, "no_valid_pairs"))

    def save(name, value, reason="nonfinite_result"):
        if np.isfinite(value):
            values[name] = float(value)
        else:
            undefined[name] = "nonfinite_result" if np.isinf(value) else reason

    def divide(numerator, denominator):
        return np.nan if denominator == 0 else numerator / denominator

    def efficiency(sim, obs):
        return 1 - divide(np.sum((sim - obs)**2), np.sum((obs - np.mean(obs))**2))

    def correlation(sim, obs):
        if len(obs) < 2 or np.std(obs) == 0 or np.std(sim) == 0:
            return np.nan
        return np.corrcoef(obs, sim)[0, 1]

    def kling_gupta(sim, obs, corr):
        alpha = divide(np.std(sim, ddof=0), np.std(obs, ddof=0))
        beta = divide(np.mean(sim), np.mean(obs))
        return 1 - np.sqrt((corr - 1)**2 + (alpha - 1)**2 + (beta - 1)**2)

    with np.errstate(divide="ignore", invalid="ignore", over="ignore", under="ignore"):
        mean_o, mean_s = np.mean(o), np.mean(s)
        error = s - o
        rms = np.sqrt(np.mean(error**2))
        corr = correlation(s, o)
        save("mean_obs", mean_o)
        save("mean_sim", mean_s)
        save("pc_max", divide(np.max(s) - np.max(o), np.max(o)), "zero_observation_maximum")
        save("pc_min", divide(np.min(s) - np.min(o), np.min(o)), "zero_observation_minimum")
        save("pc_amplitude", divide(np.ptp(s), np.ptp(o)) - 1, "zero_observation_amplitude")
        save("bias", np.mean(error))
        save("pc_bias", divide(np.sum(error), np.sum(o)), "zero_observation_sum")
        save("rmse", rms)
        save("rmse_nor", divide(rms, mean_o), "zero_observation_mean")
        save("rv", divide(np.std(s, ddof=0), np.std(o, ddof=0)) - 1, "zero_observation_std")
        save("correlation", corr, "insufficient_pairs_or_constant_series")
        save("NS", efficiency(s, o), "zero_observation_variance")
        save("kge", kling_gupta(s, o, corr), "undefined_correlation_std_or_mean_ratio")
        common_minimum = min(np.min(s), np.min(o))
        shifted_s, shifted_o = s - common_minimum, o - common_minimum
        shifted_corr = correlation(shifted_s, shifted_o)
        save("corr_RM", shifted_corr, "insufficient_pairs_or_constant_series")
        save("NS_RM", efficiency(shifted_s, shifted_o), "zero_observation_variance")
        save("kge_RM", kling_gupta(shifted_s, shifted_o, shifted_corr),
             "undefined_shifted_correlation_std_or_mean_ratio")
    return MetricResult(values, undefined)
