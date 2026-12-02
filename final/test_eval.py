"""Score the frozen models on the test window, once.

Reads the settings frozen by final.analysis.run() and refuses to run if the protocol changed since.
No setting, feature or rule is changed here.
"""
import hashlib
import json

import joblib
import numpy as np
import pandas as pd

from final.analysis import (OUT, RAW_FEATURES, load_all, maturity_reasons, save_table, scores,
                            test_cohort, OBS_END, VAL_END, TEST_END)


def run():
    settings = json.loads((OUT/'tables/selected_settings.json').read_text())
    protocol_sha = hashlib.sha256((OUT/'PROTOCOL.md').read_bytes()).hexdigest()
    assert settings['protocol_sha256'] == protocol_sha, 'Protocol changed after the settings were frozen'
    d = load_all()
    window = d.loc[d.booking_date.ge(VAL_END) & d.booking_date.lt(TEST_END)]
    reasons = maturity_reasons(window, OBS_END).value_counts().rename('n').rename_axis('reason').reset_index()
    save_table(reasons, 'test_cohort_counts.csv')
    test = test_cohort(d)
    models = {k: joblib.load(OUT/'models'/f'{k}.joblib') for k in ['LR', 'RF']}
    pred = test[['row_id', 'booking_date', 'is_canceled']].copy()
    pred['p_constant'] = settings['training_prior']
    for name, model in models.items():
        pred['p_'+name] = model.predict_proba(test[RAW_FEATURES])[:, 1]
    pred.to_csv(OUT/'tables/test_predictions.csv', index=False)
    rows = [dict(model=name, **scores(test.is_canceled, pred['p_'+name])) for name in ['constant', 'LR', 'RF']]
    metrics = save_table(pd.DataFrame(rows), 'test_metrics.csv')
    print(metrics[['model', 'n', 'rate', 'log_loss', 'auc', 'precision', 'recall']].round(4).to_string(index=False))
    return metrics


if __name__ == '__main__':
    run()
