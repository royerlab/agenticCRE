import re
from agenticcre.sdk.tools.motif_window_tools import _revcomp, _consensus_to_regex
rev = _revcomp("ARTC")
pattern = re.compile(_consensus_to_regex(rev))
print(rev)  # GART; correct reverse complement is GAYT
print(pattern.fullmatch("GACT"))  # None: genuine reverse hit missed
print(pattern.fullmatch("GAGT"))  # Match: spurious reverse hit
