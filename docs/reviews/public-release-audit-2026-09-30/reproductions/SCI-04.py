import re
from unittest.mock import patch
from agenticcre.sdk.tools import motif_window_tools as mw
motif = {"motif": "TEST", "tfs": ["test_tf"], "direct_tfs": ["test_tf"],
         "regex_fwd": re.compile("AAAA"), "regex_rev": re.compile("TTTT"), "length": 4}
with patch.object(mw, "_load_cisbp_zebrafish", return_value=[motif]):
    print(mw._scan_cisbp("AAAAA"))  # reports position0 only; position1 also matches
