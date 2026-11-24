import os, tempfile
from pathlib import Path
from unittest.mock import patch
from agenticcre import paths
from agenticcre.data import paths as data_paths
with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"AGENTICCRE_DATA_DIR":tmp}), patch.object(data_paths,"_local_config",return_value={}), patch.object(data_paths,"_shared_config",return_value={}):
    os.environ.pop("AGENTICCRE_HG38_FASTA",None)
    fasta=paths.cache_path("human_grch38_fasta")
    fasta.parent.mkdir(parents=True); fasta.write_text(">chr1\nACGT\n")
    print(paths.resolve("human_grch38_fasta"))  # existing cached file
    print(data_paths.resolve("hg38_fasta"))     # None

