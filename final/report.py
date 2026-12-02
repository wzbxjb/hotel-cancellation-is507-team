"""Build the report (PDF and text copy) and the talk outline from the saved tables."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'final'
MAX_PAGES = 5


def load():
    t = OUT/'tables'
    x = dict(
        val=pd.read_csv(t/'model_metrics.csv').set_index('model'),
        test=pd.read_csv(t/'test_metrics.csv').set_index('model'),
        grid=pd.read_csv(t/'tuning_grid.csv'),
        boot=pd.read_csv(t/'bootstrap_model_differences.csv'),
        lead=pd.read_csv(t/'training_rows_by_lead_time.csv').set_index('lead_time_days'),
        rules=pd.read_csv(t/'cohort_rules.csv').set_index(['partition', 'rule']),
        reasons=pd.read_csv(t/'exclusive_reasons.csv').set_index(['partition', 'reason']),
        follow=pd.read_csv(t/'fixed_180_day_diagnostic.csv').set_index('partition'),
        test_counts=pd.read_csv(t/'test_cohort_counts.csv').set_index('reason'),
        lrimp=pd.read_csv(t/'permutation_LR.csv').set_index('feature'),
        rfimp=pd.read_csv(t/'permutation_RF.csv').set_index('feature'),
        coef=pd.read_csv(t/'lr_interpretation.csv'),
        settings=json.loads((t/'selected_settings.json').read_text()),
        calib=pd.read_csv(t/'calibration_summary.csv').set_index(['window', 'model']),
        cbins=pd.read_csv(t/'calibration_bins.csv'),
        hotel=pd.read_csv(t/'subgroup_hotel.csv'),
        leadsub=pd.read_csv(t/'subgroup_lead_time.csv'),
        month=pd.read_csv(t/'subgroup_month.csv'),
        mid=pd.read_csv(ROOT/'tables/final_test_metrics.csv').set_index('model'),
        mid_meta=json.loads((ROOT/'tables/final_test_results.json').read_text()))
    return x


def diff(x, cohort, comparison, metric):
    r = x['boot'].query('cohort == @cohort and comparison == @comparison and metric == @metric').iloc[0]
    return r


def fmt_diff(r, digits=4):
    return f'{r.point_estimate:+.{digits}f} [{r.lower_2_5:+.{digits}f}, {r.upper_97_5:+.{digits}f}]'


def build():
    x = load()
    val, test, lead, rules, reasons, follow, settings = (x[k] for k in ['val', 'test', 'lead', 'rules', 'reasons', 'follow', 'settings'])
    sel = settings['selected']
    styles = getSampleStyleSheet()
    ink = colors.HexColor('#20313d')
    styles.add(ParagraphStyle(name='Body', fontName='Helvetica', fontSize=9.2, leading=12.4, spaceAfter=6, textColor=ink))
    styles.add(ParagraphStyle(name='TitleF', fontName='Helvetica-Bold', fontSize=20, leading=24, spaceAfter=6, textColor=colors.HexColor('#153c48')))
    styles.add(ParagraphStyle(name='Head', fontName='Helvetica-Bold', fontSize=12.5, leading=15, spaceBefore=6, spaceAfter=6, keepWithNext=1, textColor=colors.HexColor('#153c48')))
    styles.add(ParagraphStyle(name='Small', fontName='Helvetica', fontSize=8, leading=10.2, spaceAfter=4, textColor=colors.HexColor('#4a5962')))
    styles.add(ParagraphStyle(name='Cell', fontName='Helvetica', fontSize=8.2, leading=10.2, textColor=ink))
    story, md = [], []
    width = A4[0]-94

    def p(text, small=False):
        story.append(Paragraph(escape(text), styles['Small' if small else 'Body']))
        md.extend([text, ''])

    def heading(text, title=False):
        story.append(Paragraph(escape(text), styles['TitleF' if title else 'Head']))
        md.extend([('# ' if title else '## ')+text, ''])

    def table(headers, rows, widths=None):
        data = [[Paragraph(escape(str(c)), styles['Cell']) for c in row] for row in [headers]+rows]
        t = Table(data, colWidths=widths or [width/len(headers)]*len(headers), hAlign='LEFT', repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e6f0f2')),
                               ('LINEBELOW', (0, 0), (-1, 0), .6, colors.HexColor('#187e8d')),
                               ('LINEBELOW', (0, 1), (-1, -1), .25, colors.HexColor('#dbe2e7')),
                               ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 5),
                               ('RIGHTPADDING', (0, 0), (-1, -1), 5), ('TOPPADDING', (0, 0), (-1, -1), 3),
                               ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
        story.extend([t, Spacer(1, 6)])
        md.extend([pd.DataFrame(rows, columns=headers).to_markdown(index=False), ''])

    def image(name, h):
        from PIL import Image as PILImage
        file = OUT/'figures'/name
        iw, ih = PILImage.open(file).size
        w = min(width, h*iw/ih)
        story.extend([Image(str(file), width=w, height=w*ih/iw), Spacer(1, 4)])
        md.extend([f'![{name}](../figures/{name})', ''])

    n = lambda v: f'{int(v):,}'
    pct = lambda v: f'{v:.1%}'
    pct2 = lambda v: f'{v:.2%}'

    # 1 ---------------------------------------------------------------------------------------
    heading('Hotel Cancellation Prediction', True)
    p('IS 507 Final | Group 16: Zhe Wang and Zhengxuan Du')
    heading('1. Question and data')
    p('Which recorded booking characteristics predict cancellation or no-show, and how well can a model fitted on earlier bookings rank and price the risk of later bookings? The analysis is retrospective. It supports statements about prediction and association, not causal effects or deployment.')
    p('The data are the TidyTuesday copy (2020-02-11) of the hotel booking demand dataset published by Antonio, de Almeida and Nunes (2019): property-management-system records of a resort hotel in the Algarve and a city hotel in Lisbon, with arrivals from July 2015 to August 2017 [1, 2]. The file has 119,390 bookings and 32 columns, and its SHA-256 matches a fresh download (final/SOURCES.md). One row is a booking, not a guest. The target is 1 for Canceled or No-Show and 0 for Check-Out. The resort hotel has 40,060 bookings (27.76% canceled in the paper [1]) and the city hotel 79,330 (41.73%).')
    p('The file has no booking-creation date. We use booking date = arrival date - lead time, planned departure = arrival date + nights stayed, and status date = reservation_status_date (the day of cancellation, no-show or check-out). The paper rebuilds fields close to arrival, so guest counts, stay length and similar columns can include later amendments. Booking dates and feature values are proxies for what was known at booking.')
    table(['Role', 'Booking-date window', 'Bookings', 'Use'], [
        ['Train', '2015-07-01 to 2016-06-30', f'{n(rules.loc[("train", "both_dates"), "n"])} of {n(rules.loc[("train", "all_candidates"), "n"])} (Section 2)', 'Fit models'],
        ['Validation', '2016-07-01 to 2016-12-31', n(rules.loc[('validation', 'delayed_oct_both'), 'n']), 'Tune settings; development scores'],
        ['Test', '2017-01-01 to 2017-05-31', n(x['test_counts'].n.sum()), 'Final scores, scored once']],
        widths=[60, 140, 150, width-350])
    p('The split follows booking date, so every model is scored on bookings made after the data it was fitted on. There is no random split. The same test window was scored once before, under the Midterm protocol; Section 7 discloses this.', True)

    # 2 ---------------------------------------------------------------------------------------
    heading('2. Label timing and the training rule')
    p('A booking\'s outcome is known only when it happens: on the cancellation date, or at check-out. When a model is fitted on July 1, 2016, some training bookings are still unresolved and cannot supply a label.')
    tr_all, tr_both = (rules.loc[('train', k)] for k in ['all_candidates', 'both_dates'])
    early, pend = reasons.loc[('train', 'canceled_stay_pending')], reasons.loc[('train', 'both_pending')]
    kept = reasons.loc[('train', 'retained_both')]
    p(f'Training rule. A booking is a training row if its planned stay ended before July 1, 2016. Its outcome is then known, and whether it is kept depends on dates only, never on whether it was canceled. This keeps {n(tr_both.n)} of {n(tr_all.n)} bookings ({pct(tr_both.rate)} canceled). In this data every booking whose stay ended before the cutoff also has its status recorded before it. The {n(tr_all.n - tr_both.n)} excluded bookings have a planned stay after the cutoff: {n(pend.n)} were still unresolved on July 1 and {n(early.n)} had already been canceled. Excluding both groups matters. A cancellation is recorded before the planned stay, a check-out only at its end, so keeping the bookings whose outcome happens to be known early would keep mostly cancellations.')
    p(f'The cost is coverage, not label accuracy. Excluded bookings are long-lead (median {early.median_lead:.0f} and {pend.median_lead:.0f} days against {kept.median_lead:.0f} for kept rows), so long-lead bookings are under-represented in training. Within each lead-time group, however, the kept rows cancel at close to the rate found once every outcome is known:')
    rows = [[b_, n(r.all_bookings), n(r.kept_n), pct(r.all_rate), pct(r.kept_rate)] for b_, r in lead.iterrows() if b_ != 'all']
    table(['Lead time (days), training window', 'All bookings', 'Kept for training', 'Rate, all outcomes known', 'Rate, kept rows'],
          rows, widths=[150, 80, 90, 110, width-430])
    top = lead.loc['>180']
    p(f'The overall kept rate ({pct(tr_both.rate)}) is lower than the eventual rate ({pct(tr_all.rate)}) because the mix shifts toward short-lead bookings, not because labels within a group are distorted. Above 180 days the model learns from {n(top.kept_n)} of {n(top.all_bookings)} bookings.')
    jan = rules.loc[('validation', 'both_dates')]
    allv = rules.loc[('validation', 'delayed_oct_both')]
    p(f'Validation and test labels are read on October 1, 2017, a month after the last arrival in the archive, so every booking in each window has its final status and all are scored. Reading the validation labels on January 1, 2017 would instead drop {n(jan.excluded)} of {n(allv.n)} bookings ({n(reasons.loc[("validation", "canceled_stay_pending"), "n"])} already canceled with a later planned departure and {n(reasons.loc[("validation", "both_pending"), "n"])} unresolved) and change the cancellation rate from {pct2(allv.rate)} to {pct2(jan.rate)}. Labels read after fitting are used for scoring only.')
    p(f'A fixed 180-day outcome would change the target: {n(follow.loc["validation", "later_events"])} validation cancellations happen after 180 days. It is not used.', True)

    # 3 ---------------------------------------------------------------------------------------
    heading('3. Features, models and tuning')
    p('Features: twelve original columns: hotel, lead_time, stays_in_weekend_nights, stays_in_week_nights, adults, children, babies, meal, market_segment, distribution_channel, reserved_room_type and arrival month (encoded as sine and cosine so December and January are neighbours). Columns that record the outcome or can change after booking are excluded: reservation status, booking_changes, assigned room, deposit type, adr, special requests, previous cancellations, customer type, country, agent, company and is_repeated_guest. tables/feature_availability.csv gives the reason for each of the 32 columns.')
    p('Preprocessing, fitted on the training rows only: numeric columns are median-imputed (only children has missing values, four in training) and standardized; categorical columns are one-hot encoded and unseen categories are ignored.')
    p(f'Models: a constant baseline that predicts the training cancellation rate ({settings["training_prior"]:.4f}) for every booking; logistic regression (L2 penalty, lbfgs); and a random forest (100 trees, square-root features per split, seed 507). Log Loss is the primary metric because the models output probabilities. ROC-AUC measures ranking. Precision and Recall use the threshold 0.5.')
    g = x['grid']
    rows = []
    for _, r in g.iterrows():
        setting = f'C = {r.C:g}' if r.model == 'LR' else f'max depth {int(r.max_depth)}, min leaf {int(r.min_samples_leaf)}'
        rows.append(['Logistic regression' if r.model == 'LR' else 'Random forest', setting, f'{r.log_loss:.4f}', f'{r.auc:.4f}', 'selected' if r.selected else ''])
    p('Settings are tuned on the validation window: for each model, the grid setting with the lowest validation Log Loss is selected and frozen before the test window is scored. Models are not refitted on validation data.')
    rf_g = g[g.model == 'RF']
    p(f'Grid (final/tables/tuning_grid.csv): logistic regression C in {{0.1, 1, 10}}; random forest max depth in {{5, 10, 20}} and min leaf in {{10, 50}}. Validation Log Loss ranges {g[g.model == "LR"].log_loss.min():.4f}-{g[g.model == "LR"].log_loss.max():.4f} for logistic regression and {rf_g.log_loss.min():.4f}-{rf_g.log_loss.max():.4f} for the forest.')
    lr_g = g[g.model == 'LR']
    p(f'For logistic regression the penalty strength makes no measurable difference (Log Loss within {lr_g.log_loss.max()-lr_g.log_loss.min():.4f}); C = {sel["LR"]["C"]:g} is selected. For the forest, larger leaves help, and the selected setting (depth {sel["RF"]["max_depth"]}, leaf {sel["RF"]["min_samples_leaf"]}) lies at the edge of the leaf-size grid.')

    # 4 ---------------------------------------------------------------------------------------
    heading('4. Results')
    p('Validation scores are development scores, because the validation window was used to select settings. Test scores are final: the frozen models were scored on the test window once.')
    names = [('constant', 'Constant baseline'), ('LR', 'Logistic regression'), ('RF', 'Random forest')]
    table(['Model', 'Validation Log Loss', 'Validation AUC', 'Test Log Loss', 'Test AUC', 'Test Precision', 'Test Recall'],
          [[label, f'{val.loc[k, "log_loss"]:.4f}', f'{val.loc[k, "auc"]:.4f}', f'{test.loc[k, "log_loss"]:.4f}', f'{test.loc[k, "auc"]:.4f}',
            pct(test.loc[k, 'precision']), pct(test.loc[k, 'recall'])] for k, label in names],
          widths=[105, 72, 66, 66, 56, 70, width-435])
    p(f'Validation n = {n(val.loc["LR", "n"])} ({pct2(val.loc["LR", "rate"])} canceled). Test n = {n(test.loc["LR", "n"])} ({pct2(test.loc["LR", "rate"])} canceled). Precision is 0 for the baseline because it predicts no cancellations.', True)
    rows = []
    for label, comparison, metric in [('RF minus LR, Log Loss', 'RF minus LR', 'log_loss'), ('RF minus LR, AUC', 'RF minus LR', 'auc'),
                                      ('LR minus baseline, Log Loss', 'LR minus constant', 'log_loss'), ('RF minus baseline, Log Loss', 'RF minus constant', 'log_loss')]:
        rows.append([label, fmt_diff(diff(x, 'validation', comparison, metric)), fmt_diff(diff(x, 'test', comparison, metric))])
    p('Score differences with 95% intervals from a bootstrap that resamples whole booking weeks (2,000 resamples, fitted models held fixed). Negative Log Loss differences and positive AUC differences favor the first model.')
    table(['Difference', 'Validation', 'Test'], rows, widths=[160, 170, width-330])
    v_ll, v_auc, t_ll, t_auc = (diff(x, c, 'RF minus LR', m) for c, m in [('validation', 'log_loss'), ('validation', 'auc'), ('test', 'log_loss'), ('test', 'auc')])
    p(f'Both models beat the baseline on both windows. On validation the two models tie in Log Loss ({v_ll.point_estimate:+.4f}) and the forest ranks slightly better (AUC {v_auc.point_estimate:+.4f}). On the test window the forest is clearly better, in Log Loss ({t_ll.point_estimate:+.4f}) and AUC ({t_auc.point_estimate:+.4f}), with intervals that exclude zero. Logistic regression\'s AUC falls from {val.loc["LR", "auc"]:.3f} to {test.loc["LR", "auc"]:.3f} across the windows while the forest\'s stays near {test.loc["RF", "auc"]:.2f}.')
    p(f'At the 0.5 threshold both models flag few bookings (test Recall {pct(test.loc["LR", "recall"])} for logistic regression and {pct(test.loc["RF", "recall"])} for the forest), because most predicted probabilities are below 0.5 and the test window has a lower cancellation rate. Log Loss and AUC are the main comparison.')

    heading('Which original variables matter most?')
    p('On the validation window each original column is shuffled five times and the increase in Log Loss is recorded. Categorical columns are shuffled as a whole, and the month sine and cosine are shuffled together (figure: final/figures/02_permutation_importance.png).')
    feats = ['lead_time', 'hotel', 'market_segment', 'arrival_date_month', 'distribution_channel']
    table(['Original feature', 'Logistic regression', 'Random forest'],
          [[f, f'{x["lrimp"].loc[f, "mean_increase_log_loss"]:.4f}', f'{x["rfimp"].loc[f, "mean_increase_log_loss"]:.4f}'] for f in feats],
          widths=[180, 140, width-320])
    c = x['coef']
    lead_row = c[c.feature.eq('lead_time')].iloc[0]
    contrasts = [(f'Lead time, +1 training SD ({lead_row.training_sd:.1f} days)', lead_row)]
    for label, feature, level in [('Resort Hotel versus City Hotel', 'hotel', 'Resort Hotel'), ('Direct versus Online TA', 'market_segment', 'Direct'),
                                  ('Groups versus Online TA', 'market_segment', 'Groups')]:
        contrasts.append((label, c[c.feature.eq(feature) & c.comparison.eq(level)].iloc[0]))
    table(['Logistic regression contrast, other inputs fixed', 'Coefficient', 'Odds ratio'],
          [[label, f'{r.coefficient:+.3f}', f'{r.odds_ratio:.3f}'] for label, r in contrasts], widths=[270, 90, width-360])
    p(f'Lead time is the strongest predictor in both models, with more than twice the importance of any other column ({x["lrimp"].loc["lead_time", "mean_increase_log_loss"]:.4f} and {x["rfimp"].loc["lead_time", "mean_increase_log_loss"]:.4f}). Longer lead time, group bookings and city-hotel bookings go with higher odds of cancellation; direct and resort bookings go with lower odds. An odds ratio is not a probability multiplier. These are predictive associations, not causal effects, and correlated columns can share importance.')

    # 5 ---------------------------------------------------------------------------------------
    cal, hot, ls, mo = x['calib'], x['hotel'], x['leadsub'], x['month']
    heading('5. Calibration and subgroups')
    p('These checks were run on the saved predictions after the test window was scored (final/checks.py) and are descriptive: nothing was changed because of them.')
    table(['Window', 'Model', 'Observed rate', 'Mean predicted', 'Calibration intercept', 'Calibration slope', 'ECE (deciles)'],
          [[w.capitalize(), m, f'{r.observed_rate:.3f}', f'{r.mean_predicted:.3f}', f'{r.calibration_intercept:.2f}', f'{r.calibration_slope:.2f}', f'{r.ece_deciles:.3f}']
           for (w, m), r in cal.iterrows()], widths=[65, 45, 70, 75, 80, 75, width-410])
    p('The intercept and slope come from a logistic regression of the outcome on the model\'s log-odds; perfect calibration is intercept 0 and slope 1. ECE is the size-weighted mean absolute gap between observed and predicted rates over ten equal-size bins.', True)
    image('04_calibration.png', 140)
    rf, lr = cal.loc[('test', 'RF')], cal.loc[('test', 'LR')]
    top = x['cbins'].query('window == "test" and model == "RF" and decile == 10').iloc[0]
    p(f'Both models under-predict the test cancellation rate: the forest averages {rf.mean_predicted:.1%} and logistic regression {lr.mean_predicted:.1%}, against {test.loc["RF", "rate"]:.1%} observed. The forest\'s probabilities are too compressed (slope {rf.calibration_slope:.2f}); its top decile averages {top.mean_predicted:.2f} predicted against {top.observed_rate:.2f} observed. Logistic regression is better calibrated (slope {lr.calibration_slope:.2f}, ECE {lr.ece_deciles:.3f} against {rf.ece_deciles:.3f}). The forest is the better ranker; logistic regression gives the more trustworthy probabilities.')
    p('Subgroups are formed by hotel and by lead time, the strongest predictor and the dimension along which the archive\'s arrival-date cutoff removes bookings.')
    ht = hot[hot.window.eq('test')].pivot(index='hotel', columns='model')
    table(['Hotel (test)', 'n', 'Observed rate', 'RF AUC', 'LR AUC', 'RF observed - predicted', 'LR observed - predicted', 'RF / baseline Log Loss'],
          [[h, n(r[('n', 'RF')]), f'{r[("observed_rate", "RF")]:.3f}', f'{r[("auc", "RF")]:.3f}', f'{r[("auc", "LR")]:.3f}',
            f'{r[("observed_minus_predicted", "RF")]:+.3f}', f'{r[("observed_minus_predicted", "LR")]:+.3f}',
            f'{r[("log_loss", "RF")]:.3f} / {r[("log_loss", "constant")]:.3f}'] for h, r in ht.iterrows()],
          widths=[70, 45, 55, 45, 45, 70, 70, width-400])
    lt = ls[ls.window.eq('test')].pivot(index='lead_band', columns='model').loc[['0-7', '8-30', '31-90', '91-180', '>180']]
    table(['Lead time, days (test)', 'n', 'Observed rate', 'RF AUC in band', 'LR AUC in band', 'Lead time alone, AUC', 'RF observed - predicted', 'LR observed - predicted'],
          [[b, n(r[('n', 'RF')]), f'{r[("observed_rate", "RF")]:.3f}', f'{r[("auc", "RF")]:.3f}', f'{r[("auc", "LR")]:.3f}', f'{r[("lead_only_auc", "RF")]:.3f}',
            f'{r[("observed_minus_predicted", "RF")]:+.3f}', f'{r[("observed_minus_predicted", "LR")]:+.3f}'] for b, r in lt.iterrows()],
          widths=[70, 40, 50, 55, 55, 60, 65, width-395])
    import numpy as np
    tp = pd.read_csv(OUT/'tables/test_predictions.csv').merge(
        pd.read_csv(ROOT/'data/raw/hotels.csv', usecols=['lead_time']).rename_axis('row_id').reset_index(), on='row_id')
    from final.checks import auc as _auc
    lead_auc = _auc(tp.is_canceled.to_numpy(), tp.lead_time.to_numpy())
    rf_band = lt[('auc', 'RF')].drop('>180')
    x['lead_only_auc'] = lead_auc
    p(f'The forest beats the baseline in both hotels and ranks resort bookings better than city bookings ({ht.loc["Resort Hotel", ("auc", "RF")]:.3f} against {ht.loc["City Hotel", ("auc", "RF")]:.3f}). Within lead-time bands up to 180 days the forest\'s AUC is only {rf_band.min():.2f} to {rf_band.max():.2f}, and lead time alone reaches AUC {lead_auc:.3f} on the whole test window against {test.loc["RF", "auc"]:.3f} for the forest: most of the ranking comes from separating short-lead from long-lead bookings, and the other features add a real but small increment. Calibration errors change sign with lead time: logistic regression predicts {lt.loc["0-7", ("mean_predicted", "LR")]:.0%} for bookings made 0-7 days ahead, which cancel {lt.loc["0-7", ("observed_rate", "LR")]:.0%} of the time, while both models under-predict bookings 31-180 days ahead by 4 to 9 points. The >180-day band cannot be judged: the models do not rank it (AUC {lt.loc[">180", ("auc", "RF")]:.2f}), but only {lt.loc[">180", ("observed_rate", "RF")]:.1%} of these bookings cancel against {lead.loc[">180", "all_rate"]:.1%} in the training window once all outcomes are known, because a test booking only appears here if it was made early in 2017 and arrived by August.')
    bm = mo.query('window == "test" and model == "RF" and grouping == "booking_month"')
    am = mo.query('window == "test" and model == "RF" and grouping == "arrival_date_month"').set_index('group')
    p(f'By booking month the forest\'s test AUC runs from {bm.auc.min():.3f} to {bm.auc.max():.3f} and it under-predicts every month, with no sharp break. Arrival month is not used as a subgroup: because all test bookings were made January to May, each arrival month holds a narrow band of lead times, so slicing by it removes the main predictor by construction. This is why the forest\'s AUC falls to {am.loc["August", "auc"]:.2f} for August arrivals; it is not a separate failure. ', True)

    # 6 ---------------------------------------------------------------------------------------
    heading('6. Claims, recommendation and conditions of use')
    b = lambda comp, met, c='test': fmt_diff(diff(x, c, comp, met))
    mid, mm = x['mid'], x['mid_meta']
    claims = [
        ['1', 'Both models predict later bookings better than the training base rate.',
         f'Test Log Loss: baseline {test.loc["constant", "log_loss"]:.4f}, LR {test.loc["LR", "log_loss"]:.4f}, RF {test.loc["RF", "log_loss"]:.4f}. Bootstrap: LR - baseline {b("LR minus constant", "log_loss")}; RF - baseline {b("RF minus constant", "log_loss")}. Holds in both hotels.',
         'Supported for these two hotels, Jan-May 2017 bookings.'],
        ['2', 'The random forest ranks later bookings better than logistic regression.',
         f'Test RF - LR: Log Loss {b("RF minus LR", "log_loss")}, AUC {b("RF minus LR", "auc")}; higher AUC in both hotels and every lead-time band. Validation: Log Loss tie, AUC {b("RF minus LR", "auc", "validation")}.',
         'Supported on the test window, with the caveat in Section 7.'],
        ['3', 'Discrimination is moderate, and most of it comes from lead time.',
         f'Test AUC {test.loc["RF", "auc"]:.3f} (RF), {test.loc["LR", "auc"]:.3f} (LR); lead time alone {lead_auc:.3f}; RF within lead-time bands {rf_band.min():.2f}-{rf_band.max():.2f}. Lead time has the largest permutation importance in both models.',
         'Supported, as predictive association.'],
        ['4', 'Predicted probabilities can be read as cancellation rates.',
         f'Test mean predicted {rf.mean_predicted:.1%} (RF), {lr.mean_predicted:.1%} (LR) against {test.loc["RF", "rate"]:.1%} observed; RF slope {rf.calibration_slope:.2f}; errors change sign with lead time.',
         'Partly supported. Recalibrate before using probabilities as rates.'],
        ['5', 'The 0.5 threshold gives a useful cancellation alert.',
         f'Test recall {test.loc["LR", "recall"]:.1%} (LR), {test.loc["RF", "recall"]:.1%} (RF).', 'Not supported; no threshold was chosen against a cost.'],
        ['6', 'The test scores come from an untouched holdout.', 'The window was scored on 2026-10-08 under the Midterm protocol.', 'Not supported; see Section 7.'],
        ['7', 'Scores would hold at the moment of booking.', 'Fields were rebuilt near arrival; booking date is a proxy; no creation-time snapshot exists.', 'Not tested.'],
        ['8', 'The associations are causal, or transfer to other hotels and years.', 'Observational records from two Portuguese hotels, 2015-2017; no external validation.', 'Not supported.']]
    table(['#', 'Claim', 'Evidence', 'Status'], [[c[0], c[1], c[2], c[3]] for c in claims], widths=[16, 130, 230, width-376])
    p('Recommendation: hold. The analytical findings are supported (claims 1, 2 and 3): on bookings made after the training period a simple model beats the base rate, the forest ranks better than logistic regression, and lead time carries most of the signal. Acting on the predictions is not yet justified, for three reasons in order of weight. First, booking-time performance is untested (claim 7): the features are values rebuilt near arrival, and this archive cannot fix that. Second, the probabilities are biased in ways that depend on lead time (claim 4), which would mislead any use that reads them as rates, such as setting overbooking levels. Third, the final test is a second look at the window (claim 6). We do not recommend reject, because the model beats the baseline consistently across hotels, lead-time bands and booking months, and we do not recommend use, for the reasons above.')
    p('The recommendation would move to conditional use as a ranking aid if the hotel scores the model prospectively on booking-time data for at least one season, recalibrates it on recent bookings, and chooses any alert threshold from the actual costs of a missed cancellation and an unnecessary intervention.')
    p('Do not use the model or analysis: (1) to score bookings at the moment they are made, until it has been tested on data recorded at that moment; (2) as literal probabilities, for example for overbooking; (3) for bookings made more than about 180 days ahead, which it does not rank and which the archive cannot represent; (4) with the default 0.5 threshold; (5) for other hotels, countries or periods, or after a shift in channel or segment mix (the rate already moved from {0} to {1} between validation and test); (6) for causal or policy questions such as limiting booking horizons or changing deposit rules; (7) to refuse or charge individual guests on the basis of a score.'.format(pct(val.loc['LR', 'rate']), pct(test.loc['LR', 'rate'])))

    # 7 ---------------------------------------------------------------------------------------
    heading('7. Limits, prior test exposure and reproducibility')
    p(f'Prior scoring of the test window. On 2026-10-08, under the Midterm protocol (docs/FINAL_EVALUATION_PROTOCOL.md), the Midterm logistic regression was scored on the same booking window, 2017-01-01 to 2017-05-31: {n(mm["eligible_test_rows"])} of {n(mm["window_candidates"])} bookings, Log Loss {mid.loc["Logistic primary", "log_loss"]:.4f}, AUC {mid.loc["Logistic primary", "roc_auc"]:.4f}, baseline {mid.loc["Dummy prior", "log_loss"]:.4f} (tables/final_test_metrics.csv). The Final protocol (final/PROTOCOL.md) kept the Midterm training rule but changed the features, the validation label date and the model set after that result was known. Settings were still selected on validation only and frozen before the test was scored, but the Final test is a second look at this window, not a first one. The only never-scored bookings, the {n(mm["later_booking_proxy_unused"])} made from June 2017, are almost all short-lead because of the August 2017 arrival cutoff, so they cannot serve as a fresh test set.')
    p('Timing of features: the archive reflects values near arrival, so predictors can include later amendments and dates are proxies. Selection: the archive is defined by arrival date, so bookings made in a window but arriving after August 2017 are absent. This removes long-lead bookings, most of all in the later test window, which has a lower cancellation rate; score levels therefore differ between windows. Dependence: group bookings and repeat guests make bookings dependent, which the week-block bootstrap does not remove, and no intervals were computed for subgroups. Scope: two hotels and one period; associations, not causal effects.')
    p('python run_final.py (Python 3.13, final/requirements.txt) audits the data, tunes on validation, freezes the settings, scores the test window once, runs the calibration and subgroup checks and rebuilds the tables, figures and this report. python -m unittest discover -s tests -v runs the tests. final.analysis.verify() rebuilds the populations from the raw file and recomputes every score.', True)
    p('[1] Antonio, de Almeida and Nunes (2019). Hotel booking demand datasets. Data in Brief 22, 41-49. https://doi.org/10.1016/j.dib.2018.11.126. [2] TidyTuesday, Hotels, 2020-02-11. https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11.', True)

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor('#dbe2e7')); canvas.line(47, 39, A4[0]-47, 39)
        canvas.setFont('Helvetica', 8); canvas.setFillColor(colors.HexColor('#60737b'))
        canvas.drawString(47, 26, 'IS 507 Final | Group 16')
        canvas.drawRightString(A4[0]-47, 26, str(doc.page))
    pdf = OUT/'deliverables/IS507_Final_Report.pdf'
    doc = SimpleDocTemplate(str(pdf), pagesize=A4, rightMargin=47, leftMargin=47, topMargin=40, bottomMargin=50,
                            title='IS507 Final - Hotel Cancellation Prediction', author='Group 16', pageCompression=1)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    pages = len(PdfReader(pdf).pages)
    assert pages <= MAX_PAGES, f'Report has {pages} pages'
    (OUT/'deliverables/IS507_Final_Report.md').write_text('\n'.join(md))
    talk(x)
    verify_documents(x, pages)
    print(f'Built {pages}-page report and talk outline.')


def talk(x):
    val, test, boot = x['val'], x['test'], x['boot']
    lead, rules, reasons = x['lead'], x['rules'], x['reasons']
    sel = x['settings']['selected']
    t_ll, t_auc = diff(x, 'test', 'RF minus LR', 'log_loss'), diff(x, 'test', 'RF minus LR', 'auc')
    jan = rules.loc[('validation', 'both_dates')]
    kept, allc = rules.loc[('train', 'both_dates')], rules.loc[('train', 'all_candidates')]
    cal = pd.read_csv(OUT/'tables/calibration_summary.csv').set_index(['window', 'model'])
    parts = [
        ('Data and problem', '1. Question, data and target (slide 2)', 60,
         'Can earlier hotel bookings tell us which later bookings will be canceled or become no-shows? A reservation is not an occupied room. The data are 119,390 anonymized booking records from two Portuguese hotels, published by Antonio and colleagues in 2019; one row is one booking. Cancellations and no-shows are the positive class. We score probabilities with Log Loss against a constant baseline. There is no booking-creation date, so we use arrival date minus lead time, and some fields were rebuilt near arrival. This is a retrospective analysis: prediction and association, not causes.'),
        ('Data and problem', '2. Split and label timing (slide 3)', 60,
         f'We split by booking date: train, validation, test; tune on validation, score the test once. An outcome is known only when it happens. On July 1, 2016 some training bookings have no outcome yet, so we train only on bookings whose planned stay was already over: {int(kept.n):,} of {int(allc.n):,}. That choice depends on dates, not on the outcome, so canceled and completed bookings are treated alike. If we kept bookings just because their outcome was already known, we would keep mostly early cancellations. Within each lead-time group the kept rows cancel at about the true rate. For validation and test we read labels on October 1, 2017, so no booking is dropped. Reading validation labels in January would have dropped {int(jan.excluded):,} of {int(rules.loc[("validation", "delayed_oct_both"), "n"]):,} bookings.'),
        ('Main result', '3. Model comparison (slide 4)', 75,
         f'We compare a constant baseline, logistic regression and a random forest, all trained on the same {int(val.loc["LR", "train_n"]):,} bookings and tuned on validation Log Loss. On validation, logistic regression and the forest tie in Log Loss, {val.loc["LR", "log_loss"]:.4f} and {val.loc["RF", "log_loss"]:.4f}, against {val.loc["constant", "log_loss"]:.4f} for the baseline. On the test window the forest is clearly better: Log Loss {test.loc["RF", "log_loss"]:.4f} against {test.loc["LR", "log_loss"]:.4f}, and AUC {test.loc["RF", "auc"]:.3f} against {test.loc["LR", "auc"]:.3f}. The week-block bootstrap intervals for those differences exclude zero: {t_ll.lower_2_5:+.4f} to {t_ll.upper_97_5:+.4f} in Log Loss and {t_auc.lower_2_5:+.4f} to {t_auc.upper_97_5:+.4f} in AUC. At the 0.5 threshold both models flag few bookings, so we rely on Log Loss and AUC.'),
        ('Main result', '4. Which variables matter (slide 5)', 50,
         f'We shuffled each original column five times on the validation window and measured the increase in Log Loss. Lead time is first in both models, {x["lrimp"].loc["lead_time", "mean_increase_log_loss"]:.3f} for logistic regression and {x["rfimp"].loc["lead_time", "mean_increase_log_loss"]:.3f} for the forest, more than twice any other column. Hotel and market segment follow. Longer lead time and group bookings go with higher cancellation odds; direct and resort bookings go with lower odds. These are associations, not causal effects.'),
        ('Main result', '5. Calibration and subgroups (slide 6)', 60,
         f'These checks are descriptive and were run after the test was scored. The forest ranks better, but most of its ranking comes from separating short-lead from long-lead bookings. Both models under-predict the test rate by about three points ({cal.loc[("test", "RF"), "mean_predicted"]:.1%} and {cal.loc[("test", "LR"), "mean_predicted"]:.1%} predicted against {test.loc["RF", "rate"]:.1%} observed), and the error flips sign with lead time. Bookings made more than 180 days ahead cannot be judged in this archive.'),
        ('Main result', '6. Claim-evidence table (slide 7)', 55,
         'Walk the claim-evidence table quickly: three supported claims, one partly supported, four not supported or not tested. This is what drives the recommendation.'),
        ('Implications and what we learned', '7. Recommendation (slide 8)', 60,
         'Our recommendation is hold. The findings are supported: the forest ranks later bookings better than logistic regression, and lead time carries most of the signal. But the features were recorded near arrival, the probabilities run about three points low, and this test window was already scored once at the Midterm, so the final test is a second look. Before anyone acts on these scores, the model needs a prospective test on booking-time data and recalibration. It should not be used for bookings made more than about 180 days ahead, as literal probabilities, or for causal or policy questions.'),
        ('Implications and what we learned', '8. From midterm to final, and lessons (slide 9)', 60,
         'The midterm shaped the final: the maturity rule that dropped 47% of validation bookings is gone, we added and tuned a nonlinear model, we stopped relying on the 0.5 threshold, and we disclosed that the test window had been seen. Three lessons: training rows must be chosen by date, not by outcome; a better ranker is not a better probability; a test set is spent once seen.')]
    lines = ['# Eight-minute talk outline', '',
             f'Matches the speaker notes in IS507_Final_Presentation.pptx. Course split: data and problem 25% (2:00), main result 50% (4:00), implications and what we learned 25% (2:00). {sum(s for _, _, s, _ in parts)} seconds planned; slides 1 and 10 to 13 (title, close, backups, contributions) are not timed.', '']
    start, group = 0, None
    for part, title, seconds, text in parts:
        if part != group:
            share = sum(s for p_, _, s, _ in parts if p_ == part)
            lines.extend([f'## {part} ({share//60}:{share % 60:02d})', ''])
            group = part
        end = start+seconds
        lines.extend([f'### {title} ({start//60}:{start % 60:02d}-{end//60}:{end % 60:02d}, {seconds}s)', '', text, ''])
        start = end
    (OUT/'deliverables/IS507_Final_Talk_8min.md').write_text('\n'.join(lines))


def verify_documents(x, pages):
    text = '\n'.join(pg.extract_text() for pg in PdfReader(OUT/'deliverables/IS507_Final_Report.pdf').pages)
    val, test = x['val'], x['test']
    for k in ['constant', 'LR', 'RF']:
        for table, col in [(val, 'log_loss'), (test, 'log_loss'), (val, 'auc'), (test, 'auc')]:
            assert f'{table.loc[k, col]:.4f}' in text, (k, col)
    for number in ['26,572', '39,865', '57,475', '12,484', '4,080', '8,404', '119,390', '22,541', '2026-10-08']:
        assert number in text, number
    assert not any('\u4e00' <= ch <= '\u9fff' for ch in text), 'Report must be English only'
    (OUT/'tables/document_verification.json').write_text(json.dumps(dict(
        pdf_pages=pages, main_numbers_match_tables=True, report_language='English'), indent=2))


if __name__ == '__main__':
    build()
