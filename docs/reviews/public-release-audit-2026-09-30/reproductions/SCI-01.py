from unittest.mock import patch
from agenticcre.sdk.tools import jaspar_tools as jaspar
from agenticcre.sdk.tools.motif_window_tools import score_motif_windows
with patch.object(jaspar, "_load_jaspar_motifs", side_effect=ImportError("missing pyjaspar")):
    direct = jaspar.jaspar_scan("TTTCAGCTGTTT")
    window = score_motif_windows("TTTCAGCTGTTT", "human", window=20)
    print(direct["database"], direct["database_is_real"])
    print(window)  # JASPAR2024 label; fallback warning/provenance absent
print(score_motif_windows("ACGTZ", "human", window=20))  # success, zero hits
