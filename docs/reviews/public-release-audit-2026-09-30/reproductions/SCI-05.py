import numpy as np
from agenticcre.sdk.qc import compute_qc
seq = "".join(np.random.RandomState(500).choice(list("ACGT"), size=200))
for value in (float("nan"), float("inf")):
    report = compute_qc(seq, target_mean=value, background_mean=0.2)
    print(value, report.overall_status, report.composite_score, report.component_scores)
# Both are PASS, score1.0, expression1.0, specificity1.0.
print(compute_qc("").to_dict())  # empty sequence also PASS
