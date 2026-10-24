"""Zhou et al. (2025), Eq. 8, using the explicit Legacy pair-plot score convention."""
from dataclasses import dataclass
import numpy as np

VERSION = 'zhou-legacy-pair-score-imi-v1'
DENOMINATOR_ATOL = 1e-12  # absolute transformed-score units; no relative tolerance
REFERENCE = 'Zhou et al. (2025), JAMES, 10.1029/2024MS004379, Eq. (8); Legacy visual.py pair plots'

@dataclass(frozen=True)
class MetricRule:
    transformation: str
    optimum: float
    supported: bool
    explanation: str

_RELATIVE = MetricRule('exp(-abs(x))', 1., True,
    'Legacy visual_point_two_maps/scatters: pc/nor/rv dimensionless errors; optimum 1')
_DIRECT = MetricRule('identity', 1., True,
    'Paper category 2 and Legacy: signed efficiency/correlation, optimum 1; no abs')
_UNSUPPORTED = MetricRule('unsupported', float('nan'), False,
    'Dimensional error: no unit-independent exponential score specified; original values retained')
REGISTRY = {name: rule for name, rule in (
    ('pc_max', _RELATIVE), ('pc_min', _RELATIVE), ('pc_amplitude', _RELATIVE),
    ('bias', _UNSUPPORTED), ('pc_bias', _RELATIVE), ('rmse', _UNSUPPORTED),
    ('rmse_nor', _RELATIVE), ('rv', _RELATIVE), ('correlation', _DIRECT),
    ('NS', _DIRECT), ('kge', _DIRECT), ('corr_RM', _DIRECT), ('NS_RM', _DIRECT), ('kge_RM', _DIRECT))}


def score(name, value):
    rule = REGISTRY[name]
    if not rule.supported or not np.isfinite(value): return float('nan')
    if name == 'rmse_nor' and value < 0: return float('nan')
    return float(np.exp(-abs(value))) if rule.transformation == 'exp(-abs(x))' else float(value)


def improvement(name, baseline, compare):
    """Preserve originals; delta is transformed compare minus transformed baseline."""
    b, c = score(name, baseline), score(name, compare)
    delta, imi = float('nan'), float('nan')
    if not REGISTRY[name].supported: status = 'unsupported_dimensional_metric'
    elif not np.isfinite(baseline): status = 'baseline_metric_unavailable'
    elif not np.isfinite(compare): status = 'comparison_metric_unavailable'
    elif not np.isfinite(b) or not np.isfinite(c): status = 'transformation_undefined'
    else:
        delta = c - b
        denominator = REGISTRY[name].optimum - b
        if abs(denominator) <= DENOMINATOR_ATOL: status = 'baseline_at_optimum'
        else:
            with np.errstate(over='ignore', invalid='ignore'):
                imi = delta / denominator
            status = 'ok' if np.isfinite(imi) else 'nonfinite_improvement'
            if not np.isfinite(imi): imi = float('nan')
    return dict(baseline=baseline, compare=compare, score_baseline=b, score_compare=c,
                delta=delta, imi=imi, imi_status=status)


def registry_metadata():
    return {name: dict(transformation=rule.transformation, optimal_score=rule.optimum if rule.supported else None,
                      supported=rule.supported, explanation=rule.explanation) for name, rule in REGISTRY.items()}
