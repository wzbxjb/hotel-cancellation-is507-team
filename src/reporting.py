"""Midterm claim-evidence table and key results, computed from the saved analysis tables."""
import json
from .utils import *

def write_report():
    get=lambda name:pd.read_csv(ROOT/'tables'/name)
    metrics=get('validation_metrics.csv'); m=metrics.set_index('model').loc['Logistic primary']; b=metrics.set_index('model').loc['Dummy prior']
    tr=read_partition('train'); va=read_partition('validation')
    split=get('split_counts.csv'); audit=get('development_audit.csv').set_index('check')['count']
    ci=get('week_cluster_bootstrap.csv').set_index('metric')
    ranks=get('ranking_capacity.csv'); r=ranks.iloc[1]
    sg=get('subgroup_metrics.csv'); hotel=sg[sg.grouping.eq('hotel')]
    miss=get('raw_missing_tokens.csv'); spec=get('model_specification.csv').iloc[0]
    f=lambda v:f'{v:.3f}'
    pct=lambda v:f'{100*v:.2f}%'
    metric_table=metrics[['model','n','roc_auc','average_precision','accuracy','recall','precision','brier','log_loss']].to_markdown(index=False,floatfmt='.4f')
    claims=pd.DataFrame([
        ['Logistic scores show modest discrimination on the eligible retrospective validation cohort.',f"AUC {m.roc_auc:.4f}; Dummy {b.roc_auc:.4f}; approximate week-bootstrap interval [{ci.loc['roc_auc','lower_2_5']:.4f}, {ci.loc['roc_auc','upper_97_5']:.4f}].",'Supported for this cohort only.','tables/validation_metrics.csv; tables/week_cluster_bootstrap.csv'],
        ['The default 0.5 threshold is unsuitable for a high-recall non-completion alert.',f"TP={int(m.tp)}, FN={int(m.fn)}, recall={pct(m.recall)}; accuracy={pct(m.accuracy)}.",'Supported descriptive failure; operational cost still unknown.','figures/04_confusion_matrix.png'],
        ['Ranking may be more useful than the default hard decisions.',f"Top 10% precision={pct(r.precision_at_k)}, recall={pct(r.recall_at_k)}, overall prevalence={pct(m.prevalence)}.",'Exploratory retrospective result; capacity and utility unvalidated.','tables/ranking_capacity.csv'],
        ['This is a valid deployed reservation-time model.','No original feature snapshots or confirmed creation timestamps.','Not supported; HOLD deployment.','tables/prediction_time_leakage_audit.csv'],
        ['A feature causes customers to cancel.','Observational records, no intervention or identification design.','Not supported.','final/deliverables/IS507_Final_Report.md'],
        ['The same performance applies to all hotels, countries, or future years.','Two specific Portuguese hotels; arrival-window selection; no external validation.','Not supported.','docs/SOURCES.md'],
        ['Deduplication resolves repeated-guest dependence.','Exact-row sensitivity is available; guest/group IDs are absent.','Not supported; dependence persists.','tables/development_audit.csv'],
        ['Final-test performance is known.','Final holdout not scored.','Not evaluated.','data/processed/HOLDOUT_POLICY.md'],
    ],columns=['claim','evidence','status_or_limit','artifact'])
    table(claims,'claim_evidence.csv')
    summary=dict(train_n=len(tr),validation_n=len(va),train_prevalence=float(tr.is_canceled.mean()),validation_prevalence=float(va.is_canceled.mean()),auc=float(m.roc_auc),recall=float(m.recall),accuracy=float(m.accuracy),holdout_n=int(split.set_index('partition').loc['final_holdout','n']),recommendation='HOLD',course_assignment_screenshot_verified=False)
    (ROOT/'tables/KEY_RESULTS.json').write_text(json.dumps(summary,indent=2))
    return summary

if __name__=='__main__': print(write_report())
