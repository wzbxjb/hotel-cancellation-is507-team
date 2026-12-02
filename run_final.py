"""Run the Final analysis: tune on validation, freeze, score the test once, report."""
import os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/final_matplotlib'))
from final.analysis import run, verify, figures

if __name__=='__main__':
    run()                                  # audit, tune on validation, freeze settings
    from final.test_eval import run as run_test
    run_test()                             # frozen models, test window, scored once
    from final.uncertainty import run as run_uncertainty
    run_uncertainty()
    figures()
    from final.checks import main as run_checks
    run_checks()                           # calibration and subgroup checks on the saved predictions
    print(verify())
    from final.report import build
    build()
