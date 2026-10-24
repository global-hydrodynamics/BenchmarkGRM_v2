"""Area-class-balanced (equal class weights): shared station-population statistics."""
from pathlib import Path
import math
import numpy as np

SCHEME = 'area_class_balanced'
LABEL = 'Area-class-balanced (equal class weights)'
DEFAULT_BINS = (1000., 10000., 100000., 1000000.)
NOMINAL_FIELDS = ('station_id', 'area_km2', 'area_source', 'area_class', 'included', 'exclusion_reason')
SUMMARY_FIELDS = ('metric', 'experiment_or_comparison', 'statistic_or_panel', 'area_class',
                  'n_valid', 'class_total_weight', 'station_weight', 'n_represented_classes')


def prepare(selection, selected, *, source='grdc', edges=DEFAULT_BINS,
            matchup_root=None, experiments=(), dataset=None, obs_product=None):
    # Reuse the area diagnostic's source precedence and allocation consistency checks.
    from analysis.scripts.plot_metrics_by_area_pdf import resolve_areas, define_bins, ALLOCATION_KEYS
    from metrics.scripts.calc_improvement import read_rows, source_digest
    lower = np.asarray(edges, dtype='f8')
    if lower.ndim != 1 or not len(lower) or not np.isfinite(lower).all() or (lower <= 0).any() or (np.diff(lower) <= 0).any():
        raise ValueError('Weighted area lower edges must be strictly increasing positive numbers')
    models, sources = None, []
    if source != 'grdc':
        if matchup_root is None:
            raise ValueError('Model area requires matchup_root')
        models = {}
        for name in experiments:
            path = Path(matchup_root)/name/f'{obs_product}_station_summary.csv'
            rows = read_rows(path, ('station_id','matchup_status','allocation_area_CaMa',*ALLOCATION_KEYS))
            if any(row.get('matchup_dataset') != dataset or row.get('matchup_experiment') != name for row in rows.values()):
                raise ValueError('Matchup area metadata experiment/dataset mismatch')
            models[name] = rows
            sources.append(dict(path=str(path), sha256=source_digest(path)))
    areas, excluded = resolve_areas(selection, selected, source, models)
    bins, assignments, outside = define_bins(areas, mode='fixed_log', edges=lower)
    classes = {ident: f'A{int(group.split("_")[1])}' for ident, group in assignments.items()}
    excluded.update(outside)
    nominal = [dict(station_id=ident, area_km2=areas.get(ident,{}).get('area_km2',''),
                    area_source=areas.get(ident,{}).get('area_source',source),
                    area_class=classes.get(ident,''), included=ident in classes,
                    exclusion_reason=excluded.get(ident,'')) for ident in selected]
    return dict(assignments=classes, nominal=nominal, area_source=source,
                version='area-class-balanced-v1', implementation_sha256=source_digest(Path(__file__)),
                area_bins=lower.tolist(), inputs=sources,
                definition=LABEL, formula='w_i = 1 / (K * n_k)',
                c3_reference='Unweighted baseline percentile reference; weights applied only after station-level C3')


def population(ids, values, assignments):
    data = np.ma.asarray(values, dtype='f8').filled(np.nan)
    if data.ndim != 1 or len(ids) != len(data) or len(set(ids)) != len(ids):
        raise ValueError('Unique station IDs and equally sized one-dimensional values required')
    eligible = np.array([ident in assignments for ident in ids], dtype=bool) & np.isfinite(data)
    groups = np.array([assignments.get(ident, '') for ident in ids])
    represented, counts = np.unique(groups[eligible], return_counts=True)
    weights = np.zeros(len(ids), dtype='f8')
    diagnostics = []
    for group, count in zip(represented, counts):
        weight = 1. / (len(represented) * int(count))
        weights[eligible & (groups == group)] = weight
        diagnostics.append(dict(area_class=str(group), n_valid=int(count),
            class_total_weight=1./len(represented), station_weight=weight,
            n_represented_classes=len(represented)))
    return eligible, weights, diagnostics


def _valid(values, weights):
    data = np.ma.asarray(values, dtype='f8').filled(np.nan)
    mass = np.ma.asarray(weights, dtype='f8').filled(np.nan)
    if data.ndim != 1 or data.shape != mass.shape:
        raise ValueError('Equally sized one-dimensional values and weights required')
    if not np.isfinite(mass).all() or (mass <= 0).any():
        raise ValueError('Contribution weights must be finite and strictly positive')
    if not np.isfinite(data).all():
        raise ValueError('Select the finite metric population before weighted statistics')
    if len(data):
        try:
            total = math.fsum(mass)
        except OverflowError:
            mass = mass / mass.max()
            total = math.fsum(mass)
        mass = mass / total
    return data, mass


def weighted_mean(values, weights):
    data, mass = _valid(values, weights)
    return float(np.sum(data * mass)) if len(data) else float('nan')


def weighted_ecdf(values, weights):
    data, mass = _valid(values, weights)
    if not len(data):
        return np.array([]), np.array([])
    order = np.argsort(data, kind='stable')
    x, first = np.unique(data[order], return_index=True)
    # Accurately sum tied jumps, then compensate cumulative roundoff. This is
    # significant at exact class/quantile boundaries, e.g. two classes at 50%.
    ordered = mass[order]
    jumps = [math.fsum(ordered[start:stop]) for start,stop in zip(first, [*first[1:],len(ordered)])]
    cumulative = np.empty(len(jumps))
    total = correction = 0.
    for i,jump in enumerate(jumps):
        adjusted = jump - correction
        updated = total + adjusted
        correction = (updated - total) - adjusted
        total = updated
        cumulative[i] = total
    cumulative[-1] = 1.
    return x, cumulative * 100.


def weighted_quantiles(values, weights, quantiles):
    q = np.asarray(quantiles, dtype='f8')
    if not np.isfinite(q).all() or (q < 0).any() or (q > 1).any():
        raise ValueError('Quantiles must lie in 0..1')
    x, probability = weighted_ecdf(values, weights)
    if not len(x):
        return np.full(q.shape, np.nan)
    return x[np.minimum(np.searchsorted(probability / 100., q, side='left'), len(x)-1)]


def weighted_median(values, weights):
    return float(weighted_quantiles(values, weights, .5))


def improvement_fractions(values, weights):
    data, mass = _valid(values, weights)
    return {f'fraction_{name}': float(mass[mask].sum()) if len(data) else float('nan')
            for name, mask in [('improved',data > 0), ('tied',data == 0), ('deteriorated',data < 0)]}
