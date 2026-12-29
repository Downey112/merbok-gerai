"""Load every table into MongoDB with validation and indexes, and check the counts match."""
import pandas as pd, pymongo
from config import *
TABLES = {"zones": (OUT/"zones.csv", ["hex"]), "crops_area": (RAW/"crops_district_area.csv", ["date", "crop_type", "crop_species"]),
    "crops_production": (RAW/"crops_district_production.csv", ["date", "crop_type", "crop_species"]), "income": (RAW/"hies_district.csv", ["date"]),
    "predictions": (OUT/"predictions.csv", ["hex", "target"]), "simulations": (OUT/"simulation.csv", ["hex", "product", "format"]),
    "assumptions": (ROOT/"assumptions.csv", ["name"]), "sources": (ROOT/"docs/sources.csv", ["key"])}
def load():
    db = pymongo.MongoClient(MONGO, serverSelectionTimeoutMS=8000)[DB]
    for n, (path, key) in TABLES.items():
        if not path.exists(): print("skip", n); continue
        d = pd.read_csv(path); rows = d.astype(object).where(d.notna(), None).to_dict("records")
        db.drop_collection(n); c = db.create_collection(n, validator={"$jsonSchema": {"bsonType": "object", "required": key}})
        c.create_index([(k, 1) for k in key], unique=True); c.insert_many(rows)
        assert c.count_documents({}) == len(d), n; print(n, len(d))
    return db
if __name__ == "__main__": load()
