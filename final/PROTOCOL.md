# Protocol

Written 2026-11-29, before any of the Final models below was scored on the test set. `final/tables/selected_settings.json` records this file's SHA-256, and `final/test_eval.py` refuses to run if the file has changed since.

Prior exposure of the test window: the same booking window (2017-01-01 to 2017-05-31) was scored once before, on 2026-10-08, under the Midterm protocol (`docs/FINAL_EVALUATION_PROTOCOL.md`): the Midterm logistic regression (C = 1) had Log Loss 0.5968 and AUC 0.6644 on 22,541 bookings (`tables/final_test_metrics.csv`). This protocol was written after that result was known, so the Final test is a second look at the window, not a first one.

Amended 2026-11-30, after the Final test was scored: the two paragraphs above were reworded to disclose the prior exposure. No setting, feature, rule, threshold or other part of the protocol changed, and the recorded SHA-256 was updated to the amended file.

## Question

Which booking characteristics predict cancellation or no-show, and how well can a model trained on earlier bookings rank and price the risk of later bookings? Retrospective analysis; no causal or deployment claim.

## Data and target

TidyTuesday `hotels.csv` (Antonio, de Almeida and Nunes, 2019): 119,390 bookings, two Portuguese hotels, arrivals July 2015 to August 2017. One row is one booking. Target `is_canceled` = 1 for Canceled or No-Show, 0 for Check-Out.

Derived dates: `booking_date = arrival_date - lead_time` (a proxy for creation time); `planned_departure = arrival_date + weekend nights + week nights`; `status_date = reservation_status_date`.

## Split by booking date

| Role | Booking dates | Use |
| --- | --- | --- |
| Train | 2015-07-01 to 2016-06-30 | fit models |
| Validation | 2016-07-01 to 2016-12-31 | tune settings; development scores |
| Test | 2017-01-01 to 2017-05-31 | final scores, scored once |

Booking dates from 2017-06-01 are not used.

## Training rule

The fit origin is 2016-07-01. A booking is a training row only if its planned departure is before the fit origin, so its outcome is known and the selection depends on dates alone, not on whether the booking was canceled. Rows are not kept or dropped according to their label.

## Evaluation rule

Validation and test labels are read at 2017-10-01, one month after the last arrival in the archive, so every booking in the window has its final status. All bookings in the window are scored; none are dropped for outcome timing. Later labels are used for scoring only, never for fitting.

## Models and tuning

Constant baseline (training cancellation rate); logistic regression (L2, lbfgs); random forest (100 trees, `max_features=sqrt`, seed 507). Twelve original features (hotel, lead_time, weekend and week nights, adults, children, babies, meal, market_segment, distribution_channel, reserved_room_type, arrival month as sine/cosine). Imputation, scaling and one-hot encoding are fit on the training rows only.

Grid, scored on the validation set; the setting with the lowest validation Log Loss is selected for each model:

- Logistic regression: C in {0.1, 1, 10}.
- Random forest: max_depth in {5, 10, 20} x min_samples_leaf in {10, 50}.

The selected settings are saved before the test is opened. No refit on validation data.

## Metrics

Log Loss (primary), ROC-AUC, and Precision and Recall at probability 0.5 (Precision is 0 when nothing is predicted positive). Week-block bootstrap (booking weeks resampled with replacement, 2,000 resamples, fitted models fixed) for score differences. Permutation importance on the validation set: each original column shuffled 5 times, increase in Log Loss.

## Test

The frozen constant baseline, logistic regression and random forest are scored once on the test set. No setting, feature, rule or threshold changes after that.
