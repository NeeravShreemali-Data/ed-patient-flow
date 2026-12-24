"""Turn Synthea's encounter file into the list of emergency cases the simulation uses.

Kept: every encounter Synthea classes as emergency in its ten-year history, except obstetric ones
(in Ontario hospitals those go to the birthing unit). Ten years of visits from the synthetic
population are treated as one year at one hospital, so original dates are not used and repeat
visits cannot be studied. No names, addresses or other identifiers are carried over.
"""
import sys

import pandas as pd

from .config import RAW_DIR, SEED_DIR

NOT_RECORDED = "NOT RECORDED"


def load_reason_map() -> pd.DataFrame:
    return pd.read_csv(SEED_DIR / "reason_map.csv")


def build_cases(encounters: pd.DataFrame, patients: pd.DataFrame) -> pd.DataFrame:
    e = encounters[encounters["ENCOUNTERCLASS"] == "emergency"]
    e = e[~e["DESCRIPTION"].str.startswith("Obstetric")].drop_duplicates("Id")
    d = e.merge(patients[["Id", "BIRTHDATE", "GENDER"]], left_on="PATIENT", right_on="Id",
                how="inner", validate="m:1", suffixes=("", "_p"))
    if len(d) != len(e):
        raise ValueError(f"{len(e) - len(d)} emergency encounters have no patient record")
    start, birth = pd.to_datetime(d["START"]).dt.tz_localize(None), pd.to_datetime(d["BIRTHDATE"])
    d["age"] = ((start - birth).dt.days // 365.25).clip(lower=0).astype(int)
    d["reason"] = d["REASONDESCRIPTION"].fillna(NOT_RECORDED)
    out = d.sort_values("Id")[["age", "GENDER", "reason"]].rename(columns={"GENDER": "sex"})
    unknown = set(out["reason"]) - set(load_reason_map()["synthea_reason"])
    if unknown:
        raise ValueError(f"Reasons missing from reason_map.csv: {sorted(unknown)}")
    return out.reset_index(drop=True)


def with_map(cases: pd.DataFrame) -> pd.DataFrame:
    return cases.merge(load_reason_map(), left_on="reason", right_on="synthea_reason",
                       how="left", validate="m:1").drop(columns="synthea_reason")


if __name__ == "__main__":
    src = RAW_DIR if len(sys.argv) < 2 else __import__("pathlib").Path(sys.argv[1])
    cases = build_cases(pd.read_csv(src / "encounters.csv", low_memory=False), pd.read_csv(src / "patients.csv"))
    cases.to_csv(SEED_DIR / "ed_cases.csv", index=False)
    print(f"{len(cases):,} emergency cases written")
