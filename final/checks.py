"""Post-hoc calibration and subgroup checks on the frozen final predictions.

Reads the saved validation and test predictions (no refitting, no new scoring of
models), joins hotel and arrival month from the raw file by row_id, and writes:
  final/tables/calibration_bins.csv       decile reliability table per window/model
  final/tables/calibration_summary.csv    calibration-in-the-large, slope, intercept, ECE
  final/tables/subgroup_hotel.csv         metrics by hotel
  final/tables/subgroup_month.csv         metrics by arrival month and by booking month
  final/tables/subgroup_lead_time.csv     metrics by lead-time band (plus lead-time-only AUC)
  final/figures/04_calibration.png
  final/figures/05_subgroups.png
Run: python -m final.checks
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'final'
MODELS = ['constant', 'LR', 'RF']
EPS = 1e-15
LEAD_BANDS = [-1, 7, 30, 90, 180, 10_000]
LEAD_LABELS = ['0-7', '8-30', '31-90', '91-180', '>180']


def log_loss(y, p):
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def auc(y, p):
    y = np.asarray(y)
    if y.min() == y.max():
        return np.nan
    r = pd.Series(p).rank().to_numpy()
    n1 = y.sum(); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def logit_fit(x, y, iters=50):
    """Unpenalised logistic regression of y on [1, x] by Newton steps."""
    X = np.column_stack([np.ones_like(x), x])
    b = np.zeros(2)
    for _ in range(iters):
        mu = 1 / (1 + np.exp(-X @ b))
        W = mu * (1 - mu)
        step = np.linalg.solve(X.T @ (X * W[:, None]), X.T @ (y - mu))
        b += step
        if np.abs(step).max() < 1e-10:
            break
    return b


def load():
    raw = pd.read_csv(ROOT / 'data/raw/hotels.csv', usecols=['hotel', 'arrival_date_month', 'lead_time'],
                      keep_default_na=False, low_memory=False)
    raw.insert(0, 'row_id', np.arange(len(raw)))
    frames = []
    for window, f in [('validation', 'validation_predictions.csv'), ('test', 'test_predictions.csv')]:
        d = pd.read_csv(OUT / 'tables' / f).merge(raw, on='row_id', how='left', validate='one_to_one')
        assert d.hotel.notna().all()
        d['window'] = window
        d['booking_month'] = d.booking_date.str[:7]
        d['lead_band'] = pd.cut(d.lead_time, LEAD_BANDS, labels=LEAD_LABELS).astype(str)
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def summarise(g, m):
    y, p = g.is_canceled.to_numpy(), g[f'p_{m}'].to_numpy()
    return dict(n=len(g), events=int(y.sum()), observed_rate=y.mean(), mean_predicted=p.mean(),
                observed_minus_predicted=y.mean() - p.mean(), log_loss=log_loss(y, p),
                brier=float(np.mean((p - y) ** 2)), auc=auc(y, p))


def main():
    d = load()
    bins, summ, hot, mon, lead = [], [], [], [], []
    for (w, g) in d.groupby('window', sort=False):
        y = g.is_canceled.to_numpy()
        for m in ['LR', 'RF']:
            p = g[f'p_{m}'].to_numpy()
            dec = pd.qcut(pd.Series(p).rank(method='first'), 10, labels=False).to_numpy()
            ece = 0.0
            for k in range(10):
                s = dec == k
                bins.append(dict(window=w, model=m, decile=k + 1, n=int(s.sum()), mean_predicted=p[s].mean(),
                                 observed_rate=y[s].mean(), p_min=p[s].min(), p_max=p[s].max()))
                ece += s.mean() * abs(y[s].mean() - p[s].mean())
            lp = np.log(np.clip(p, EPS, 1 - EPS) / np.clip(1 - p, EPS, 1))
            a, b = logit_fit(lp, y)
            summ.append(dict(window=w, model=m, n=len(y), observed_rate=y.mean(), mean_predicted=p.mean(),
                             calibration_intercept=a, calibration_slope=b, ece_deciles=ece,
                             max_abs_decile_gap=max(abs(r['observed_rate'] - r['mean_predicted'])
                                                    for r in bins[-10:])))
        for m in MODELS:
            for h, gg in g.groupby('hotel'):
                hot.append(dict(window=w, model=m, hotel=h, **summarise(gg, m)))
            for k in LEAD_LABELS:
                gg = g[g.lead_band == k]
                lead.append(dict(window=w, model=m, lead_band=k, **summarise(gg, m),
                                 lead_only_auc=auc(gg.is_canceled.to_numpy(), gg.lead_time.to_numpy())))
            for col in ['arrival_date_month', 'booking_month']:
                for k, gg in g.groupby(col):
                    mon.append(dict(window=w, model=m, grouping=col, group=k, **summarise(gg, m)))
    months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
              'September', 'October', 'November', 'December']
    mon = pd.DataFrame(mon)
    mon['order'] = [months.index(k) if c == 'arrival_date_month' else 100 + int(k[:4]) * 12 + int(k[5:])
                    for c, k in zip(mon.grouping, mon.group)]
    mon = mon.sort_values(['window', 'model', 'grouping', 'order']).drop(columns='order')
    tabs = OUT / 'tables'
    pd.DataFrame(bins).round(4).to_csv(tabs / 'calibration_bins.csv', index=False)
    pd.DataFrame(summ).round(4).to_csv(tabs / 'calibration_summary.csv', index=False)
    pd.DataFrame(hot).round(4).to_csv(tabs / 'subgroup_hotel.csv', index=False)
    mon.round(4).to_csv(tabs / 'subgroup_month.csv', index=False)
    lead = pd.DataFrame(lead)
    lead.round(4).to_csv(tabs / 'subgroup_lead_time.csv', index=False)
    figures(pd.DataFrame(bins), mon, lead)


def figures(bins, mon, lead):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    col = {'LR': '#2a6fdb', 'RF': '#d9822b'}
    fig, ax = plt.subplots(1, 2, figsize=(10, 4.4), sharey=True)
    for a, w in zip(ax, ['validation', 'test']):
        a.plot([0, 1], [0, 1], color='#999', lw=1, ls='--')
        for m in ['LR', 'RF']:
            b = bins[(bins.window == w) & (bins.model == m)]
            a.plot(b.mean_predicted, b.observed_rate, 'o-', color=col[m], label=m)
        a.set(title=f'{w.capitalize()} window, deciles of predicted risk', xlabel='Mean predicted probability',
              xlim=(0, 1), ylim=(0, 1))
    ax[0].set_ylabel('Observed cancellation rate'); ax[0].legend()
    fig.tight_layout(); fig.savefig(OUT / 'figures/04_calibration.png', dpi=150); plt.close(fig)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4.4))
    x = range(len(LEAD_LABELS))
    for m in ['LR', 'RF']:
        s_ = lead[(lead.window == 'test') & (lead.model == m)].set_index('lead_band').loc[LEAD_LABELS]
        ax[0].plot(x, s_.auc, 'o-', color=col[m], label=f'{m} AUC within band')
        ax[1].plot(x, s_.mean_predicted, 'o-', color=col[m], label=f'{m} mean predicted')
    ax[0].axhline(0.5, color='#999', lw=1, ls='--')
    ax[1].plot(x, s_.observed_rate, 's-', color='black', label='Observed rate')
    for a in ax:
        a.set_xticks(list(x)); a.set_xticklabels(LEAD_LABELS); a.set_xlabel('Lead time (days)'); a.legend(fontsize=8)
    ax[0].set(title='Test window: ranking within lead-time bands', ylabel='ROC-AUC', ylim=(0.45, 0.75))
    ax[1].set(title='Test window: calibration by lead-time band', ylabel='Cancellation rate')
    fig.tight_layout(); fig.savefig(OUT / 'figures/05_subgroups.png', dpi=150); plt.close(fig)

if __name__ == '__main__':
    main()
