# Create the four datasets (if missing) and give the dashboard account read access to marts and forecasts.
import sys

from google.cloud import bigquery

project, loc = sys.argv[1], sys.argv[2]
reader = sys.argv[sys.argv.index("--reader") + 1] if "--reader" in sys.argv else None
c = bigquery.Client(project=project)
for name in ["raw", "staging", "marts", "forecasts"]:
    ds = bigquery.Dataset(f"{project}.{name}")
    ds.location = loc
    ds = c.create_dataset(ds, exists_ok=True)
    if reader and name in ("marts", "forecasts"):
        entries = list(ds.access_entries)
        if not any(e.entity_id == reader for e in entries):
            entries.append(bigquery.AccessEntry("READER", "userByEmail", reader))
            ds.access_entries = entries
            c.update_dataset(ds, ["access_entries"])
    print(name, ds.location, "ok")
