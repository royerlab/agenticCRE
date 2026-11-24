python - <<'CHECK'
import json, urllib.request
from agenticcre.paths import artifact
from agenticcre.cli.fetch_data import expected_checksum
rec = artifact("daniodecima_checkpoint")
url = "https://zenodo.org/api/records/" + str(rec["source"]["record_id"])
with urllib.request.urlopen(url) as response:
    record = json.load(response)
print([(f["key"],f["checksum"]) for f in record["files"] if f["key"] == rec["source"]["filename"]])
print("enforced manifest pin:", expected_checksum(rec))
print(rec["notes"])
CHECK
