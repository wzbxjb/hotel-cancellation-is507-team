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
    main_story, main_md, app_story, app_md = [], [], [], []
    cur = dict(story=main_story, md=main_md)

    def appendix(on=True):
        cur['story'], cur['md'] = (app_story, app_md) if on else (main_story, main_md)
    width = A4[0]-94

    def p(text, small=False):
        cur['story'].append(Paragraph(escape(text), styles['Small' if small else 'Body']))
        cur['md'].extend([text, ''])

    def heading(text, title=False):
        cur['story'].append(Paragraph(escape(text), styles['TitleF' if title else 'Head']))
        cur['md'].extend([('# ' if title else '## ')+text, ''])

    def table(headers, rows, widths=None):
        data = [[Paragraph(escape(str(c)), styles['Cell']) for c in row] for row in [headers]+rows]
        t = Table(data, colWidths=widths or [width/len(headers)]*len(headers), hAlign='LEFT', repeatRows=1)
        t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e6f0f2')),
                               ('LINEBELOW', (0, 0), (-1, 0), .6, colors.HexColor('#187e8d')),
                               ('LINEBELOW', (0, 1), (-1, -1), .25, colors.HexColor('#dbe2e7')),
                               ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 5),
                               ('RIGHTPADDING', (0, 0), (-1, -1), 5), ('TOPPADDING', (0, 0), (-1, -1), 3),
                               ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
        cur['story'].extend([t, Spacer(1, 6)])
        cur['md'].extend([pd.DataFrame(rows, columns=headers).to_markdown(index=False), ''])

    def image(name, h):
        from PIL import Image as PILImage
        file = OUT/'figures'/name
        iw, ih = PILImage.open(file).size
        w = min(width, h*iw/ih)
        cur['story'].extend([Image(str(file), width=w, height=w*ih/iw), Spacer(1, 4)])
        cur['md'].extend([f'![{name}](../figures/{name})', ''])

    n = lambda v: f'{int(v):,}'
    pct = lambda v: f'{v:.1%}'
    pct2 = lambda v: f'{v:.2%}'


    REPO = 'https://github.com/wzbxjb/hotel-cancellation-is507-team'
    cal, hot, ls, mo = x['calib'], x['hotel'], x['leadsub'], x['month']
    g = x['grid']
    tr_all, tr_both = (rules.loc[('train', k)] for k in ['all_candidates', 'both_dates'])
    early, pend = reasons.loc[('train', 'canceled_stay_pending')], reasons.loc[('train', 'both_pending')]
    kept = reasons.loc[('train', 'retained_both')]
    jan, allv = rules.loc[('validation', 'both_dates')], rules.loc[('validation', 'delayed_oct_both')]
    top = lead.loc['>180']
    rf, lr = cal.loc[('test', 'RF')], cal.loc[('test', 'LR')]
    mid, mm = x['mid'], x['mid_meta']
    b = lambda comp, met, c='test': fmt_diff(diff(x, c, comp, met))
    v_ll, v_auc, t_ll, t_auc = (diff(x, c, 'RF minus LR', m_) for c, m_ in [('validation', 'log_loss'), ('validation', 'auc'), ('test', 'log_loss'), ('test', 'auc')])
    ht = hot[hot.window.eq('test')].pivot(index='hotel', columns='model')
    lt = ls[ls.window.eq('test')].pivot(index='lead_band', columns='model').loc[['0-7', '8-30', '31-90', '91-180', '>180']]
    import numpy as np
    tp = pd.read_csv(OUT/'tables/test_predictions.csv').merge(
        pd.read_csv(ROOT/'data/raw/hotels.csv', usecols=['lead_time']).rename_axis('row_id').reset_index(), on='row_id')
    from final.checks import auc as _auc
    lead_auc = _auc(tp.is_canceled.to_numpy(), tp.lead_time.to_numpy())
    rf_band = lt[('auc', 'RF')].drop('>180')
    x['lead_only_auc'] = lead_auc
    topbin = x['cbins'].query('window == "test" and model == "RF" and decile == 10').iloc[0]
    bm = mo.query('window == "test" and model == "RF" and grouping == "booking_month"')
    am = mo.query('window == "test" and model == "RF" and grouping == "arrival_date_month"').set_index('group')

    _e_lr = (lt[('mean_predicted', 'LR')]-lt[('observed_rate', 'RF')]).abs()
    _e_rf = (lt[('mean_predicted', 'RF')]-lt[('observed_rate', 'RF')]).abs()
    _d = _e_lr-_e_rf
    n_rf_closer, n_lr_closer = int((_d > .005).sum()), int((_d < -.005).sum())
    n_tie = 5-n_rf_closer-n_lr_closer

    # ======================= MAIN TEXT =======================
    heading('Hotel Cancellation Prediction', True)
    p('IS 507 Final | Group 16: Zhe Wang and Zhengxuan Du | Code: ' + REPO)

    heading('1. Motivation and setting')
    p('A hotel books a room, but the room is only sold if the guest stays. Cancellations and no-shows leave rooms empty, and hotels try to offset them with overbooking, deposits or stricter rate rules. Each of these needs an estimate of how likely a booking is to be canceled. Our question: which recorded booking characteristics predict cancellation or no-show, and how well can a model fitted on earlier bookings rank and price the risk of later bookings? The analysis is retrospective: it supports statements about prediction and association, not causal effects or deployment.')
    p(f'The data are the TidyTuesday copy (2020-02-11) of the hotel booking demand dataset of Antonio, de Almeida and Nunes (2019): property-management-system records of a resort hotel in the Algarve and a city hotel in Lisbon, with arrivals from July 2015 to August 2017 [1, 2]. The file has {n(119390)} bookings and 32 columns; one row is a booking, not a guest. The target is 1 for Canceled or No-Show and 0 for Check-Out. The resort hotel has 40,060 bookings ({pct2(.2776)} canceled) and the city hotel 79,330 ({pct2(.4173)}).')
    p('The file has no booking-creation date, so we use booking date = arrival date - lead time, and planned departure = arrival date + nights stayed. The authors rebuilt several fields close to arrival, so booking date and some feature values are proxies for what was known at booking. We split by booking date, never at random, so every model is scored on bookings made after the data it was fitted on:')
    table(['Role', 'Booking-date window', 'Bookings', 'Use'], [
        ['Train', '2015-07-01 to 2016-06-30', f'{n(tr_both.n)} of {n(tr_all.n)}', 'Fit models'],
        ['Validation', '2016-07-01 to 2016-12-31', n(allv.n), 'Tune settings; development scores'],
        ['Test', '2017-01-01 to 2017-05-31', n(x['test_counts'].n.sum()), 'Final scores']],
        widths=[60, 140, 100, width-300])

    heading('2. Method')
    p(f'Training rule. An outcome is known only when it happens: on the cancellation date or at check-out. A booking is therefore a training row only if its planned stay ended before the fit date, July 1, 2016. This depends on dates, never on the outcome, and keeps {n(tr_both.n)} of {n(tr_all.n)} bookings ({pct(tr_both.rate)} canceled). Keeping instead the bookings whose outcome happens to be known early would keep mostly cancellations, because a cancellation is recorded before the stay and a check-out only at its end. The cost is that long-lead bookings are under-represented, but within each lead-time group the kept rows cancel at close to the true rate (Appendix B). Validation and test labels are read on October 1, 2017, after the last arrival, so every booking in those windows is scored. Because these labels are complete only after the test period has ended, this is a retrospective evaluation, not a strict real-time deployment simulation: a live system would not yet know the outcome of recent bookings when it is refit.')
    p('Features: twelve original columns known or plausibly known at booking: hotel, lead time, weekend and week nights, adults, children, babies, meal, market segment, distribution channel, reserved room type and arrival month (sine and cosine). Columns that record the outcome or can change after booking (reservation status, booking changes, assigned room, deposit type, adr, special requests, previous cancellations, country, agent and others) are excluded. Numeric columns are median-imputed and standardized, categorical columns one-hot encoded, all fitted on training rows only.')
    p(f'Models: a constant baseline (the training rate, {settings["training_prior"]:.4f}); logistic regression (L2 penalty); and a random forest (100 trees). Each model\'s settings are tuned on the validation window by lowest Log Loss (grid in Appendix C), frozen, and the test window is then scored once. Selected: logistic regression C = {sel["LR"]["C"]:g}; forest depth {sel["RF"]["max_depth"]}, min leaf {sel["RF"]["min_samples_leaf"]}. Log Loss is the primary metric because the models output probabilities; ROC-AUC measures ranking; Precision and Recall use a 0.5 threshold. Comparison is fair by construction: all three models are fitted on the same training rows and scored on exactly the same validation and test bookings; logistic regression and the forest use the same twelve features and preprocessing (the constant baseline uses no features); and settings are chosen on validation only, never on the test window. Differences between models carry 95% intervals from a bootstrap that resamples whole booking weeks (2,000 resamples).')

    heading('3. Results')
    p('Validation scores are development scores because that window selected the settings. Test scores are final.')
    names = [('constant', 'Constant baseline'), ('LR', 'Logistic regression'), ('RF', 'Random forest')]
    table(['Model', 'Validation Log Loss', 'Validation AUC', 'Test Log Loss', 'Test AUC', 'Test Precision', 'Test Recall'],
          [[label, f'{val.loc[k, "log_loss"]:.4f}', f'{val.loc[k, "auc"]:.4f}', f'{test.loc[k, "log_loss"]:.4f}', f'{test.loc[k, "auc"]:.4f}',
            pct(test.loc[k, 'precision']), pct(test.loc[k, 'recall'])] for k, label in names],
          widths=[105, 72, 66, 66, 56, 70, width-435])
    image('03_model_comparison.png', 150)
    p('Figure 1. Log Loss (lower is better) and ROC-AUC (higher is better) on the validation and test windows. Takeaway: both models beat the constant baseline, and the random forest scores best on the test window.', True)
    p(f'Both models beat the baseline on both windows. On validation the two tie in Log Loss ({v_ll.point_estimate:+.4f} for RF minus LR) and the forest ranks slightly better (AUC {v_auc.point_estimate:+.4f}). On the test window the forest is clearly better: Log Loss {t_ll.point_estimate:+.4f} [{t_ll.lower_2_5:+.4f}, {t_ll.upper_97_5:+.4f}] and AUC {t_auc.point_estimate:+.4f} [{t_auc.lower_2_5:+.4f}, {t_auc.upper_97_5:+.4f}], with 95% intervals that exclude zero. Logistic regression\'s AUC falls from {val.loc["LR", "auc"]:.3f} to {test.loc["LR", "auc"]:.3f} across windows while the forest\'s stays near {test.loc["RF", "auc"]:.2f}. At the 0.5 threshold both models flag few bookings (test Recall {pct(test.loc["LR", "recall"])} and {pct(test.loc["RF", "recall"])}), so we compare Log Loss and AUC.')
    rows = []
    for label, comparison, metric in [('RF minus LR, Log Loss', 'RF minus LR', 'log_loss'), ('RF minus LR, AUC', 'RF minus LR', 'auc'),
                                      ('LR minus baseline, Log Loss', 'LR minus constant', 'log_loss'), ('RF minus baseline, Log Loss', 'RF minus constant', 'log_loss')]:
        rows.append([label, fmt_diff(diff(x, 'validation', comparison, metric)), fmt_diff(diff(x, 'test', comparison, metric))])
    p('Table 2. Score differences with 95% intervals (bootstrap over whole booking weeks). Negative Log Loss and positive AUC differences favor the first model.', True)
    table(['Difference', 'Validation', 'Test'], rows, widths=[160, 170, width-330])
    image('05_subgroups.png', 175)
    p('Figure 2. Where the models work well or poorly on the test window: ROC-AUC and calibration gap by lead-time band. Takeaway: the forest beats the baseline in both hotels, but inside lead-time bands its ranking is weak, and bookings made more than 180 days ahead are not ranked at all.', True)
    c = x['coef']
    lead_row = c[c.feature.eq('lead_time')].iloc[0]
    feats = ['lead_time', 'hotel', 'market_segment', 'arrival_date_month', 'distribution_channel']
    p('Table 3. Permutation importance on the validation window (increase in Log Loss when the column is shuffled).', True)
    table(['Original feature', 'Increase in validation Log Loss, LR', 'Increase in validation Log Loss, RF'],
          [[f, f'{x["lrimp"].loc[f, "mean_increase_log_loss"]:.4f}', f'{x["rfimp"].loc[f, "mean_increase_log_loss"]:.4f}'] for f in feats],
          widths=[180, 140, width-320])
    p(f'Lead time is the strongest predictor in both models, with more than twice the importance of any other column ({x["lrimp"].loc["lead_time", "mean_increase_log_loss"]:.4f} for logistic regression and {x["rfimp"].loc["lead_time", "mean_increase_log_loss"]:.4f} for the forest); hotel and market segment follow. In logistic regression, +1 training SD of lead time ({lead_row.training_sd:.0f} days) multiplies the odds of cancellation by {lead_row.odds_ratio:.2f}. These are predictive associations, not causal effects, and correlated columns can share importance.')
    p('Table 4. Calibration of predicted probabilities (details in Appendix D).', True)
    table(['Window', 'Model', 'Observed rate', 'Mean predicted', 'Calibration intercept', 'Calibration slope', 'ECE (deciles)'],
          [[w.capitalize(), m_, f'{r.observed_rate:.4f}', f'{r.mean_predicted:.4f}', f'{r.calibration_intercept:.2f}', f'{r.calibration_slope:.2f}', f'{r.ece_deciles:.3f}']
           for (w, m_), r in cal.iterrows()], widths=[65, 45, 70, 75, 80, 75, width-410])
    p('Intercept and slope come from a logistic regression of the outcome on the model\'s log-odds; perfect calibration is intercept 0 and slope 1. ECE is the size-weighted mean absolute gap between observed and predicted rates over ten equal-size bins.', True)
    p(f'Calibration and subgroups (Appendix D, with the variable-importance Figure A1) refine the picture. Both models under-predict the test cancellation rate ({rf.mean_predicted:.1%} forest and {lr.mean_predicted:.1%} logistic regression against {test.loc["RF", "rate"]:.1%} observed); the forest\'s probabilities are too compressed (slope {rf.calibration_slope:.2f}), logistic regression has the lower overall ECE ({lr.ece_deciles:.3f} against {rf.ece_deciles:.3f}). ECE groups bookings by predicted probability, whereas by lead-time band the forest\'s mean prediction is closer to the observed rate in {n_rf_closer} of 5 bands, logistic regression in {n_lr_closer}, with {n_tie} tied, so neither model is consistently accurate and both need recalibration. Lead time alone reaches AUC {lead_auc:.3f} on the test window against {test.loc["RF", "auc"]:.3f} for the forest, and within lead-time bands up to 180 days the forest\'s AUC is only {rf_band.min():.2f} to {rf_band.max():.2f}: most of the ranking is separating short-lead from long-lead bookings, and the other features add a real but small increment.')

    heading('4. Interpretation and recommendation')
    p('What the evidence supports, and what it does not:')
    claims = [
        ['1', 'Both models predict later bookings better than the training base rate.',
         f'Test Log Loss: baseline {test.loc["constant", "log_loss"]:.4f}, LR {test.loc["LR", "log_loss"]:.4f}, RF {test.loc["RF", "log_loss"]:.4f}. Bootstrap: LR - baseline {b("LR minus constant", "log_loss")}; RF - baseline {b("RF minus constant", "log_loss")}. Holds in both hotels.',
         'Supported for these two hotels, Jan-May 2017 bookings.'],
        ['2', 'The random forest ranks later bookings better than logistic regression.',
         f'Test RF - LR: Log Loss {b("RF minus LR", "log_loss")}, AUC {b("RF minus LR", "auc")}; higher AUC in both hotels and every lead-time band. Validation: Log Loss tie, AUC {b("RF minus LR", "auc", "validation")}.',
         'Supported on the test window, with the caveat in Section 4.'],
        ['3', 'Discrimination is moderate, and most of it comes from lead time.',
         f'Test AUC {test.loc["RF", "auc"]:.3f} (RF), {test.loc["LR", "auc"]:.3f} (LR); lead time alone {lead_auc:.3f}; RF within lead-time bands {rf_band.min():.2f}-{rf_band.max():.2f}. Lead time has the largest permutation importance in both models.',
         'Supported, as predictive association.'],
        ['4', 'Predicted probabilities can be read as cancellation rates.',
         f'Test mean predicted {rf.mean_predicted:.1%} (RF), {lr.mean_predicted:.1%} (LR) against {test.loc["RF", "rate"]:.1%} observed; RF slope {rf.calibration_slope:.2f}; errors change sign with lead time.',
         'Partly supported. Recalibrate before using probabilities as rates.'],
        ['5', 'The 0.5 threshold gives a useful cancellation alert.',
         f'Test recall {test.loc["LR", "recall"]:.1%} (LR), {test.loc["RF", "recall"]:.1%} (RF).', 'Not supported; no threshold was chosen against a cost.'],
        ['6', 'The test scores come from an untouched holdout.', 'The window was scored once on 2026-10-08, before the evaluation design was finalized.', 'Not supported; see below and Appendix E.'],
        ['7', 'Scores would hold at the moment of booking.', 'Fields were rebuilt near arrival; booking date is a proxy; no creation-time snapshot exists.', 'Not tested.'],
        ['8', 'The associations are causal, or transfer to other hotels and years.', 'Observational records from two Portuguese hotels, 2015-2017; no external validation.', 'Not supported.']]
    table(['#', 'Claim', 'Evidence', 'Status'], claims, widths=[16, 130, 230, width-376])

    p('Recommendation: hold. The analytical findings are supported (claims 1 to 3 above): on bookings made after the training period a simple model beats the base rate, the forest ranks better than logistic regression, and lead time carries most of the signal. Acting on the scores is not yet justified, for three reasons in order of weight. First, booking-time performance is untested: the features are values rebuilt near arrival, and this archive cannot fix that. Second, the probabilities are biased in ways that depend on lead time, which would mislead any use that reads them as rates, such as setting overbooking levels. Third, the test window had been scored once before (below). We do not recommend reject, because the model beats the baseline across hotels, lead-time bands and booking months, and we do not recommend use, for the reasons above.')
    p('The recommendation would move to conditional use as a ranking aid if the hotel scores the model prospectively on booking-time data for at least one season, recalibrates it on recent bookings, and chooses any alert threshold from the actual costs of a missed cancellation and an unnecessary intervention. Do not use the model: at the moment of booking; as literal probabilities; for bookings made more than about 180 days ahead, which it does not rank; with the default 0.5 threshold; for other hotels, countries or periods; for causal or policy questions; or to refuse or charge individual guests.')
    p(f'Limits. On 2026-10-08, before the evaluation design was finalized, an earlier logistic regression was scored on this same test window ({n(mm["eligible_test_rows"])} bookings; Log Loss {mid.loc["Logistic primary", "log_loss"]:.4f}). The final design kept the training rule but changed the features, the validation label date and the model set after that result was known, so the final test is a second look, not an untouched holdout (Appendix E). The archive is defined by arrival date, so bookings made in a window but arriving after August 2017 are absent; this removes long-lead bookings and makes score levels differ between windows. Group bookings make observations dependent, and the data cover two hotels in one period.')

    heading('5. How we improved the evaluation design')
    p(f'Five design choices were refined, each for a stated reason. (1) The data source is stated up front, with authors, year and file origin, so readers can check it. (2) The split follows booking date, because the goal is to predict later bookings and a random split would let the model see the future; we explain this choice and document how labels are timed around the split. (3) Lead time is identified as the variable that most affects cancellation, by permutation importance in both models. (4) Scoring only the validation bookings whose outcome is already known would drop {n(jan.excluded)} of {n(allv.n)} bookings and bias the validation rate, so labels are read late enough that every booking is scored; a tuned random forest sits next to logistic regression, and we do not rely on the 0.5 threshold. (5) We disclose that the test window was scored once before, and limit our claims accordingly.')

    # ======================= APPENDIX =======================
    appendix(True)
    heading('Appendix A. References and code')
    p('[1] Antonio, N., de Almeida, A., and Nunes, L. (2019). Hotel booking demand datasets. Data in Brief 22, 41-49. https://doi.org/10.1016/j.dib.2018.11.126')
    p('[2] TidyTuesday, Hotels, 2020-02-11. https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11')
    p(f'Code, notebooks, tables and figures: {REPO}. python run_final.py (Python 3.13, final/requirements.txt) audits the data, tunes on validation, freezes the settings, scores the test window once, runs the bootstrap, calibration and subgroup checks and rebuilds the tables, figures and this report. python -m unittest discover -s tests -v runs the tests.')

    heading('Appendix B. Training rule and label timing')
    p(f'The {n(tr_all.n - tr_both.n)} excluded training-window bookings have a planned stay after the cutoff: {n(pend.n)} were still unresolved on July 1 and {n(early.n)} had already been canceled. Excluded bookings are long-lead (median {early.median_lead:.0f} and {pend.median_lead:.0f} days against {kept.median_lead:.0f} for kept rows). Cancellation rate by lead time in the training window:')
    rows = [[b_, n(r.all_bookings), n(r.kept_n), pct(r.all_rate), pct(r.kept_rate)] for b_, r in lead.iterrows() if b_ != 'all']
    table(['Lead time (days)', 'All bookings', 'Kept for training', 'Rate, all outcomes known', 'Rate, kept rows'], rows, widths=[150, 80, 90, 110, width-430])
    p(f'The overall kept rate ({pct(tr_both.rate)}) is lower than the eventual rate ({pct(tr_all.rate)}) because the mix shifts toward short-lead bookings, not because labels within a group are distorted. Above 180 days the model learns from {n(top.kept_n)} of {n(top.all_bookings)} bookings. Reading validation labels on January 1, 2017 instead of October 1 would drop {n(jan.excluded)} of {n(allv.n)} bookings ({n(reasons.loc[("validation", "canceled_stay_pending"), "n"])} already canceled with a later planned departure and {n(reasons.loc[("validation", "both_pending"), "n"])} unresolved) and change the cancellation rate from {pct2(allv.rate)} to {pct2(jan.rate)}. A fixed 180-day outcome would change the target: {n(follow.loc["validation", "later_events"])} validation cancellations happen after 180 days, so it is not used.')

    heading('Appendix C. Tuning grid')
    rows = []
    for _, r in g.iterrows():
        setting = f'C = {r.C:g}' if r.model == 'LR' else f'max depth {int(r.max_depth)}, min leaf {int(r.min_samples_leaf)}'
        rows.append(['Logistic regression' if r.model == 'LR' else 'Random forest', setting, f'{r.log_loss:.4f}', f'{r.auc:.4f}', 'selected' if r.selected else ''])
    table(['Model', 'Setting', 'Validation Log Loss', 'Validation AUC', ''], rows)
    lr_g = g[g.model == 'LR']
    p(f'For logistic regression the penalty strength makes no measurable difference (Log Loss within {lr_g.log_loss.max()-lr_g.log_loss.min():.4f}). For the forest, larger leaves help, and the selected setting lies at the edge of the leaf-size grid. ')
    image('02_permutation_importance.png', 150)
    p('Figure A1. Increase in validation Log Loss when one original column is shuffled (5 shuffles); categorical columns and the month sine and cosine are shuffled as a whole.', True)
    contrasts = [(f'Lead time, +1 training SD ({lead_row.training_sd:.1f} days)', lead_row)]
    for label, feature, level in [('Resort Hotel versus City Hotel', 'hotel', 'Resort Hotel'), ('Direct versus Online TA', 'market_segment', 'Direct'),
                                  ('Groups versus Online TA', 'market_segment', 'Groups')]:
        contrasts.append((label, c[c.feature.eq(feature) & c.comparison.eq(level)].iloc[0]))
    table(['Logistic regression contrast, other inputs fixed', 'Coefficient', 'Odds ratio'],
          [[label, f'{r.coefficient:+.3f}', f'{r.odds_ratio:.3f}'] for label, r in contrasts], widths=[270, 90, width-360])
    p('Longer lead time, group bookings and city-hotel bookings go with higher odds of cancellation; direct and resort bookings go with lower odds. An odds ratio is not a probability multiplier.', True)

    heading('Appendix D. Calibration and subgroups')
    p('These checks were run on the saved predictions after the test window was scored (final/checks.py) and are descriptive: nothing was changed because of them.')
    image('04_calibration.png', 140)
    p('Figure A2. Calibration on the validation and test windows.', True)
    p(f'The forest\'s top decile averages {topbin.mean_predicted:.2f} predicted against {topbin.observed_rate:.2f} observed. The forest is the better ranker, logistic regression has the lower overall ECE, and neither is consistently well calibrated across lead-time bands.')
    table(['Hotel (test)', 'n', 'Observed rate', 'RF AUC', 'LR AUC', 'RF observed - predicted', 'LR observed - predicted', 'RF / baseline Log Loss'],
          [[h, n(r[('n', 'RF')]), f'{r[("observed_rate", "RF")]:.3f}', f'{r[("auc", "RF")]:.3f}', f'{r[("auc", "LR")]:.3f}',
            f'{r[("observed_minus_predicted", "RF")]:+.3f}', f'{r[("observed_minus_predicted", "LR")]:+.3f}',
            f'{r[("log_loss", "RF")]:.3f} / {r[("log_loss", "constant")]:.3f}'] for h, r in ht.iterrows()],
          widths=[70, 45, 55, 45, 45, 70, 70, width-400])
    table(['Lead time, days (test)', 'n', 'Observed rate', 'RF AUC in band', 'LR AUC in band', 'Lead time alone, AUC', 'RF observed - predicted', 'LR observed - predicted'],
          [[b_, n(r[('n', 'RF')]), f'{r[("observed_rate", "RF")]:.3f}', f'{r[("auc", "RF")]:.3f}', f'{r[("auc", "LR")]:.3f}', f'{r[("lead_only_auc", "RF")]:.3f}',
            f'{r[("observed_minus_predicted", "RF")]:+.3f}', f'{r[("observed_minus_predicted", "LR")]:+.3f}'] for b_, r in lt.iterrows()],
          widths=[70, 40, 50, 55, 55, 60, 65, width-395])
    p(f'The forest beats the baseline in both hotels and ranks resort bookings better than city bookings ({ht.loc["Resort Hotel", ("auc", "RF")]:.3f} against {ht.loc["City Hotel", ("auc", "RF")]:.3f}). Calibration errors change sign with lead time: logistic regression predicts {lt.loc["0-7", ("mean_predicted", "LR")]:.0%} for bookings made 0-7 days ahead, which cancel {lt.loc["0-7", ("observed_rate", "LR")]:.0%} of the time, while both models under-predict bookings 31-180 days ahead by 4 to 9 points. The >180-day band cannot be judged: the models do not rank it (AUC {lt.loc[">180", ("auc", "RF")]:.2f}), and only {lt.loc[">180", ("observed_rate", "RF")]:.1%} of these bookings cancel against {lead.loc[">180", "all_rate"]:.1%} in the training window, because a test booking appears here only if it was made early in 2017 and arrived by August.')
    p(f'By booking month the forest\'s test AUC runs from {bm.auc.min():.3f} to {bm.auc.max():.3f} and it under-predicts every month. Arrival month is not used as a subgroup: all test bookings were made January to May, so each arrival month holds a narrow band of lead times and slicing by it removes the main predictor by construction (forest AUC {am.loc["August", "auc"]:.2f} for August arrivals).', True)

    heading('Appendix E. Prior test exposure and further limits')
    p(f'On 2026-10-08, before the evaluation design was finalized (docs/FINAL_EVALUATION_PROTOCOL.md), an earlier logistic regression was scored on the same booking window, 2017-01-01 to 2017-05-31: {n(mm["eligible_test_rows"])} of {n(mm["window_candidates"])} bookings, Log Loss {mid.loc["Logistic primary", "log_loss"]:.4f}, AUC {mid.loc["Logistic primary", "roc_auc"]:.4f}, baseline {mid.loc["Dummy prior", "log_loss"]:.4f} (tables/final_test_metrics.csv). The final protocol (final/PROTOCOL.md) kept that training rule but changed the features, the validation label date and the model set after that result was known. Settings were still selected on validation only and frozen before the final test was scored. The only never-scored bookings, the {n(mm["later_booking_proxy_unused"])} made from June 2017, are almost all short-lead because of the August 2017 arrival cutoff, so they cannot serve as a fresh test set.')
    p('Timing of features: the archive reflects values near arrival, so predictors can include later amendments and dates are proxies. Selection: bookings made in a window but arriving after August 2017 are absent, which removes long-lead bookings, most of all in the later test window, which has a lower cancellation rate. Dependence: group bookings and repeat guests make bookings dependent, which the week-block bootstrap does not remove, and no intervals were computed for subgroups. Scope: two hotels and one period; associations, not causal effects. final.analysis.verify() rebuilds the populations from the raw file and recomputes every score.')

    def footer(canvas, doc):
        canvas.setStrokeColor(colors.HexColor('#dbe2e7')); canvas.line(47, 39, A4[0]-47, 39)
        canvas.setFont('Helvetica', 8); canvas.setFillColor(colors.HexColor('#60737b'))
        canvas.drawString(47, 26, 'IS 507 Final | Group 16')
        canvas.drawRightString(A4[0]-47, 26, str(doc.page))
    pdf = OUT/'deliverables/IS507_Final_Report.pdf'
    doc = SimpleDocTemplate(str(pdf), pagesize=A4, rightMargin=47, leftMargin=47, topMargin=40, bottomMargin=50,
                            title='IS507 Final - Hotel Cancellation Prediction', author='Group 16', pageCompression=1)
    from reportlab.platypus import PageBreak
    story = main_story+[PageBreak()]+app_story
    md = main_md+app_md
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    reader = PdfReader(pdf)
    pages = len(reader.pages)
    main_pages = next(i for i, pg in enumerate(reader.pages) if 'Appendix A. References' in (pg.extract_text() or ''))
    assert main_pages <= MAX_PAGES, f'Main text has {main_pages} pages'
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
        ('Data and problem', '0. Title (slide 1)', 5,
         'Can earlier hotel bookings tell us which later bookings will be canceled? Group 16.'),
        ('Data and problem', '1. Question, data and target (slide 2)', 55,
         'Can earlier hotel bookings tell us which later bookings will be canceled or become no-shows? A reservation is not an occupied room. We use the Hotel Booking Demand dataset, published by Antonio and colleagues in 2019: 119,390 anonymized booking records from two Portuguese hotels; one row is one booking. Cancellations and no-shows are the positive class. We score probabilities with Log Loss against a constant baseline. There is no booking-creation date, so we use arrival date minus lead time, and some fields were rebuilt near arrival. This is a retrospective analysis: prediction and association, not causes.'),
        ('Data and problem', '2. Split and label timing (slide 3)', 50,
         f'We split by booking date, on purpose: the model should predict bookings that come later. An outcome is known only when it happens, so on July 1, 2016 some training bookings have no outcome yet. We train only on bookings whose planned stay was already over: {int(kept.n):,} of {int(allc.n):,}. That depends on dates, not outcomes, and the chart shows it works: in each lead-time group the kept rows cancel at about the true rate. Validation and test labels are read on October 1, 2017, so no booking is dropped. This is a retrospective evaluation.'),
        ('Main result', '3. Model comparison (slide 4)', 75,
         f'We compare a constant baseline, logistic regression and a random forest, all trained on the same {int(val.loc["LR", "train_n"]):,} bookings and tuned on validation Log Loss. On validation, logistic regression and the forest tie in Log Loss, {val.loc["LR", "log_loss"]:.4f} and {val.loc["RF", "log_loss"]:.4f}, against {val.loc["constant", "log_loss"]:.4f} for the baseline. On the test window the forest is clearly better: Log Loss {test.loc["RF", "log_loss"]:.4f} against {test.loc["LR", "log_loss"]:.4f}, and AUC {test.loc["RF", "auc"]:.3f} against {test.loc["LR", "auc"]:.3f}. The week-block bootstrap intervals for those differences exclude zero: {t_ll.lower_2_5:+.4f} to {t_ll.upper_97_5:+.4f} in Log Loss and {t_auc.lower_2_5:+.4f} to {t_auc.upper_97_5:+.4f} in AUC. At the 0.5 threshold both models flag few bookings, so we rely on Log Loss and AUC.'),
        ('Main result', '4. Which variables matter (slide 5)', 50,
         f'We shuffled each original column five times on the validation window and measured the increase in Log Loss. Lead time is first in both models, {x["lrimp"].loc["lead_time", "mean_increase_log_loss"]:.3f} for logistic regression and {x["rfimp"].loc["lead_time", "mean_increase_log_loss"]:.3f} for the forest, more than twice any other column. Hotel and market segment follow. Longer lead time and group bookings go with higher cancellation odds; direct and resort bookings go with lower odds. These are associations, not causal effects.'),
        ('Main result', '5. Calibration and subgroups (slide 6)', 60,
         "Random forest looks like the winner, but are its probabilities accurate? On the left, the forest ranks bookings better, but within a lead-time group both models are weak, and beyond 180 days they cannot rank. On the right, both models make errors across lead-time groups. For bookings made within seven days of arrival, logistic regression predicts 19 percent and the forest 13 percent, while only 8 percent cancel. In most lead-time groups the forest is closer. Overall ECE, which groups bookings by predicted probability instead, is lower for logistic regression, 0.028 against 0.047. The two views differ, so neither model is consistently accurate. Better ranking is not accurate probabilities, and both need recalibration."
),
        ('Main result', '6. Claim-evidence table (slide 7)', 45,
         'Walk the claim-evidence table quickly: three supported claims, one partly supported, four not supported or not tested. This is what drives the recommendation.'),
        ('Implications and what we learned', '7. Recommendation (slide 8)', 55,
         'Our recommendation is hold. The findings are supported: the forest ranks later bookings better than logistic regression, and lead time carries most of the signal. But some features were recorded near arrival, so we cannot guarantee they were available when the booking was made. That is the key reason. Also the probabilities run about three points low, and this test window was already scored once before the design was finalized. Before anyone acts on the scores, they need a prospective test on booking-time data and recalibration. Do not use them beyond about 180 days of lead time, as literal probabilities, or for causal questions.'),
        ('Implications and what we learned', '8. Lessons, and what we improved (slide 9)', 45,
         'Three lessons: training rows must be chosen by date, not by outcome; better ranking is not accurate probabilities, and both models need recalibration; a test set is spent once seen. One-line recap of the orange tags on earlier slides: what we refined is that we state the source up front, split by booking date, score every validation booking, add and tune a random forest, and disclose that the test window had been seen.'),
        ('Implications and what we learned', '9. Close (slide 10)', 10,
         'One sentence: our result is a hold, a retrospective finding that is not yet ready for booking-time use. Thank you. Our code is on GitHub, and we are happy to take questions.')]
    lines = ['# Eight-minute talk outline', '',
             f'Matches the speaker notes in IS507_Final_Presentation.pptx. Target about 7:30 of speaking ({sum(s for _, _, s, _ in parts)} seconds planned) plus about 0:30 spare for slide changes and hand-offs, so the 8-minute limit is safe. Split of the planned time: data and problem (slides 1 to 3) about 25%, main result (slides 4 to 7) about 50%, implications and what we learned (slides 8 to 10) about 25%; slides 11 to 13 (backups, contributions) are not timed.', '']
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
