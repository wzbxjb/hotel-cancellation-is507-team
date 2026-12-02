# Hotel Cancellation Prediction - IS 507 Final Project (Group 16)

Zhe Wang and Zhengxuan Du.

We predict whether a hotel booking will be canceled (or end as a no-show) from bookings made earlier, and identify which recorded variables matter most. Data: TidyTuesday `hotels.csv` (Antonio, de Almeida and Nunes, 2019), 119,390 bookings from a resort hotel and a city hotel in Portugal. One row is one booking.

## Design

- Chronological split by booking date: train 2015-07 to 2016-06, validation 2016-07 to 2016-12, test 2017-01 to 2017-05.
- Training rows: bookings whose planned departure is before the fit origin (2016-07-01). The choice does not depend on the outcome.
- Validation and test labels are read on 2017-10-01, so every booking in each window is scored.
- Models: constant baseline, logistic regression, random forest. Settings are tuned on the validation window (lowest Log Loss), frozen, then the test window is scored once.
- Selected settings: logistic regression C = 0.1; random forest max depth 20, min leaf 50, 100 trees, seed 507.

## Results

Validation scores are development scores; test scores are final.

| Model               |   Validation Log Loss |   Validation AUC |   Test Log Loss |   Test AUC |
|:--------------------|----------------------:|-----------------:|----------------:|-----------:|
| Constant baseline   |                0.6731 |           0.5    |          0.6325 |     0.5    |
| Logistic regression |                0.6085 |           0.699  |          0.598  |     0.6616 |
| Random forest       |                0.6087 |           0.7085 |          0.5724 |     0.7005 |

Lead time is the strongest predictor in both models (permutation importance on the validation window). Recommendation: **hold**. The findings are supported, but booking-time performance is untested, the probabilities need recalibration, and the test window was scored once before under the Midterm protocol. See the report for the bootstrap intervals, calibration and subgroup checks, the claim-evidence table, the conditions of use and the limits.

## Folder layout

| Path | Contents |
|---|---|
| `final/deliverables/` | Final report ([PDF](final/deliverables/IS507_Final_Report.pdf), [Markdown](final/deliverables/IS507_Final_Report.md)), [slides](final/deliverables/IS507_Final_Presentation.pptx), [8-minute talk outline](final/deliverables/IS507_Final_Talk_8min.md) |
| `final/IS507_Final_Notebook.ipynb` | Final analysis walked through step by step; recomputes every key number from the saved tables (read-only, about 3 minutes) |
| `final/` | Final code: `analysis.py` (data, tuning, validation), `test_eval.py` (test, scored once), `uncertainty.py` (bootstrap), `checks.py` (calibration, subgroups), `report.py` (report PDF), `slides/build_presentation.py`; plus `PROTOCOL.md` (evaluation protocol) and `SOURCES.md` (data lineage) |
| `final/tables/`, `final/figures/`, `final/models/` | Final outputs |
| `notebooks/01-06` | Midterm notebooks: data audit, EDA, preprocessing, logistic baseline, error analysis, test evaluation |
| `src/`, `tables/`, `figures/` | Midterm code and its outputs |
| `data/raw/` | Raw data and `PROVENANCE.json` (source URL, SHA-256) |
| `docs/` | Midterm evaluation protocol, data sources and data dictionary |
| `tests/` | Unit tests for the split, training rule, features and bootstrap |

The Final project reuses the Midterm data pipeline (`src/utils.py`) and its training rule (train only on bookings whose planned stay ended before July 1, 2016), and changes the features, the validation label-reading date and the model set; the Midterm files are kept so the progression can be traced.

## Reproduce

Python 3.13. From the project root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r final/requirements.txt
python -m unittest discover -s tests -v
python run_final.py      # Final analysis, verification and report (several minutes)
python run_all.py        # optional: Midterm analysis, needed before running notebooks 01-06
```

`run_final.py` audits the data, tunes on the validation window, freezes the settings, scores the test window, runs the bootstrap and the calibration and subgroup checks, verifies the outputs and rebuilds the report. No network or GPU is needed. `python -c 'from final.analysis import verify; print(verify())'` re-runs the checks alone.
