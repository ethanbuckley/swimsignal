"""Offline diagnostics and split-conformal widening for flow intervals."""
import math


def _validate(rows):
    rows = list(rows)
    if not rows:
        raise ValueError('rows must not be empty')
    for row in rows:
        for key in ('observed', 'lower', 'upper'):
            if key not in row or not math.isfinite(row[key]):
                raise ValueError(f'{key} must be finite')
        if row['lower'] > row['upper']:
            raise ValueError('lower must not exceed upper')
    return rows


def conformal_widening(calibration, coverage=0.9):
    """Return nonnegative additive widening from an earlier calibration set.

    Uses the finite-sample split-conformal order statistic. An infinite result
    means the requested coverage cannot be resolved with this sample size.
    """
    rows = _validate(calibration)
    if not 0 < coverage < 1:
        raise ValueError('coverage must be between zero and one')
    scores = sorted(max(r['lower'] - r['observed'], r['observed'] - r['upper'], 0.0) for r in rows)
    rank = math.ceil((len(scores) + 1) * coverage)
    return scores[rank - 1] if rank <= len(scores) else math.inf


def diagnostics(evaluation, widening=0.0, group_key=None):
    """Evaluate fixed widening on later observations, optionally by group."""
    rows = _validate(evaluation)
    if widening < 0 or math.isnan(widening):
        raise ValueError('widening must be nonnegative')
    def summarize(items):
        n = len(items)
        hits = sum(r['lower'] - widening <= r['observed'] <= r['upper'] + widening for r in items)
        return {'n': n, 'covered': hits, 'coverage': hits / n,
                'mean_width': sum(r['upper'] - r['lower'] + 2 * widening for r in items) / n}
    result = {'overall': summarize(rows)}
    if group_key is not None:
        groups = {}
        for r in rows:
            if group_key not in r:
                raise ValueError(f'missing group key: {group_key}')
            groups.setdefault(r[group_key], []).append(r)
        result['groups'] = {group: summarize(items) for group, items in groups.items()}
    return result


def time_split_report(rows, cutoff, coverage=0.9, group_key=None):
    """Calibrate on earlier targets known by cutoff and test on later issues."""
    from datetime import datetime

    def parse(s):
        t = datetime.fromisoformat(s.replace('Z', '+00:00'))
        if t.utcoffset() is None:
            raise ValueError('explicit UTC offset required')
        return t

    boundary = parse(cutoff)
    early, later, seen = [], [], set()
    pending = 0
    for row in rows:
        key = row['forecast_id']
        if not key or key in seen:
            raise ValueError('missing or duplicate forecast id')
        seen.add(key)
        issue, target, known = (parse(row[k]) for k in ('issued_at', 'target_at', 'observed_at'))
        if not issue < target <= known:
            raise ValueError('invalid forecast or observation chronology')
        if known <= boundary:
            early.append(row)
        elif issue >= boundary:
            later.append(row)
        else:
            pending += 1
    q = conformal_widening(early, coverage)
    if not math.isfinite(q):
        raise ValueError('too few calibration rows')
    return {'n_calibration': len(early), 'excluded_crossing_cutoff': pending,
            'widening': q, 'baseline': diagnostics(later, 0, group_key),
            'adjusted': diagnostics(later, q, group_key)}


def high_flow_diagnostics(calibration, evaluation, widening=0.0, gauge_key='gauge',
                          quantile=0.9, thresholds=None, prediction_key='prediction'):
    """Describe later high-flow cases using per-gauge calibration thresholds.

    Bias is prediction minus observation. Quantiles use the nearest-rank rule;
    fixed thresholds, when provided, must have been chosen before evaluation.
    Rows with missing or unseen gauges are counted separately and excluded.
    """
    early, later = _validate(calibration), _validate(evaluation)
    if not 0 < quantile <= 1 or widening < 0 or not math.isfinite(widening):
        raise ValueError('invalid quantile or widening')
    if thresholds is None:
        values = {}
        for row in early:
            gauge = row.get(gauge_key)
            if gauge is not None:
                values.setdefault(gauge, []).append(row['observed'])
        thresholds = {g: sorted(v)[math.ceil(quantile * len(v)) - 1] for g, v in values.items()}
    else:
        thresholds = dict(thresholds)
        if any(not math.isfinite(v) for v in thresholds.values()):
            raise ValueError('thresholds must be finite')
    buckets = {'peak': [], 'other': []}
    missing = unseen = 0
    for row in later:
        gauge = row.get(gauge_key)
        if gauge is None:
            missing += 1
            continue
        if gauge not in thresholds:
            unseen += 1
            continue
        if prediction_key not in row or not math.isfinite(row[prediction_key]):
            raise ValueError('prediction must be finite')
        buckets['peak' if row['observed'] >= thresholds[gauge] else 'other'].append(row)
    def summary(items):
        n = len(items)
        covered = sum(r['lower'] - widening <= r['observed'] <= r['upper'] + widening for r in items)
        return {'n': n, 'covered': covered, 'coverage': covered / n if n else None,
                'mean_signed_bias': sum(r[prediction_key] - r['observed'] for r in items) / n if n else None}
    return {'thresholds': thresholds, 'peak': summary(buckets['peak']),
            'other': summary(buckets['other']), 'missing_gauge': missing, 'unseen_gauge': unseen}
