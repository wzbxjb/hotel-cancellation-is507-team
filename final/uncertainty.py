"""Week-block bootstrap of score differences, computed from saved predictions.

No model is refit. Booking weeks are resampled with replacement and all models stay paired.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import log_loss, roc_auc_score

from final.analysis import OUT, SEED, load_all, save_table, validation_cohort, test_cohort, VAL_END

REPLICATES = 2000


def week_clusters(booking_date):
    """Index arrays, one per booking week."""
    weeks = pd.Series(booking_date).dt.to_period('W').astype(str).to_numpy()
    return [np.flatnonzero(weeks == w) for w in sorted(set(weeks))]


def paired_week_bootstrap(y, preds, clusters, comparisons, replicates=REPLICATES, seed=SEED):
    """Point estimate and 95% percentile interval of metric(a) - metric(b), pairs given as (name, a, b, metric)."""
    y = np.asarray(y)
    metric = {'log_loss': lambda t, p: log_loss(t, p, labels=[0, 1]), 'auc': roc_auc_score}
    rng = np.random.default_rng(seed)
    draws = {(name, m): [] for name, _, _, m in comparisons}
    for _ in range(replicates):
        pick = np.concatenate([clusters[i] for i in rng.integers(0, len(clusters), len(clusters))])
        for name, a, b, m in comparisons:
            draws[(name, m)].append(metric[m](y[pick], preds[a][pick]) - metric[m](y[pick], preds[b][pick]))
    rows = []
    for name, a, b, m in comparisons:
        point = metric[m](y, preds[a]) - metric[m](y, preds[b])
        lo, hi = np.percentile(draws[(name, m)], [2.5, 97.5])
        rows.append(dict(comparison=name, metric=m, point_estimate=float(point), lower_2_5=float(lo),
                         upper_97_5=float(hi), replicates=replicates, week_blocks=len(clusters),
                         excludes_zero=bool(lo > 0 or hi < 0)))
    return pd.DataFrame(rows)


MAIN = [('RF minus LR', 'RF', 'LR', 'log_loss'), ('RF minus LR', 'RF', 'LR', 'auc'),
        ('LR minus constant', 'LR', 'constant', 'log_loss'), ('RF minus constant', 'RF', 'constant', 'log_loss')]


def run():
    d = load_all()
    out = []
    for cohort, file, expected in [('validation', 'validation_predictions.csv', validation_cohort(d.loc[d.booking_date.lt(VAL_END)])),
                                   ('test', 'test_predictions.csv', test_cohort(d))]:
        pred = pd.read_csv(OUT/'tables'/file, parse_dates=['booking_date'])
        assert pred.row_id.tolist() == expected.row_id.tolist(), f'{cohort} predictions do not match the cohort'
        preds = {c[2:]: pred[c].to_numpy() for c in pred if c.startswith('p_')}
        t = paired_week_bootstrap(pred.is_canceled, preds, week_clusters(pred.booking_date), MAIN)
        out.append(t.assign(cohort=cohort))
    boot = save_table(pd.concat(out, ignore_index=True)[['cohort', 'comparison', 'metric', 'point_estimate',
                                                         'lower_2_5', 'upper_97_5', 'excludes_zero',
                                                         'replicates', 'week_blocks']], 'bootstrap_model_differences.csv')
    print(boot.round(4).to_string(index=False))
    return boot


if __name__ == '__main__':
    run()
