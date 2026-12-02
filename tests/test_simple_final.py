import unittest
import numpy as np
import pandas as pd
from final import analysis as f
from final import uncertainty as u


class FinalTimingTests(unittest.TestCase):
    def test_verifier_rebuilds_expected_ids_and_labels_from_raw_records(self):
        d=pd.DataFrame({'row_id':[1,2,3,4],
            'booking_date':pd.to_datetime(['2016-06-01','2016-07-01','2016-12-01','2017-01-01']),
            'status_date':pd.to_datetime(['2016-06-20','2016-07-20','2017-02-01','2017-02-01']),
            'planned_departure':pd.to_datetime(['2016-06-20','2016-07-20','2017-02-01','2017-02-01']),
            'is_canceled':[0,0,1,0]})
        correct=d.loc[[1,2],['row_id','booking_date','is_canceled']].copy()
        self.assertEqual(f.verify_sample_identity(d,correct)[1].row_id.tolist(),[2,3])
        for changed in [correct.iloc[[1]],correct.assign(is_canceled=[1,1]),
                        correct.assign(row_id=[2,4]),correct.iloc[::-1]]:
            with self.subTest(ids=changed.row_id.tolist()),self.assertRaises(AssertionError):
                f.verify_sample_identity(d,changed)

    def fixture(self):
        return pd.DataFrame({
            'booking_date': pd.to_datetime(['2016-12-01']*6),
            'status_date': pd.to_datetime(['2016-12-20','2016-12-20','2017-01-01','2017-01-01','2016-11-30',None]),
            'planned_departure': pd.to_datetime(['2016-12-20','2017-02-01','2016-12-20','2017-02-01','2016-12-20','2016-12-20'])})

    def test_mutually_exclusive_reasons_and_strict_cutoff(self):
        z = f.maturity_reasons(self.fixture(), '2017-01-01')
        self.assertEqual(z.tolist(), ['retained_both','canceled_stay_pending',
            'departure_passed_status_pending','both_pending','date_inconsistent','missing_date'])

    def test_delayed_labels_are_for_evaluation_only(self):
        d = self.fixture()
        self.assertEqual(f.eligible(d,'2017-01-01').sum(), 1)
        self.assertEqual(f.eligible(d,'2017-10-01').sum(), 4)

    def test_train_gate_does_not_import_future_labels(self):
        d = self.fixture()
        self.assertEqual(len(f.select_training(d)), 0)  # all bookings follow the fitting origin
        d['booking_date'] = pd.Timestamp('2016-06-01')
        d['status_date'] = pd.to_datetime(['2016-06-30','2016-07-01','2017-01-01','2017-01-01','2016-05-30',None])
        d['planned_departure'] = pd.to_datetime(['2016-06-30','2016-06-30','2016-06-30','2017-02-01','2016-06-30','2016-06-30'])
        # only the stay that is over with a status recorded before July 1 is kept
        self.assertEqual(f.select_training(d).index.tolist(), [0])

    def test_training_rule_does_not_depend_on_the_label(self):
        d = pd.DataFrame({'booking_date': pd.to_datetime(['2016-06-01']*4),
            'planned_departure': pd.to_datetime(['2016-06-20','2016-06-20','2016-07-20','2016-07-20']),
            'status_date': pd.to_datetime(['2016-06-10','2016-06-20','2016-06-10','2016-07-20']),
            'is_canceled': [1,0,1,0]})
        # canceled and completed stays are kept alike if the stay is over; neither is kept if it is not
        self.assertEqual(f.select_training(d).index.tolist(), [0,1])


class FinalFeatureTests(unittest.TestCase):
    def test_month_is_one_permutation_input_for_two_cycles(self):
        d = pd.DataFrame({'arrival_date_month':['January','July']})
        a = f.calendar_features(d)
        b = f.calendar_features(d.iloc[::-1].reset_index(drop=True))
        self.assertTrue(np.allclose(a.arrival_month_sin,b.arrival_month_sin.iloc[::-1]))
        self.assertTrue(np.allclose(a.arrival_month_cos,b.arrival_month_cos.iloc[::-1]))
        self.assertIn('arrival_date_month', f.RAW_FEATURES)
        self.assertNotIn('arrival_month_sin', f.RAW_FEATURES)

    def test_unapproved_features_are_rejected(self):
        for c in ['reservation_status','adr','deposit_type','previous_cancellations','is_repeated_guest']:
            with self.assertRaises(ValueError):
                f.build_model('LR',features=f.RAW_FEATURES+[c])

    def test_imputation_is_fitted_on_train_and_unknown_categories_work(self):
        d = pd.DataFrame({c:[1.,2.,np.nan,4.] for c in f.RAW_NUMERIC})
        for c in f.RAW_CATEGORICAL: d[c] = ['A','B','A','B']
        d['arrival_date_month'] = ['January']*4
        m=f.build_model('LR').fit(d,[0,1,0,1])
        v=d.copy();v['children']=[1000.,np.nan,2000.,3000.];v['hotel']='unseen'
        self.assertTrue(np.isfinite(m.predict_proba(v)).all())
        imputer=m.named_steps['preprocess'].named_transformers_['numeric'].named_steps['impute']
        self.assertEqual(imputer.statistics_[f.NUMERIC.index('children')], 2.)


class BootstrapTests(unittest.TestCase):
    def data(self):
        rng=np.random.default_rng(1)
        dates=pd.Series(pd.date_range('2016-07-01',periods=400,freq='D'))
        y=rng.integers(0,2,400)
        good=np.clip(y*0.7+(1-y)*0.3+rng.normal(0,.05,400),.01,.99)   # informative
        bad=np.full(400,.5)                                            # uninformative
        return dates,y,{'good':good,'bad':bad,'same':bad.copy()}

    def test_clusters_are_whole_booking_weeks(self):
        dates,_,_=self.data()
        clusters=u.week_clusters(dates)
        self.assertEqual(sum(len(c) for c in clusters),400)
        self.assertEqual(len(set(np.concatenate(clusters))),400)
        for c in clusters:
            self.assertEqual(dates.iloc[c].dt.to_period('W').nunique(),1)

    def test_identical_models_have_zero_difference_interval_covering_zero(self):
        dates,y,preds=self.data()
        r=u.paired_week_bootstrap(y,preds,u.week_clusters(dates),[('same','bad','same','log_loss')],replicates=30).iloc[0]
        self.assertEqual((r.point_estimate,r.lower_2_5,r.upper_97_5),(0,0,0))
        self.assertFalse(r.excludes_zero)

    def test_better_model_interval_excludes_zero_and_is_reproducible(self):
        dates,y,preds=self.data()
        args=(y,preds,u.week_clusters(dates),[('g','good','bad','log_loss')])
        a=u.paired_week_bootstrap(*args,replicates=40).iloc[0]
        b=u.paired_week_bootstrap(*args,replicates=40).iloc[0]
        self.assertLess(a.point_estimate,0)
        self.assertTrue(a.excludes_zero and a.upper_97_5<0)
        self.assertEqual(a.lower_2_5,b.lower_2_5)

    def test_same_comparison_name_with_two_metrics_keeps_separate_intervals(self):
        dates,y,preds=self.data()
        r=u.paired_week_bootstrap(y,preds,u.week_clusters(dates),
            [('good vs bad','good','bad','log_loss'),('good vs bad','good','bad','auc')],replicates=30)
        ll,auc=r.iloc[0],r.iloc[1]
        self.assertLess(ll.upper_97_5,0)      # Log Loss difference is negative
        self.assertGreater(auc.lower_2_5,0)   # AUC difference is positive


if __name__=='__main__': unittest.main()
