# Hotel Cancellation Prediction

IS 507 Final | Group 16: Zhe Wang and Zhengxuan Du

## 1. Question and data

Which recorded booking characteristics predict cancellation or no-show, and how well can a model fitted on earlier bookings rank and price the risk of later bookings? The analysis is retrospective. It supports statements about prediction and association, not causal effects or deployment.

The data are the TidyTuesday copy (2020-02-11) of the hotel booking demand dataset published by Antonio, de Almeida and Nunes (2019): property-management-system records of a resort hotel in the Algarve and a city hotel in Lisbon, with arrivals from July 2015 to August 2017 [1, 2]. The file has 119,390 bookings and 32 columns, and its SHA-256 matches a fresh download (final/SOURCES.md). One row is a booking, not a guest. The target is 1 for Canceled or No-Show and 0 for Check-Out. The resort hotel has 40,060 bookings (27.76% canceled in the paper [1]) and the city hotel 79,330 (41.73%).

The file has no booking-creation date. We use booking date = arrival date - lead time, planned departure = arrival date + nights stayed, and status date = reservation_status_date (the day of cancellation, no-show or check-out). The paper rebuilds fields close to arrival, so guest counts, stay length and similar columns can include later amendments. Booking dates and feature values are proxies for what was known at booking.

| Role       | Booking-date window      | Bookings                     | Use                               |
|:-----------|:-------------------------|:-----------------------------|:----------------------------------|
| Train      | 2015-07-01 to 2016-06-30 | 39,865 of 57,475 (Section 2) | Fit models                        |
| Validation | 2016-07-01 to 2016-12-31 | 26,572                       | Tune settings; development scores |
| Test       | 2017-01-01 to 2017-05-31 | 22,869                       | Final scores, scored once         |

The split follows booking date, so every model is scored on bookings made after the data it was fitted on. There is no random split. The same test window was scored once before, under the Midterm protocol; Section 7 discloses this.

## 2. Label timing and the training rule

A booking's outcome is known only when it happens: on the cancellation date, or at check-out. When a model is fitted on July 1, 2016, some training bookings are still unresolved and cannot supply a label.

Training rule. A booking is a training row if its planned stay ended before July 1, 2016. Its outcome is then known, and whether it is kept depends on dates only, never on whether it was canceled. This keeps 39,865 of 57,475 bookings (30.7% canceled). In this data every booking whose stay ended before the cutoff also has its status recorded before it. The 17,610 excluded bookings have a planned stay after the cutoff: 11,872 were still unresolved on July 1 and 5,738 had already been canceled. Excluding both groups matters. A cancellation is recorded before the planned stay, a check-out only at its end, so keeping the bookings whose outcome happens to be known early would keep mostly cancellations.

The cost is coverage, not label accuracy. Excluded bookings are long-lead (median 250 and 185 days against 38 for kept rows), so long-lead bookings are under-represented in training. Within each lead-time group, however, the kept rows cancel at close to the rate found once every outcome is known:

| Lead time (days), training window   | All bookings   | Kept for training   | Rate, all outcomes known   | Rate, kept rows   |
|:------------------------------------|:---------------|:--------------------|:---------------------------|:------------------|
| 0-7                                 | 9,936          | 9,864               | 10.1%                      | 10.0%             |
| 8-30                                | 8,288          | 7,944               | 26.5%                      | 26.4%             |
| 31-90                               | 13,319         | 11,669              | 35.7%                      | 35.6%             |
| 91-180                              | 12,402         | 6,997               | 43.2%                      | 45.6%             |
| >180                                | 13,530         | 3,391               | 54.2%                      | 54.0%             |

The overall kept rate (30.7%) is lower than the eventual rate (35.9%) because the mix shifts toward short-lead bookings, not because labels within a group are distorted. Above 180 days the model learns from 3,391 of 13,530 bookings.

Validation and test labels are read on October 1, 2017, a month after the last arrival in the archive, so every booking in each window has its final status and all are scored. Reading the validation labels on January 1, 2017 would instead drop 12,484 of 26,572 bookings (4,080 already canceled with a later planned departure and 8,404 unresolved) and change the cancellation rate from 37.65% to 26.19%. Labels read after fitting are used for scoring only.

A fixed 180-day outcome would change the target: 430 validation cancellations happen after 180 days. It is not used.

## 3. Features, models and tuning

Features: twelve original columns: hotel, lead_time, stays_in_weekend_nights, stays_in_week_nights, adults, children, babies, meal, market_segment, distribution_channel, reserved_room_type and arrival month (encoded as sine and cosine so December and January are neighbours). Columns that record the outcome or can change after booking are excluded: reservation status, booking_changes, assigned room, deposit type, adr, special requests, previous cancellations, customer type, country, agent, company and is_repeated_guest. tables/feature_availability.csv gives the reason for each of the 32 columns.

Preprocessing, fitted on the training rows only: numeric columns are median-imputed (only children has missing values, four in training) and standardized; categorical columns are one-hot encoded and unseen categories are ignored.

Models: a constant baseline that predicts the training cancellation rate (0.3075) for every booking; logistic regression (L2 penalty, lbfgs); and a random forest (100 trees, square-root features per split, seed 507). Log Loss is the primary metric because the models output probabilities. ROC-AUC measures ranking. Precision and Recall use the threshold 0.5.

Settings are tuned on the validation window: for each model, the grid setting with the lowest validation Log Loss is selected and frozen before the test window is scored. Models are not refitted on validation data.

Grid (final/tables/tuning_grid.csv): logistic regression C in {0.1, 1, 10}; random forest max depth in {5, 10, 20} and min leaf in {10, 50}. Validation Log Loss ranges 0.6085-0.6085 for logistic regression and 0.6087-0.6189 for the forest.

For logistic regression the penalty strength makes no measurable difference (Log Loss within 0.0001); C = 0.1 is selected. For the forest, larger leaves help, and the selected setting (depth 20, leaf 50) lies at the edge of the leaf-size grid.

## 4. Results

Validation scores are development scores, because the validation window was used to select settings. Test scores are final: the frozen models were scored on the test window once.

| Model               |   Validation Log Loss |   Validation AUC |   Test Log Loss |   Test AUC | Test Precision   | Test Recall   |
|:--------------------|----------------------:|-----------------:|----------------:|-----------:|:-----------------|:--------------|
| Constant baseline   |                0.6731 |           0.5    |          0.6325 |     0.5    | 0.0%             | 0.0%          |
| Logistic regression |                0.6085 |           0.699  |          0.598  |     0.6616 | 57.9%            | 6.8%          |
| Random forest       |                0.6087 |           0.7085 |          0.5724 |     0.7005 | 69.6%            | 10.0%         |

Validation n = 26,572 (37.65% canceled). Test n = 22,869 (32.65% canceled). Precision is 0 for the baseline because it predicts no cancellations.

Score differences with 95% intervals from a bootstrap that resamples whole booking weeks (2,000 resamples, fitted models held fixed). Negative Log Loss differences and positive AUC differences favor the first model.

| Difference                  | Validation                 | Test                       |
|:----------------------------|:---------------------------|:---------------------------|
| RF minus LR, Log Loss       | +0.0002 [-0.0063, +0.0066] | -0.0255 [-0.0302, -0.0214] |
| RF minus LR, AUC            | +0.0095 [+0.0008, +0.0175] | +0.0388 [+0.0310, +0.0497] |
| LR minus baseline, Log Loss | -0.0647 [-0.1026, -0.0350] | -0.0345 [-0.0479, -0.0202] |
| RF minus baseline, Log Loss | -0.0644 [-0.0997, -0.0366] | -0.0601 [-0.0721, -0.0472] |

Both models beat the baseline on both windows. On validation the two models tie in Log Loss (+0.0002) and the forest ranks slightly better (AUC +0.0095). On the test window the forest is clearly better, in Log Loss (-0.0255) and AUC (+0.0388), with intervals that exclude zero. Logistic regression's AUC falls from 0.699 to 0.662 across the windows while the forest's stays near 0.70.

At the 0.5 threshold both models flag few bookings (test Recall 6.8% for logistic regression and 10.0% for the forest), because most predicted probabilities are below 0.5 and the test window has a lower cancellation rate. Log Loss and AUC are the main comparison.

## Which original variables matter most?

On the validation window each original column is shuffled five times and the increase in Log Loss is recorded. Categorical columns are shuffled as a whole, and the month sine and cosine are shuffled together (figure: final/figures/02_permutation_importance.png).

| Original feature     |   Logistic regression |   Random forest |
|:---------------------|----------------------:|----------------:|
| lead_time            |                0.0535 |          0.0453 |
| hotel                |                0.0249 |          0.0097 |
| market_segment       |                0.0169 |          0.0215 |
| arrival_date_month   |                0.004  |          0.0077 |
| distribution_channel |                0.0043 |          0.0057 |

| Logistic regression contrast, other inputs fixed   |   Coefficient |   Odds ratio |
|:---------------------------------------------------|--------------:|-------------:|
| Lead time, +1 training SD (72.1 days)              |         0.449 |        1.567 |
| Resort Hotel versus City Hotel                     |        -0.704 |        0.495 |
| Direct versus Online TA                            |        -0.455 |        0.634 |
| Groups versus Online TA                            |         0.434 |        1.543 |

Lead time is the strongest predictor in both models, with more than twice the importance of any other column (0.0535 and 0.0453). Longer lead time, group bookings and city-hotel bookings go with higher odds of cancellation; direct and resort bookings go with lower odds. An odds ratio is not a probability multiplier. These are predictive associations, not causal effects, and correlated columns can share importance.

## 5. Calibration and subgroups

These checks were run on the saved predictions after the test window was scored (final/checks.py) and are descriptive: nothing was changed because of them.

| Window     | Model   |   Observed rate |   Mean predicted |   Calibration intercept |   Calibration slope |   ECE (deciles) |
|:-----------|:--------|----------------:|-----------------:|------------------------:|--------------------:|----------------:|
| Validation | LR      |           0.377 |            0.341 |                    0.11 |                0.88 |           0.041 |
| Validation | RF      |           0.377 |            0.314 |                    0.41 |                1.14 |           0.07  |
| Test       | LR      |           0.327 |            0.3   |                    0.15 |                1.02 |           0.028 |
| Test       | RF      |           0.327 |            0.294 |                    0.42 |                1.33 |           0.047 |

The intercept and slope come from a logistic regression of the outcome on the model's log-odds; perfect calibration is intercept 0 and slope 1. ECE is the size-weighted mean absolute gap between observed and predicted rates over ten equal-size bins.

![04_calibration.png](../figures/04_calibration.png)

Both models under-predict the test cancellation rate: the forest averages 29.4% and logistic regression 30.0%, against 32.6% observed. The forest's probabilities are too compressed (slope 1.33); its top decile averages 0.50 predicted against 0.61 observed. Logistic regression is better calibrated (slope 1.02, ECE 0.028 against 0.047). The forest is the better ranker; logistic regression gives the more trustworthy probabilities.

Subgroups are formed by hotel and by lead time, the strongest predictor and the dimension along which the archive's arrival-date cutoff removes bookings.

| Hotel (test)   | n      |   Observed rate |   RF AUC |   LR AUC |   RF observed - predicted |   LR observed - predicted | RF / baseline Log Loss   |
|:---------------|:-------|----------------:|---------:|---------:|--------------------------:|--------------------------:|:-------------------------|
| City Hotel     | 15,417 |           0.359 |    0.671 |    0.649 |                     0.028 |                     0.015 | 0.607 / 0.659            |
| Resort Hotel   | 7,452  |           0.258 |    0.752 |    0.673 |                     0.042 |                     0.05  | 0.501 / 0.577            |

| Lead time, days (test)   | n     |   Observed rate |   RF AUC in band |   LR AUC in band |   Lead time alone, AUC |   RF observed - predicted |   LR observed - predicted |
|:-------------------------|:------|----------------:|-----------------:|-----------------:|-----------------------:|--------------------------:|--------------------------:|
| 0-7                      | 4,323 |           0.08  |            0.61  |            0.574 |                  0.591 |                    -0.051 |                    -0.113 |
| 8-30                     | 4,559 |           0.303 |            0.659 |            0.613 |                  0.593 |                     0.019 |                     0.045 |
| 31-90                    | 6,415 |           0.393 |            0.615 |            0.584 |                  0.523 |                     0.04  |                     0.076 |
| 91-180                   | 6,381 |           0.435 |            0.635 |            0.598 |                  0.487 |                     0.089 |                     0.071 |
| >180                     | 1,191 |           0.375 |            0.514 |            0.511 |                  0.484 |                     0.05  |                    -0.05  |

The forest beats the baseline in both hotels and ranks resort bookings better than city bookings (0.752 against 0.671). Within lead-time bands up to 180 days the forest's AUC is only 0.61 to 0.66, and lead time alone reaches AUC 0.646 on the whole test window against 0.700 for the forest: most of the ranking comes from separating short-lead from long-lead bookings, and the other features add a real but small increment. Calibration errors change sign with lead time: logistic regression predicts 19% for bookings made 0-7 days ahead, which cancel 8% of the time, while both models under-predict bookings 31-180 days ahead by 4 to 9 points. The >180-day band cannot be judged: the models do not rank it (AUC 0.51), but only 37.5% of these bookings cancel against 54.2% in the training window once all outcomes are known, because a test booking only appears here if it was made early in 2017 and arrived by August.

By booking month the forest's test AUC runs from 0.649 to 0.732 and it under-predicts every month, with no sharp break. Arrival month is not used as a subgroup: because all test bookings were made January to May, each arrival month holds a narrow band of lead times, so slicing by it removes the main predictor by construction. This is why the forest's AUC falls to 0.53 for August arrivals; it is not a separate failure. 

## 6. Claims, recommendation and conditions of use

|   # | Claim                                                                   | Evidence                                                                                                                                                                                         | Status                                                             |
|----:|:------------------------------------------------------------------------|:-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:-------------------------------------------------------------------|
|   1 | Both models predict later bookings better than the training base rate.  | Test Log Loss: baseline 0.6325, LR 0.5980, RF 0.5724. Bootstrap: LR - baseline -0.0345 [-0.0479, -0.0202]; RF - baseline -0.0601 [-0.0721, -0.0472]. Holds in both hotels.                       | Supported for these two hotels, Jan-May 2017 bookings.             |
|   2 | The random forest ranks later bookings better than logistic regression. | Test RF - LR: Log Loss -0.0255 [-0.0302, -0.0214], AUC +0.0388 [+0.0310, +0.0497]; higher AUC in both hotels and every lead-time band. Validation: Log Loss tie, AUC +0.0095 [+0.0008, +0.0175]. | Supported on the test window, with the caveat in Section 7.        |
|   3 | Discrimination is moderate, and most of it comes from lead time.        | Test AUC 0.700 (RF), 0.662 (LR); lead time alone 0.646; RF within lead-time bands 0.61-0.66. Lead time has the largest permutation importance in both models.                                    | Supported, as predictive association.                              |
|   4 | Predicted probabilities can be read as cancellation rates.              | Test mean predicted 29.4% (RF), 30.0% (LR) against 32.6% observed; RF slope 1.33; errors change sign with lead time.                                                                             | Partly supported. Recalibrate before using probabilities as rates. |
|   5 | The 0.5 threshold gives a useful cancellation alert.                    | Test recall 6.8% (LR), 10.0% (RF).                                                                                                                                                               | Not supported; no threshold was chosen against a cost.             |
|   6 | The test scores come from an untouched holdout.                         | The window was scored on 2026-10-08 under the Midterm protocol.                                                                                                                                  | Not supported; see Section 7.                                      |
|   7 | Scores would hold at the moment of booking.                             | Fields were rebuilt near arrival; booking date is a proxy; no creation-time snapshot exists.                                                                                                     | Not tested.                                                        |
|   8 | The associations are causal, or transfer to other hotels and years.     | Observational records from two Portuguese hotels, 2015-2017; no external validation.                                                                                                             | Not supported.                                                     |

Recommendation: hold. The analytical findings are supported (claims 1, 2 and 3): on bookings made after the training period a simple model beats the base rate, the forest ranks better than logistic regression, and lead time carries most of the signal. Acting on the predictions is not yet justified, for three reasons in order of weight. First, booking-time performance is untested (claim 7): the features are values rebuilt near arrival, and this archive cannot fix that. Second, the probabilities are biased in ways that depend on lead time (claim 4), which would mislead any use that reads them as rates, such as setting overbooking levels. Third, the final test is a second look at the window (claim 6). We do not recommend reject, because the model beats the baseline consistently across hotels, lead-time bands and booking months, and we do not recommend use, for the reasons above.

The recommendation would move to conditional use as a ranking aid if the hotel scores the model prospectively on booking-time data for at least one season, recalibrates it on recent bookings, and chooses any alert threshold from the actual costs of a missed cancellation and an unnecessary intervention.

Do not use the model or analysis: (1) to score bookings at the moment they are made, until it has been tested on data recorded at that moment; (2) as literal probabilities, for example for overbooking; (3) for bookings made more than about 180 days ahead, which it does not rank and which the archive cannot represent; (4) with the default 0.5 threshold; (5) for other hotels, countries or periods, or after a shift in channel or segment mix (the rate already moved from 37.7% to 32.6% between validation and test); (6) for causal or policy questions such as limiting booking horizons or changing deposit rules; (7) to refuse or charge individual guests on the basis of a score.

## 7. Limits, prior test exposure and reproducibility

Prior scoring of the test window. On 2026-10-08, under the Midterm protocol (docs/FINAL_EVALUATION_PROTOCOL.md), the Midterm logistic regression was scored on the same booking window, 2017-01-01 to 2017-05-31: 22,541 of 22,869 bookings, Log Loss 0.5968, AUC 0.6644, baseline 0.6328 (tables/final_test_metrics.csv). The Final protocol (final/PROTOCOL.md) kept the Midterm training rule but changed the features, the validation label date and the model set after that result was known. Settings were still selected on validation only and frozen before the test was scored, but the Final test is a second look at this window, not a first one. The only never-scored bookings, the 3,696 made from June 2017, are almost all short-lead because of the August 2017 arrival cutoff, so they cannot serve as a fresh test set.

Timing of features: the archive reflects values near arrival, so predictors can include later amendments and dates are proxies. Selection: the archive is defined by arrival date, so bookings made in a window but arriving after August 2017 are absent. This removes long-lead bookings, most of all in the later test window, which has a lower cancellation rate; score levels therefore differ between windows. Dependence: group bookings and repeat guests make bookings dependent, which the week-block bootstrap does not remove, and no intervals were computed for subgroups. Scope: two hotels and one period; associations, not causal effects.

python run_final.py (Python 3.13, final/requirements.txt) audits the data, tunes on validation, freezes the settings, scores the test window once, runs the calibration and subgroup checks and rebuilds the tables, figures and this report. python -m unittest discover -s tests -v runs the tests. final.analysis.verify() rebuilds the populations from the raw file and recomputes every score.

[1] Antonio, de Almeida and Nunes (2019). Hotel booking demand datasets. Data in Brief 22, 41-49. https://doi.org/10.1016/j.dib.2018.11.126. [2] TidyTuesday, Hotels, 2020-02-11. https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11.
