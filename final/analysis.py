"""Chronological hotel-cancellation experiment.

Fit on earlier bookings, tune on the validation window, freeze the settings, then score the
test window once (see final/test_eval.py). The test window is never read in this module's run().
"""
import calendar
import hashlib
import json
import platform
import warnings
from pathlib import Path

import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from src.utils import derive_dates, verify_source

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'final'
SEED = 507
TRAIN_START = pd.Timestamp('2015-07-01')
FIT_ORIGIN = pd.Timestamp('2016-07-01')
VAL_END = pd.Timestamp('2017-01-01')
TEST_END = pd.Timestamp('2017-06-01')
OBS_END = pd.Timestamp('2017-10-01')
RAW_NUMERIC = ['lead_time','stays_in_weekend_nights','stays_in_week_nights','adults','children','babies']
RAW_CATEGORICAL = ['hotel','meal','market_segment','distribution_channel','reserved_room_type']
NUMERIC = RAW_NUMERIC + ['arrival_month_sin','arrival_month_cos']
RAW_FEATURES = RAW_NUMERIC + RAW_CATEGORICAL + ['arrival_date_month']
LR_GRID = [0.1, 1.0, 10.0]
RF_GRID = [(depth, leaf) for depth in (5, 10, 20) for leaf in (10, 50)]


def calendar_features(d):
    """Derive both month cycles from one raw feature, including after permutation."""
    d = d.copy()
    month = d.arrival_date_month.map({m: i for i, m in enumerate(calendar.month_name) if m})
    if month.isna().any():
        raise ValueError('Invalid arrival month')
    d['arrival_month_sin'] = np.sin(2*np.pi*month/12)
    d['arrival_month_cos'] = np.cos(2*np.pi*month/12)
    return d


def maturity_reasons(d, cutoff):
    """Mutually exclusive taxonomy of label availability at a cutoff date."""
    cutoff = pd.Timestamp(cutoff)
    missing = d[['booking_date','status_date','planned_departure']].isna().any(axis=1)
    inconsistent = d.status_date.lt(d.booking_date)
    status = d.status_date.lt(cutoff)
    departure = d.planned_departure.lt(cutoff)
    return pd.Series(np.select([
        missing, inconsistent, status & departure, status & ~departure, ~status & departure],
        ['missing_date','date_inconsistent','retained_both','canceled_stay_pending',
         'departure_passed_status_pending'], default='both_pending'), index=d.index)


def eligible(d, cutoff):
    """Planned stay over (and status recorded) before the cutoff; depends on dates only."""
    return maturity_reasons(d, cutoff).eq('retained_both')


def select_training(d):
    window = d.booking_date.ge(TRAIN_START) & d.booking_date.lt(FIT_ORIGIN)
    return d.loc[window & eligible(d, FIT_ORIGIN)].copy()


def validation_cohort(d):
    """All validation-window bookings, labels read at the observation endpoint."""
    c = d.loc[d.booking_date.ge(FIT_ORIGIN) & d.booking_date.lt(VAL_END)]
    return c.loc[eligible(c, OBS_END)].copy()


def test_cohort(d):
    c = d.loc[d.booking_date.ge(VAL_END) & d.booking_date.lt(TEST_END)]
    return c.loc[eligible(c, OBS_END)].copy()


def build_model(kind, features=None, C=1.0, max_depth=10, min_samples_leaf=10):
    features = RAW_FEATURES if features is None else features
    if features != RAW_FEATURES:
        raise ValueError('Only the twelve approved original features may be used')
    prep = ColumnTransformer([
        ('numeric', Pipeline([('impute', SimpleImputer(strategy='median', add_indicator=True)),
                              ('scale', StandardScaler())]), NUMERIC),
        ('categorical', Pipeline([('impute', SimpleImputer(strategy='constant', fill_value='Unknown')),
                                  ('encode', OneHotEncoder(handle_unknown='ignore'))]), RAW_CATEGORICAL)])
    if kind == 'LR':
        model = LogisticRegression(C=C, solver='lbfgs', max_iter=3000, random_state=SEED)
    elif kind == 'RF':
        model = RandomForestClassifier(n_estimators=100, max_depth=max_depth, min_samples_leaf=min_samples_leaf,
                                       max_features='sqrt', random_state=SEED, n_jobs=1)
    else:
        raise ValueError(kind)
    return Pipeline([('calendar', FunctionTransformer(calendar_features)), ('preprocess', prep), ('model', model)])


def save_table(df, name):
    df.to_csv(OUT/'tables'/name, index=False)
    return df


def id_hash(d):
    return hashlib.sha256(np.asarray(d.row_id, dtype='<i8').tobytes()).hexdigest()


def scores(y, p):
    h = np.asarray(p) >= .5
    return dict(n=len(y), events=int(y.sum()), rate=float(y.mean()), threshold=.5,
                log_loss=float(log_loss(y, p, labels=[0, 1])), auc=float(roc_auc_score(y, p)),
                precision=float(precision_score(y, h, zero_division=0)),
                recall=float(recall_score(y, h, zero_division=0)), predicted_positive=int(h.sum()))


def load_all(write=False):
    """All 119,390 bookings with derived dates and a stable row_id."""
    verify_source(ROOT/'data/raw/hotels.csv')
    raw = pd.read_csv(ROOT/'data/raw/hotels.csv', keep_default_na=False, low_memory=False)
    assert raw.shape == (119390, 32)
    if write:
        tokens = []
        for c in raw:
            z = raw[c].astype(str)
            tokens.append(dict(feature=c, NULL=int(z.eq('NULL').sum()), NA=int(z.eq('NA').sum()), empty=int(z.eq('').sum())))
        save_table(pd.DataFrame(tokens), 'raw_tokens.csv')
        (OUT/'tables/source_metadata.json').write_text(json.dumps(dict(
            rows=len(raw), columns=len(raw.columns), hotel_counts=raw.hotel.value_counts().to_dict(),
            arrival_min='2015-07-01', arrival_max='2017-08-31',
            sha256=hashlib.sha256((ROOT/'data/raw/hotels.csv').read_bytes()).hexdigest()), indent=2))
    d = derive_dates(raw)
    d.insert(0, 'row_id', np.arange(len(d)))
    d['children'] = pd.to_numeric(d.children.replace({'NA': np.nan, 'NULL': np.nan, '': np.nan}))
    for c in ['agent', 'company']:
        d[c] = d[c].replace({'NULL': 'Not_applicable', 'NA': 'Unknown', '': 'Unknown'}).astype(str)
    d['country'] = d.country.replace({'NULL': 'Unknown', 'NA': 'Unknown', '': 'Unknown'})
    assert d.is_canceled.eq(d.reservation_status.isin(['Canceled', 'No-Show']).astype(int)).all()
    return d


def load_development(write=False):
    """Training and validation windows only; test-window bookings are dropped here."""
    d = load_all(write)
    return d.loc[d.booking_date.ge(TRAIN_START) & d.booking_date.lt(VAL_END)].copy()


def audit_rules(d):
    """Counts of label availability for the training and validation windows."""
    rules, reasons, follow = [], [], []
    for part, start, end in [('train', TRAIN_START, FIT_ORIGIN), ('validation', FIT_ORIGIN, VAL_END)]:
        g = d.loc[d.booking_date.ge(start) & d.booking_date.lt(end)]
        r = maturity_reasons(g, end)
        for label in ['retained_both', 'canceled_stay_pending', 'departure_passed_status_pending',
                      'both_pending', 'date_inconsistent', 'missing_date']:
            z = g.loc[r.eq(label)]
            reasons.append(dict(partition=part, reason=label, n=len(z), events=int(z.is_canceled.sum()),
                                rate=float(z.is_canceled.mean()), canceled=int(z.reservation_status.eq('Canceled').sum()),
                                no_show=int(z.reservation_status.eq('No-Show').sum()),
                                completed=int(z.reservation_status.eq('Check-Out').sum()),
                                median_lead=float(z.lead_time.median())))
        specs = [('all_candidates', end, False), ('both_dates', end, True)]
        if part == 'validation':
            specs += [('delayed_sep_both', '2017-09-01', True), ('delayed_oct_both', OBS_END, True)]
        for name, cutoff, rule in specs:
            z = g.loc[eligible(g, cutoff)] if rule else g
            rules.append(dict(partition=part, rule=name, observation_end=str(pd.Timestamp(cutoff).date()),
                              n=len(z), excluded=len(g)-len(z), events=int(z.is_canceled.sum()),
                              rate=float(z.is_canceled.mean()), median_lead=float(z.lead_time.median()),
                              canceled=int(z.reservation_status.eq('Canceled').sum()),
                              no_show=int(z.reservation_status.eq('No-Show').sum()),
                              completed=int(z.reservation_status.eq('Check-Out').sum())))
        cutoff = FIT_ORIGIN if part == 'train' else OBS_END
        z = g.loc[(g.booking_date+pd.Timedelta(days=180)).lt(cutoff) & g.status_date.ge(g.booking_date)]
        within = z.is_canceled.eq(1) & z.status_date.le(z.booking_date+pd.Timedelta(days=180))
        follow.append(dict(partition=part, followup_days=180, observation_end=str(cutoff.date()),
                           candidates=len(g), eligible_n=len(z), excluded=len(g)-len(z),
                           events_within_180=int(within.sum()), rate_within_180=float(within.mean()),
                           eventual_events=int(z.is_canceled.sum()), eventual_rate=float(z.is_canceled.mean()),
                           later_events=int((z.is_canceled.eq(1) & ~within).sum())))
    save_table(pd.DataFrame(reasons), 'exclusive_reasons.csv')
    save_table(pd.DataFrame(rules), 'cohort_rules.csv')
    save_table(pd.DataFrame(follow), 'fixed_180_day_diagnostic.csv')


def feature_audit():
    raw = pd.read_csv(ROOT/'data/raw/hotels.csv', nrows=0).columns
    rows = []
    for c in raw:
        if c in RAW_FEATURES:
            use = 'primary'
            reason = 'Stable hotel identity' if c == 'hotel' else 'Plausible booking field; the near-arrival snapshot may reflect amendments'
        elif c == 'is_canceled':
            use, reason = 'target', 'Cancellation and no-show combined'
        elif c in ['reservation_status', 'reservation_status_date']:
            use, reason = 'label audit only', 'Outcome or terminal-status time; never a predictor'
        elif c in ['booking_changes', 'assigned_room_type', 'days_in_waiting_list', 'deposit_type', 'adr']:
            use = 'exclude'
            reason = {'booking_changes': 'Amendments accumulate until check-in or cancellation',
                      'assigned_room_type': 'Operational assignment may follow the booking',
                      'days_in_waiting_list': 'Elapsed time until confirmation',
                      'deposit_type': 'Computed from transactions before arrival or cancellation, not the initial policy',
                      'adr': 'Lodging transactions divided by nights, not a certified initial quote'}[c]
        elif c in ['previous_cancellations', 'previous_bookings_not_canceled']:
            use, reason = 'exclude', 'Earlier bookings can resolve after the current booking is created; as-of history unavailable'
        elif c == 'is_repeated_guest':
            use, reason = 'exclude', 'Customer-profile flag; availability at reservation entry cannot be verified'
        elif c == 'country':
            use, reason = 'exclude', 'The paper warns nationality may be corrected only at check-in'
        elif c in ['agent', 'company']:
            use, reason = 'exclude', 'Anonymized IDs, omitted for parsimony; NULL means not applicable'
        elif c == 'customer_type':
            use, reason = 'exclude', 'Group or contract linkage plausible; original entry snapshot unavailable'
        elif c in ['required_car_parking_spaces', 'total_of_special_requests']:
            use, reason = 'exclude', 'Requests may be added after creation'
        else:
            use, reason = 'date construction only', 'Year and day rebuild the dates; week is redundant; month is encoded as sine and cosine'
        rows.append(dict(feature=c, use=use, reason=reason, source='Antonio et al. 2019, Table 1 and Section 2'))
    save_table(pd.DataFrame(rows), 'feature_availability.csv')


def training_rows_by_lead_time(d):
    """Cancellation rate of the kept training rows by lead time, against the rate once every outcome is known."""
    c = d.loc[d.booking_date.ge(TRAIN_START) & d.booking_date.lt(FIT_ORIGIN)]
    bucket = pd.cut(c.lead_time, [-1, 7, 30, 90, 180, 10000], labels=['0-7', '8-30', '31-90', '91-180', '>180'])
    kept = eligible(c, FIT_ORIGIN)
    rows = []
    for b in bucket.cat.categories:
        z = bucket.eq(b)
        rows.append(dict(lead_time_days=b, all_bookings=int(z.sum()), all_rate=float(c.is_canceled[z].mean()),
                         kept_n=int((z & kept).sum()), kept_rate=float(c.is_canceled[z & kept].mean())))
    rows.append(dict(lead_time_days='all', all_bookings=len(c), all_rate=float(c.is_canceled.mean()),
                     kept_n=int(kept.sum()), kept_rate=float(c.is_canceled[kept].mean())))
    return save_table(pd.DataFrame(rows), 'training_rows_by_lead_time.csv')


def coefficient_table(model):
    prep = model.named_steps['preprocess']
    coefs = model.named_steps['model'].coef_[0]
    save_table(pd.DataFrame({'encoded_feature': prep.get_feature_names_out(), 'coefficient': coefs}),
               'lr_encoded_coefficients.csv')
    scale = prep.named_transformers_['numeric'].named_steps['scale']
    rows = [dict(feature=c, comparison='per training SD', reference='', coefficient=float(coefs[i]),
                 odds_ratio=float(np.exp(coefs[i])), training_sd=float(scale.scale_[i]))
            for i, c in enumerate(NUMERIC)]
    enc = prep.named_transformers_['categorical'].named_steps['encode']
    references = {'hotel': 'City Hotel', 'meal': 'BB', 'market_segment': 'Online TA',
                  'distribution_channel': 'TA/TO', 'reserved_room_type': 'A'}
    offset = len(prep.named_transformers_['numeric'].get_feature_names_out(NUMERIC))
    for c, levels in zip(RAW_CATEGORICAL, enc.categories_):
        block = coefs[offset:offset+len(levels)]
        j = list(levels).index(references[c])
        for k, level in enumerate(levels):
            if k != j:
                diff = float(block[k]-block[j])
                rows.append(dict(feature=c, comparison=str(level), reference=references[c], coefficient=diff,
                                 odds_ratio=float(np.exp(diff)), training_sd=np.nan))
        offset += len(levels)
    return save_table(pd.DataFrame(rows), 'lr_interpretation.csv')


def tune_and_fit(d):
    """Train on the planned-departure rule, tune on validation, freeze, save validation outputs."""
    tr, va = select_training(d), validation_cohort(d)
    assert len(tr) == 39865 and len(va) == 26572
    assert tr.planned_departure.lt(FIT_ORIGIN).all() and set(tr.row_id).isdisjoint(va.row_id)
    y = va.is_canceled
    grid, fits = [], {}
    candidates = [('LR', dict(C=C)) for C in LR_GRID] + \
                 [('RF', dict(max_depth=depth, min_samples_leaf=leaf)) for depth, leaf in RF_GRID]
    for kind, params in candidates:
        print('Tuning', kind, params, flush=True)
        with warnings.catch_warnings():
            warnings.simplefilter('error', ConvergenceWarning)
            model = build_model(kind, **params).fit(tr[RAW_FEATURES], tr.is_canceled)
        s = scores(y, model.predict_proba(va[RAW_FEATURES])[:, 1])
        grid.append(dict(model=kind, C=params.get('C', np.nan), max_depth=params.get('max_depth', np.nan),
                         min_samples_leaf=params.get('min_samples_leaf', np.nan), train_n=len(tr),
                         log_loss=s['log_loss'], auc=s['auc']))
        fits[len(grid)-1] = model
    grid = pd.DataFrame(grid)
    best = grid.groupby('model').log_loss.idxmin()
    grid['selected'] = grid.index.isin(best.values)
    save_table(grid, 'tuning_grid.csv')
    final = {k: fits[int(best[k])] for k in ['LR', 'RF']}
    chosen = {k: grid.loc[int(best[k])].dropna().drop(['model', 'train_n', 'log_loss', 'auc', 'selected']).to_dict()
              for k in ['LR', 'RF']}
    chosen = {k: {p: (int(v) if p != 'C' else float(v)) for p, v in vals.items()} for k, vals in chosen.items()}

    pred = va[['row_id', 'booking_date', 'is_canceled']].copy()
    pred['p_constant'] = tr.is_canceled.mean()
    for name, model in [('LR', final['LR']), ('RF', final['RF'])]:
        pred['p_'+name] = model.predict_proba(va[RAW_FEATURES])[:, 1]
    pred.to_csv(OUT/'tables/validation_predictions.csv', index=False)
    rows = []
    for name in ['constant', 'LR', 'RF']:
        rows.append(dict(model=name, train_n=len(tr), train_id_sha256=id_hash(tr), eval_id_sha256=id_hash(va),
                         **scores(y, pred['p_'+name])))
    metrics = save_table(pd.DataFrame(rows), 'model_metrics.csv')
    for name, model in final.items():
        joblib.dump(model, OUT/'models'/f'{name}.joblib')
    pd.concat([tr[['row_id']].assign(role='train'), va[['row_id']].assign(role='validation')]).to_csv(OUT/'tables/model_row_manifest.csv', index=False)
    save_table(pd.DataFrame([dict(feature=c, train_missing=int(tr[c].isna().sum()),
                                  validation_missing=int(va[c].isna().sum())) for c in RAW_FEATURES]),
               'model_missingness.csv')
    save_table(pd.DataFrame({'feature': RAW_NUMERIC, 'mean': tr[RAW_NUMERIC].mean().values,
                             'sd': tr[RAW_NUMERIC].std(ddof=0).values, 'median': tr[RAW_NUMERIC].median().values}),
               'training_numeric_summary.csv')
    for name in ['LR', 'RF']:
        print('Permutation importance, 5 repeats:', name, flush=True)
        imp = permutation_importance(final[name], va[RAW_FEATURES], y, n_repeats=5, random_state=SEED,
                                     scoring='neg_log_loss', n_jobs=1)
        table = pd.DataFrame({'feature': RAW_FEATURES, 'mean_increase_log_loss': imp.importances_mean,
                              'sd_across_5_shuffles': imp.importances_std})
        for r in range(5):
            table[f'repeat_{r+1}'] = imp.importances[:, r]
        save_table(table.sort_values('mean_increase_log_loss', ascending=False), f'permutation_{name}.csv')
    coefficient_table(final['LR'])
    (OUT/'tables/selected_settings.json').write_text(json.dumps(dict(
        selected=chosen, selection_rule='lowest validation Log Loss within each model family',
        fit_origin=str(FIT_ORIGIN.date()), observation_end=str(OBS_END.date()), seed=SEED,
        training_prior=float(tr.is_canceled.mean()), train_ids_sha256=id_hash(tr), validation_ids_sha256=id_hash(va),
        features=RAW_FEATURES, protocol_sha256=hashlib.sha256((OUT/'PROTOCOL.md').read_bytes()).hexdigest()), indent=2))
    return metrics, grid


def figures():
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False, 'savefig.dpi': 180})
    colors = ['#64748b', '#187e8d', '#ca6b39']
    z = pd.read_csv(OUT/'tables/exclusive_reasons.csv').query("partition == 'validation'").set_index('reason')
    fig, ax = plt.subplots(figsize=(7.8, 2.7))
    keys = ['retained_both', 'canceled_stay_pending', 'both_pending']
    labels = ['Stay over by Jan 1 (kept)', 'Canceled, stay after Jan 1', 'Status unresolved at Jan 1']
    counts = z.loc[keys, 'n'].to_numpy()
    ax.barh(labels[::-1], counts[::-1], color=[colors[0], colors[2], colors[1]])
    for i, n in enumerate(counts[::-1]):
        ax.text(n+150, i, f'{n:,}', va='center')
    ax.set(xlim=(0, 16500), xlabel='Validation-window bookings',
           title='If validation labels were read on Jan 1, 12,484 of 26,572 would be dropped')
    fig.tight_layout(); fig.savefig(OUT/'figures/01_exclusion_reasons.png'); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.4))
    for ax, name in zip(axes, ['LR', 'RF']):
        t = pd.read_csv(OUT/f'tables/permutation_{name}.csv').head(7).iloc[::-1]
        ax.barh(t.feature, t.mean_increase_log_loss, xerr=t.sd_across_5_shuffles,
                color=colors[1 if name == 'LR' else 2], capsize=2)
        ax.axvline(0, color='gray', lw=.7)
        ax.set(title={'LR': 'Logistic regression', 'RF': 'Random forest'}[name], xlabel='Increase in validation Log Loss')
    fig.suptitle('Permutation importance of original features (5 shuffles)', fontsize=12)
    fig.tight_layout(); fig.savefig(OUT/'figures/02_permutation_importance.png'); plt.close(fig)

    val = pd.read_csv(OUT/'tables/model_metrics.csv').set_index('model')
    test = pd.read_csv(OUT/'tables/test_metrics.csv').set_index('model')
    names = ['constant', 'LR', 'RF']
    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.0))
    for ax, metric, title in zip(axes, ['log_loss', 'auc'], ['Log Loss (lower is better)', 'ROC-AUC (higher is better)']):
        x = np.arange(len(names))
        ax.bar(x-.2, [val.loc[n, metric] for n in names], .4, color=colors[1], label='Validation (development)')
        ax.bar(x+.2, [test.loc[n, metric] for n in names], .4, color=colors[2], label='Test (final)')
        for i, n in enumerate(names):
            ax.text(i-.2, val.loc[n, metric]+.01, f'{val.loc[n, metric]:.3f}', ha='center', fontsize=7.5)
            ax.text(i+.2, test.loc[n, metric]+.01, f'{test.loc[n, metric]:.3f}', ha='center', fontsize=7.5)
        ax.set_xticks(x, ['Constant', 'Logistic', 'Random forest'])
        ax.set(title=title, ylim=(0, 1.0))
    axes[0].legend(fontsize=7.5, loc='lower left')
    fig.tight_layout(); fig.savefig(OUT/'figures/03_model_comparison.png'); plt.close(fig)


def verify_sample_identity(d, predictions):
    """Rebuild the expected populations from raw records, independently of saved predictions."""
    tr = select_training(d)
    va = validation_cohort(d.loc[d.booking_date.lt(VAL_END)])
    assert predictions.row_id.tolist() == va.row_id.tolist(), 'Validation IDs or ordering changed'
    assert np.array_equal(predictions.is_canceled.to_numpy(), va.is_canceled.to_numpy()), 'Saved labels changed'
    assert pd.to_datetime(predictions.booking_date).tolist() == va.booking_date.tolist(), 'Saved booking dates changed'
    return tr, va


def verify():
    r = pd.read_csv(OUT/'tables/exclusive_reasons.csv')
    assert r.groupby('partition').n.sum().to_dict() == {'train': 57475, 'validation': 26572}
    v = r[r.partition.eq('validation')].set_index('reason')
    assert v.loc['canceled_stay_pending', 'n'] == 4080 and v.loc['both_pending', 'n'] == 8404
    d = load_all()
    pred = pd.read_csv(OUT/'tables/validation_predictions.csv')
    tr, va = verify_sample_identity(d, pred)
    va = va.reset_index(drop=True)
    manifest = pd.read_csv(OUT/'tables/model_row_manifest.csv')
    expected = pd.concat([tr[['row_id']].assign(role='train'), va[['row_id']].assign(role='validation')], ignore_index=True)
    pd.testing.assert_frame_equal(manifest, expected)
    m = pd.read_csv(OUT/'tables/model_metrics.csv')
    assert set(m.model) == {'constant', 'LR', 'RF'}
    for _, row in m.iterrows():
        assert row.train_n == len(tr) and row.train_id_sha256 == id_hash(tr) and row.eval_id_sha256 == id_hash(va)
        actual = scores(va.is_canceled, pred['p_'+row.model])
        assert all(np.isclose(row[k], x, atol=1e-12) for k, x in actual.items())
    assert m.train_id_sha256.nunique() == 1
    assert np.allclose(pred.p_constant, tr.is_canceled.mean())
    assert va.booking_date.ge(FIT_ORIGIN).all() and va.booking_date.lt(VAL_END).all() and len(va) == 26572
    assert tr.planned_departure.lt(FIT_ORIGIN).all() and set(tr.row_id).isdisjoint(va.row_id)

    grid = pd.read_csv(OUT/'tables/tuning_grid.csv')
    settings = json.loads((OUT/'tables/selected_settings.json').read_text())
    for kind in ['LR', 'RF']:
        g = grid[grid.model == kind]
        top = g.loc[g.log_loss.idxmin()]
        assert g.selected.sum() == 1 and bool(top.selected)
        fitted = joblib.load(OUT/'models'/f'{kind}.joblib')
        params = fitted.named_steps['model'].get_params()
        for p, val in settings['selected'][kind].items():
            assert params[p] == val, (kind, p)
        assert np.allclose(fitted.predict_proba(va[RAW_FEATURES])[:, 1], pred['p_'+kind], atol=1e-12)
        z = pd.read_csv(OUT/f'tables/permutation_{kind}.csv')
        assert set(z.feature) == set(RAW_FEATURES) and len(z) == 12
        assert np.allclose(z[[f'repeat_{i}' for i in range(1, 6)]].mean(axis=1), z.mean_increase_log_loss)

    # Test: frozen settings, independent cohort rebuild, recomputed scores.
    assert settings['protocol_sha256'] == hashlib.sha256((OUT/'PROTOCOL.md').read_bytes()).hexdigest()
    tp = pd.read_csv(OUT/'tables/test_predictions.csv')
    te = test_cohort(d)
    assert tp.row_id.tolist() == te.row_id.tolist() and np.array_equal(tp.is_canceled.to_numpy(), te.is_canceled.to_numpy())
    assert te.booking_date.min() >= VAL_END and te.booking_date.max() < TEST_END
    assert set(te.row_id).isdisjoint(tr.row_id) and set(te.row_id).isdisjoint(va.row_id)
    tm = pd.read_csv(OUT/'tables/test_metrics.csv')
    assert set(tm.model) == {'constant', 'LR', 'RF'}
    for _, row in tm.iterrows():
        actual = scores(te.is_canceled, tp['p_'+row.model])
        assert all(np.isclose(row[k], x, atol=1e-12) for k, x in actual.items())
    assert np.allclose(tp.p_constant, settings['training_prior'])
    for kind in ['LR', 'RF']:
        fitted = joblib.load(OUT/'models'/f'{kind}.joblib')
        assert np.allclose(fitted.predict_proba(te[RAW_FEATURES])[:, 1], tp['p_'+kind], atol=1e-12)

    record = dict(status='PASS', counts_reconciled=True, validation_and_test_scores_recomputed=True, shared_model_samples_verified=True,
                  settings_frozen_before_test=True, original_columns_covered=int(len(pd.read_csv(OUT/'tables/feature_availability.csv'))))
    (OUT/'tables/verification.json').write_text(json.dumps(record, indent=2))
    return record


def run():
    """Audit, tune on validation, freeze. The test window is not read here."""
    for name in ['tables', 'figures', 'models', 'deliverables']:
        (OUT/name).mkdir(exist_ok=True)
    (OUT/'tables/environment.json').write_text(json.dumps(dict(
        python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, sklearn=sklearn.__version__,
        scipy=scipy.__version__, matplotlib=matplotlib.__version__, joblib=joblib.__version__), indent=2))
    d = load_development(write=True)
    audit_rules(d); feature_audit(); training_rows_by_lead_time(d)
    metrics, grid = tune_and_fit(d)
    print(grid.round(4).to_string(index=False))
    print(metrics[['model', 'train_n', 'n', 'log_loss', 'auc', 'precision', 'recall']].round(4).to_string(index=False))
    return metrics
