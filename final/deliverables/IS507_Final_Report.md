# Hotel Cancellation Prediction

IS 507 Final | Group 16: Zhe Wang and Zhengxuan Du | Code: https://github.com/wzbxjb/hotel-cancellation-is507-team

## 1. Motivation and setting

A hotel books a room, but the room is only sold if the guest stays. Cancellations and no-shows leave rooms empty, and hotels try to offset them with overbooking, deposits or stricter rate rules. Each of these needs an estimate of how likely a booking is to be canceled. Our question: which recorded booking characteristics predict cancellation or no-show, and how well can a model fitted on earlier bookings rank and price the risk of later bookings? The analysis is retrospective: it supports statements about prediction and association, not causal effects or deployment.

The data are the TidyTuesday copy (2020-02-11) of the hotel booking demand dataset of Antonio, de Almeida and Nunes (2019): property-management-system records of a resort hotel in the Algarve and a city hotel in Lisbon, with arrivals from July 2015 to August 2017 [1, 2]. The file has 119,390 bookings and 32 columns; one row is a booking, not a guest. The target is 1 for Canceled or No-Show and 0 for Check-Out. The resort hotel has 40,060 bookings (27.76% canceled) and the city hotel 79,330 (41.73%).

The file has no booking-creation date, so we use booking date = arrival date - lead time, and planned departure = arrival date + nights stayed. The authors rebuilt several fields close to arrival, so booking date and some feature values are proxies for what was known at booking. We split by booking date, never at random, so every model is scored on bookings made after the data it was fitted on:

| Role       | Booking-date window      | Bookings         | Use                               |
|:-----------|:-------------------------|:-----------------|:----------------------------------|
| Train      | 2015-07-01 to 2016-06-30 | 39,865 of 57,475 | Fit models                        |
| Validation | 2016-07-01 to 2016-12-31 | 26,572           | Tune settings; development scores |
| Test       | 2017-01-01 to 2017-05-31 | 22,869           | Final scores                      |

## 2. Method

Training rule. An outcome is known only when it happens: on the cancellation date or at check-out. A booking is therefore a training row only if its planned stay ended before the fit date, July 1, 2016. This depends on dates, never on the outcome, and keeps 39,865 of 57,475 bookings (30.7% canceled). Keeping instead the bookings whose outcome happens to be known early would keep mostly cancellations, because a cancellation is recorded before the stay and a check-out only at its end. The cost is that long-lead bookings are under-represented, but within each lead-time group the kept rows cancel at close to the true rate (Appendix B). Validation and test labels are read on October 1, 2017, after the last arrival, so every booking in those windows is scored. Because these labels are complete only after the test period has ended, this is a retrospective evaluation, not a strict real-time deployment simulation: a live system would not yet know the outcome of recent bookings when it is refit.

Features: twelve original columns known or plausibly known at booking: hotel, lead time, weekend and week nights, adults, children, babies, meal, market segment, distribution channel, reserved room type and arrival month (sine and cosine). Columns that record the outcome or can change after booking (reservation status, booking changes, assigned room, deposit type, adr, special requests, previous cancellations, country, agent and others) are excluded. Numeric columns are median-imputed and standardized, categorical columns one-hot encoded, all fitted on training rows only.

Models: a constant baseline (the training rate, 0.3075); logistic regression (L2 penalty); and a random forest (100 trees). Each model's settings are tuned on the validation window by lowest Log Loss (grid in Appendix C), frozen, and the test window is then scored once. Selected: logistic regression C = 0.1; forest depth 20, min leaf 50. Log Loss is the primary metric because the models output probabilities; ROC-AUC measures ranking; Precision and Recall use a 0.5 threshold. Comparison is fair by construction: all three models are fitted on the same training rows and scored on exactly the same validation and test bookings; logistic regression and the forest use the same twelve features and preprocessing (the constant baseline uses no features); and settings are chosen on validation only, never on the test window. Differences between models carry 95% intervals from a bootstrap that resamples whole booking weeks (2,000 resamples).

## 3. Results

Validation scores are development scores because that window selected the settings. Test scores are final.

| Model               |   Validation Log Loss |   Validation AUC |   Test Log Loss |   Test AUC | Test Precision   | Test Recall   |
|:--------------------|----------------------:|-----------------:|----------------:|-----------:|:-----------------|:--------------|
| Constant baseline   |                0.6731 |           0.5    |          0.6325 |     0.5    | 0.0%             | 0.0%          |
| Logistic regression |                0.6085 |           0.699  |          0.598  |     0.6616 | 57.9%            | 6.8%          |
| Random forest       |                0.6087 |           0.7085 |          0.5724 |     0.7005 | 69.6%            | 10.0%         |

![03_model_comparison.png](../figures/03_model_comparison.png)

Figure 1. Log Loss (lower is better) and ROC-AUC (higher is better) on the validation and test windows. Takeaway: both models beat the constant baseline, and the random forest scores best on the test window.

Both models beat the baseline on both windows. On validation the two tie in Log Loss (+0.0002 for RF minus LR) and the forest ranks slightly better (AUC +0.0095). On the test window the forest is clearly better: Log Loss -0.0255 [-0.0302, -0.0214] and AUC +0.0388 [+0.0310, +0.0497], with 95% intervals that exclude zero. Logistic regression's AUC falls from 0.699 to 0.662 across windows while the forest's stays near 0.70. At the 0.5 threshold both models flag few bookings (test Recall 6.8% and 10.0%), so we compare Log Loss and AUC.

Table 2. Score differences with 95% intervals (bootstrap over whole booking weeks). Negative Log Loss and positive AUC differences favor the first model.

| Difference                  | Validation                 | Test                       |
|:----------------------------|:---------------------------|:---------------------------|
| RF minus LR, Log Loss       | +0.0002 [-0.0063, +0.0066] | -0.0255 [-0.0302, -0.0214] |
| RF minus LR, AUC            | +0.0095 [+0.0008, +0.0175] | +0.0388 [+0.0310, +0.0497] |
| LR minus baseline, Log Loss | -0.0647 [-0.1026, -0.0350] | -0.0345 [-0.0479, -0.0202] |
| RF minus baseline, Log Loss | -0.0644 [-0.0997, -0.0366] | -0.0601 [-0.0721, -0.0472] |

![05_subgroups.png](../figures/05_subgroups.png)

Figure 2. Where the models work well or poorly on the test window: ROC-AUC and calibration gap by lead-time band. Takeaway: the forest beats the baseline in both hotels, but inside lead-time bands its ranking is weak, and bookings made more than 180 days ahead are not ranked at all.

Table 3. Permutation importance on the validation window (increase in Log Loss when the column is shuffled).

| Original feature     |   Increase in validation Log Loss, LR |   Increase in validation Log Loss, RF |
|:---------------------|--------------------------------------:|--------------------------------------:|
| lead_time            |                                0.0535 |                                0.0453 |
| hotel                |                                0.0249 |                                0.0097 |
| market_segment       |                                0.0169 |                                0.0215 |
| arrival_date_month   |                                0.004  |                                0.0077 |
| distribution_channel |                                0.0043 |                                0.0057 |

Lead time is the strongest predictor in both models, with more than twice the importance of any other column (0.0535 for logistic regression and 0.0453 for the forest); hotel and market segment follow. In logistic regression, +1 training SD of lead time (72 days) multiplies the odds of cancellation by 1.57. These are predictive associations, not causal effects, and correlated columns can share importance.

Table 4. Calibration of predicted probabilities (details in Appendix D).

| Window     | Model   |   Observed rate |   Mean predicted |   Calibration intercept |   Calibration slope |   ECE (deciles) |
|:-----------|:--------|----------------:|-----------------:|------------------------:|--------------------:|----------------:|
| Validation | LR      |          0.3765 |           0.3406 |                    0.11 |                0.88 |           0.041 |
| Validation | RF      |          0.3765 |           0.3139 |                    0.41 |                1.14 |           0.07  |
| Test       | LR      |          0.3265 |           0.3002 |                    0.15 |                1.02 |           0.028 |
| Test       | RF      |          0.3265 |           0.2937 |                    0.42 |                1.33 |           0.047 |

Intercept and slope come from a logistic regression of the outcome on the model's log-odds; perfect calibration is intercept 0 and slope 1. ECE is the size-weighted mean absolute gap between observed and predicted rates over ten equal-size bins.

Calibration and subgroups (Appendix D, with the variable-importance Figure A1) refine the picture. Both models under-predict the test cancellation rate (29.4% forest and 30.0% logistic regression against 32.6% observed); the forest's probabilities are too compressed (slope 1.33), logistic regression has the lower overall ECE (0.028 against 0.047). ECE groups bookings by predicted probability, whereas by lead-time band the forest's mean prediction is closer to the observed rate in 3 of 5 bands, logistic regression in 1, with 1 tied, so neither model is consistently accurate and both need recalibration. Lead time alone reaches AUC 0.646 on the test window against 0.700 for the forest, and within lead-time bands up to 180 days the forest's AUC is only 0.61 to 0.66: most of the ranking is separating short-lead from long-lead bookings, and the other features add a real but small increment.

## 4. Interpretation and recommendation

What the evidence supports, and what it does not:

|   # | Claim                                                                   | Evidence                                                                                                                                                                                         | Status                                                             |
|----:|:------------------------------------------------------------------------|:-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:-------------------------------------------------------------------|
|   1 | Both models predict later bookings better than the training base rate.  | Test Log Loss: baseline 0.6325, LR 0.5980, RF 0.5724. Bootstrap: LR - baseline -0.0345 [-0.0479, -0.0202]; RF - baseline -0.0601 [-0.0721, -0.0472]. Holds in both hotels.                       | Supported for these two hotels, Jan-May 2017 bookings.             |
|   2 | The random forest ranks later bookings better than logistic regression. | Test RF - LR: Log Loss -0.0255 [-0.0302, -0.0214], AUC +0.0388 [+0.0310, +0.0497]; higher AUC in both hotels and every lead-time band. Validation: Log Loss tie, AUC +0.0095 [+0.0008, +0.0175]. | Supported on the test window, with the caveat in Section 4.        |
|   3 | Discrimination is moderate, and most of it comes from lead time.        | Test AUC 0.700 (RF), 0.662 (LR); lead time alone 0.646; RF within lead-time bands 0.61-0.66. Lead time has the largest permutation importance in both models.                                    | Supported, as predictive association.                              |
|   4 | Predicted probabilities can be read as cancellation rates.              | Test mean predicted 29.4% (RF), 30.0% (LR) against 32.6% observed; RF slope 1.33; errors change sign with lead time.                                                                             | Partly supported. Recalibrate before using probabilities as rates. |
|   5 | The 0.5 threshold gives a useful cancellation alert.                    | Test recall 6.8% (LR), 10.0% (RF).                                                                                                                                                               | Not supported; no threshold was chosen against a cost.             |
|   6 | The test scores come from an untouched holdout.                         | The window was scored once on 2026-10-08, before the evaluation design was finalized.                                                                                                            | Not supported; see below and Appendix E.                           |
|   7 | Scores would hold at the moment of booking.                             | Fields were rebuilt near arrival; booking date is a proxy; no creation-time snapshot exists.                                                                                                     | Not tested.                                                        |
|   8 | The associations are causal, or transfer to other hotels and years.     | Observational records from two Portuguese hotels, 2015-2017; no external validation.                                                                                                             | Not supported.                                                     |

Recommendation: hold. The analytical findings are supported (claims 1 to 3 above): on bookings made after the training period a simple model beats the base rate, the forest ranks better than logistic regression, and lead time carries most of the signal. Acting on the scores is not yet justified, for three reasons in order of weight. First, booking-time performance is untested: the features are values rebuilt near arrival, and this archive cannot fix that. Second, the probabilities are biased in ways that depend on lead time, which would mislead any use that reads them as rates, such as setting overbooking levels. Third, the test window had been scored once before (below). We do not recommend reject, because the model beats the baseline across hotels, lead-time bands and booking months, and we do not recommend use, for the reasons above.

The recommendation would move to conditional use as a ranking aid if the hotel scores the model prospectively on booking-time data for at least one season, recalibrates it on recent bookings, and chooses any alert threshold from the actual costs of a missed cancellation and an unnecessary intervention. Do not use the model: at the moment of booking; as literal probabilities; for bookings made more than about 180 days ahead, which it does not rank; with the default 0.5 threshold; for other hotels, countries or periods; for causal or policy questions; or to refuse or charge individual guests.

Limits. On 2026-10-08, before the evaluation design was finalized, an earlier logistic regression was scored on this same test window (22,541 bookings; Log Loss 0.5968). The final design kept the training rule but changed the features, the validation label date and the model set after that result was known, so the final test is a second look, not an untouched holdout (Appendix E). The archive is defined by arrival date, so bookings made in a window but arriving after August 2017 are absent; this removes long-lead bookings and makes score levels differ between windows. Group bookings make observations dependent, and the data cover two hotels in one period.

## 5. How we improved the evaluation design

Five design choices were refined, each for a stated reason. (1) The data source is stated up front, with authors, year and file origin, so readers can check it. (2) The split follows booking date, because the goal is to predict later bookings and a random split would let the model see the future; we explain this choice and document how labels are timed around the split. (3) Lead time is identified as the variable that most affects cancellation, by permutation importance in both models. (4) Scoring only the validation bookings whose outcome is already known would drop 12,484 of 26,572 bookings and bias the validation rate, so labels are read late enough that every booking is scored; a tuned random forest sits next to logistic regression, and we do not rely on the 0.5 threshold. (5) We disclose that the test window was scored once before, and limit our claims accordingly.

## Appendix A. References and code

[1] Antonio, N., de Almeida, A., and Nunes, L. (2019). Hotel booking demand datasets. Data in Brief 22, 41-49. https://doi.org/10.1016/j.dib.2018.11.126

[2] TidyTuesday, Hotels, 2020-02-11. https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11

Code, notebooks, tables and figures: https://github.com/wzbxjb/hotel-cancellation-is507-team. python run_final.py (Python 3.13, final/requirements.txt) audits the data, tunes on validation, freezes the settings, scores the test window once, runs the bootstrap, calibration and subgroup checks and rebuilds the tables, figures and this report. python -m unittest discover -s tests -v runs the tests.

## Appendix B. Training rule and label timing

The 17,610 excluded training-window bookings have a planned stay after the cutoff: 11,872 were still unresolved on July 1 and 5,738 had already been canceled. Excluded bookings are long-lead (median 250 and 185 days against 38 for kept rows). Cancellation rate by lead time in the training window:

| Lead time (days)   |   All bookings |   Kept for training | Rate, all outcomes known   | Rate, kept rows   |
|:-------------------|---------------:|--------------------:|:---------------------------|:------------------|
| 0-7                |          9,936 |               9,864 | 10.1%                      | 10.0%             |
| 8-30               |          8,288 |               7,944 | 26.5%                      | 26.4%             |
| 31-90              |         13,319 |              11,669 | 35.7%                      | 35.6%             |
| 91-180             |         12,402 |               6,997 | 43.2%                      | 45.6%             |
| >180               |         13,530 |               3,391 | 54.2%                      | 54.0%             |

The overall kept rate (30.7%) is lower than the eventual rate (35.9%) because the mix shifts toward short-lead bookings, not because labels within a group are distorted. Above 180 days the model learns from 3,391 of 13,530 bookings. Reading validation labels on January 1, 2017 instead of October 1 would drop 12,484 of 26,572 bookings (4,080 already canceled with a later planned departure and 8,404 unresolved) and change the cancellation rate from 37.65% to 26.19%. A fixed 180-day outcome would change the target: 430 validation cancellations happen after 180 days, so it is not used.

## Appendix C. Tuning grid

| Model               | Setting                   |   Validation Log Loss |   Validation AUC |          |
|:--------------------|:--------------------------|----------------------:|-----------------:|:---------|
| Logistic regression | C = 0.1                   |                0.6085 |           0.699  | selected |
| Logistic regression | C = 1                     |                0.6085 |           0.699  |          |
| Logistic regression | C = 10                    |                0.6085 |           0.699  |          |
| Random forest       | max depth 5, min leaf 10  |                0.6156 |           0.7051 |          |
| Random forest       | max depth 5, min leaf 50  |                0.6168 |           0.705  |          |
| Random forest       | max depth 10, min leaf 10 |                0.6114 |           0.706  |          |
| Random forest       | max depth 10, min leaf 50 |                0.6096 |           0.7083 |          |
| Random forest       | max depth 20, min leaf 10 |                0.6189 |           0.6999 |          |
| Random forest       | max depth 20, min leaf 50 |                0.6087 |           0.7085 | selected |

For logistic regression the penalty strength makes no measurable difference (Log Loss within 0.0001). For the forest, larger leaves help, and the selected setting lies at the edge of the leaf-size grid. 

![02_permutation_importance.png](../figures/02_permutation_importance.png)

Figure A1. Increase in validation Log Loss when one original column is shuffled (5 shuffles); categorical columns and the month sine and cosine are shuffled as a whole.

| Logistic regression contrast, other inputs fixed   |   Coefficient |   Odds ratio |
|:---------------------------------------------------|--------------:|-------------:|
| Lead time, +1 training SD (72.1 days)              |         0.449 |        1.567 |
| Resort Hotel versus City Hotel                     |        -0.704 |        0.495 |
| Direct versus Online TA                            |        -0.455 |        0.634 |
| Groups versus Online TA                            |         0.434 |        1.543 |

Longer lead time, group bookings and city-hotel bookings go with higher odds of cancellation; direct and resort bookings go with lower odds. An odds ratio is not a probability multiplier.

## Appendix D. Calibration and subgroups

These checks were run on the saved predictions after the test window was scored (final/checks.py) and are descriptive: nothing was changed because of them.

![04_calibration.png](../figures/04_calibration.png)

Figure A2. Calibration on the validation and test windows.

The forest's top decile averages 0.50 predicted against 0.61 observed. The forest is the better ranker, logistic regression has the lower overall ECE, and neither is consistently well calibrated across lead-time bands.

| Hotel (test)   |      n |   Observed rate |   RF AUC |   LR AUC |   RF observed - predicted |   LR observed - predicted | RF / baseline Log Loss   |
|:---------------|-------:|----------------:|---------:|---------:|--------------------------:|--------------------------:|:-------------------------|
| City Hotel     | 15,417 |           0.359 |    0.671 |    0.649 |                     0.028 |                     0.015 | 0.607 / 0.659            |
| Resort Hotel   |  7,452 |           0.258 |    0.752 |    0.673 |                     0.042 |                     0.05  | 0.501 / 0.577            |

| Lead time, days (test)   |     n |   Observed rate |   RF AUC in band |   LR AUC in band |   Lead time alone, AUC |   RF observed - predicted |   LR observed - predicted |
|:-------------------------|------:|----------------:|-----------------:|-----------------:|-----------------------:|--------------------------:|--------------------------:|
| 0-7                      | 4,323 |           0.08  |            0.61  |            0.574 |                  0.591 |                    -0.051 |                    -0.113 |
| 8-30                     | 4,559 |           0.303 |            0.659 |            0.613 |                  0.593 |                     0.019 |                     0.045 |
| 31-90                    | 6,415 |           0.393 |            0.615 |            0.584 |                  0.523 |                     0.04  |                     0.076 |
| 91-180                   | 6,381 |           0.435 |            0.635 |            0.598 |                  0.487 |                     0.089 |                     0.071 |
| >180                     | 1,191 |           0.375 |            0.514 |            0.511 |                  0.484 |                     0.05  |                    -0.05  |

The forest beats the baseline in both hotels and ranks resort bookings better than city bookings (0.752 against 0.671). Calibration errors change sign with lead time: logistic regression predicts 19% for bookings made 0-7 days ahead, which cancel 8% of the time, while both models under-predict bookings 31-180 days ahead by 4 to 9 points. The >180-day band cannot be judged: the models do not rank it (AUC 0.51), and only 37.5% of these bookings cancel against 54.2% in the training window, because a test booking appears here only if it was made early in 2017 and arrived by August.

By booking month the forest's test AUC runs from 0.649 to 0.732 and it under-predicts every month. Arrival month is not used as a subgroup: all test bookings were made January to May, so each arrival month holds a narrow band of lead times and slicing by it removes the main predictor by construction (forest AUC 0.53 for August arrivals).

## Appendix E. Prior test exposure and further limits

On 2026-10-08, before the evaluation design was finalized (docs/FINAL_EVALUATION_PROTOCOL.md), an earlier logistic regression was scored on the same booking window, 2017-01-01 to 2017-05-31: 22,541 of 22,869 bookings, Log Loss 0.5968, AUC 0.6644, baseline 0.6328 (tables/final_test_metrics.csv). The final protocol (final/PROTOCOL.md) kept that training rule but changed the features, the validation label date and the model set after that result was known. Settings were still selected on validation only and frozen before the final test was scored. The only never-scored bookings, the 3,696 made from June 2017, are almost all short-lead because of the August 2017 arrival cutoff, so they cannot serve as a fresh test set.

Timing of features: the archive reflects values near arrival, so predictors can include later amendments and dates are proxies. Selection: bookings made in a window but arriving after August 2017 are absent, which removes long-lead bookings, most of all in the later test window, which has a lower cancellation rate. Dependence: group bookings and repeat guests make bookings dependent, which the week-block bootstrap does not remove, and no intervals were computed for subgroups. Scope: two hotels and one period; associations, not causal effects. final.analysis.verify() rebuilds the populations from the raw file and recomputes every score.
