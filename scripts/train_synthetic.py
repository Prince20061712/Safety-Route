"""Synthetic count experiment only. Run from the project root as a module."""
import hashlib
import json
from pathlib import Path

import h3
import numpy as np
import pandas as pd
import xgboost as xgb

DATA = Path("data/india/mumbai")
OUT = Path("models_store/mumbai_mmr/synthetic_demo")
LABEL = "Synthetic-data ML demo — not real crash risk / not for navigation decisions"
FEATURES = ["prior_half_mean", "last_half", "last_quarter", "active_month_fraction"]
PARAMS = dict(objective="count:poisson", eval_metric="poisson-nloglik", max_depth=2,
              learning_rate=0.06, min_child_weight=5, reg_lambda=3,
              tree_method="hist", seed=42, nthread=1)


def build(events, month):
    prior = events[events.month < month]
    target = events[events.month.between(month, month+5)]
    groups = prior.groupby("cell")
    frame = pd.DataFrame({"prior_half_mean": groups.size() * 6 / month,
                          "active_month_fraction": groups.month.nunique() / month})
    # A zero means no rows in this time window for a previously observed cell.
    for key, length in [("last_half", 6), ("last_quarter", 3)]:
        counts = prior[prior.month >= month-length].groupby("cell").size()
        frame[key] = counts.reindex(frame.index, fill_value=0)
    frame["count"] = target.groupby("cell").size().reindex(frame.index, fill_value=0)
    frame["start"] = str((pd.Timestamp("2022-01-01")+pd.DateOffset(months=month)).date())
    frame["split"] = "test" if month == 24 else "train"
    frame["synthetic"] = True
    return frame.reset_index()


def evaluate(y, pred):
    return {"mae": float(np.mean(abs(y-pred))), "rmse": float(np.sqrt(np.mean((y-pred)**2))),
            "mean_poisson_deviance": float(2*np.mean(pred-y+y*np.log(np.maximum(y,1)/pred)))}


def main():
    raw = DATA/"raw/sample_accidents_mumbai.csv"
    df = pd.read_csv(raw)
    ts = pd.to_datetime(df.date+" "+df.time, format="%Y-%m-%d %H:%M:%S")
    if (len(df)!=1500 or df.accident_id.isna().any() or not df.accident_id.is_unique
            or not ts.between("2022-01-01","2024-07-01", inclusive="left").all()
            or not df.latitude.between(18.89,19.275).all()
            or not df.longitude.between(72.75,73.05).all()
            or df.duplicated(["date","time","latitude","longitude"]).any()):
        raise ValueError("Unexpected synthetic source. Review dates, coordinates and duplicates.")
    df["timestamp"] = ts
    df["month"] = (ts.dt.year-2022)*12 + ts.dt.month-1
    df["cell"] = [h3.geo_to_h3(a,b,8) for a,b in zip(df.latitude,df.longitude)]
    df["synthetic"] = True
    df = df.sort_values("timestamp")
    panel = pd.concat([build(df,m) for m in (6,12,18,24)],ignore_index=True)
    train = panel[panel.split=="train"]
    test = panel[panel.split=="test"].copy()
    model = xgb.train(PARAMS, xgb.DMatrix(train[FEATURES], label=train["count"]), num_boost_round=45)
    inputs = xgb.DMatrix(test[FEATURES])
    OUT.mkdir(parents=True,exist_ok=True)
    model.save_model(OUT/"model.json")
    loaded = xgb.Booster()
    loaded.load_model(OUT/"model.json")
    pred = loaded.predict(inputs).astype(float)
    np.testing.assert_array_equal(pred,model.predict(inputs))
    test["prediction"] = pred
    metrics = dict(label=LABEL, source=str(raw), sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
                   rows=len(df), h3_resolution=8, cells=df.cell.nunique(), features=FEATURES,
                   rounds=45, parameters=PARAMS, xgboost=xgb.__version__, train_rows=len(train),
                   periods=panel.groupby("start").size().to_dict(),
                   holdout="2024-01-01 through 2024-06-30", test_rows=len(test),
                   test_events=int((df.month>=24).sum()), evaluated_events=int(test["count"].sum()),
                   model=evaluate(test["count"].values,pred),
                   prior_mean=evaluate(test["count"].values,test.prior_half_mean.values))
    df.to_parquet(DATA/"processed/synthetic_events.parquet",index=False)
    panel.to_parquet(DATA/"features/synthetic_half_years.parquet",index=False)
    panel.to_csv(DATA/"features/synthetic_half_years.csv", index=False, encoding="utf-8-sig")
    test.to_parquet(OUT/"holdout_predictions.parquet",index=False)
    (OUT/"metrics.json").write_text(json.dumps(metrics,indent=2)+"\n")
    lookup = dict(label=LABEL, period="Jan–Jun 2024", resolution=8,
                  predictions=dict(zip(test.cell,pred)))
    (OUT/"lookup.json").write_text(json.dumps(lookup,indent=2)+"\n")
    print(json.dumps(metrics,indent=2))


if __name__ == "__main__":
    main()
