import re
from unittest.mock import patch
from agenticcre.sdk.tools import motif_window_tools as mw
motif = {"motif": "TEST", "tfs": ["test_tf"], "direct_tfs": ["test_tf"],
         "regex_fwd": re.compile("ACGTAC"), "regex_rev": re.compile("GTACGT"), "length": 6}
with patch.object(mw, "_load_cisbp_zebrafish", return_value=[motif]):
    result = mw.score_motif_windows("N"*8 + "ACGTAC" + "N"*6, "zebrafish", window=10, stride=10, top_k=1)
    print(result["windows"][0])
# sequence NNNNNNNNAC has hit_count=1 and motif span [8,14), outside [0,10).
