import pandas as pd

from acquire import root
from growth import score


def cycle(c):
    def load(name):
        return pd.read_sas(root / f"{name}_{c}.xpt").set_index(
            "SEQN", verify_integrity=True
        )

    d = load("DEMO").rename(columns={"RIDAGEEX": "RIDEXAGM"})
    d = d[d.RIDEXAGM.between(0, 59)].copy()
    for n in ["BMX", "ECQ", "DBQ"]:
        d = d.join(load(n), validate="one_to_one", rsuffix="_dup")
    z = []
    for r in d.itertuples():
        infant = r.RIDEXAGM < 24
        z.append(
            score(
                "wfl" if infant else "wfh",
                r.RIAGENDR,
                r.BMXRECUM if infant else r.BMXHT,
                r.BMXWT,
            )
            if r.BMXWT > 0
            else None
        )
    out = pd.DataFrame(
        dict(
            cycle=c,
            sex=d.RIAGENDR,
            months=d.RIDEXAGM.round(),
            mother=d.ECD010.where(d.ECD010.between(14, 45)),
            birth=d.ECD070A.round().where(d.ECD070A < 20).clip(3, 11),
            household=d.DMDHHSIZ.where(d.DMDHHSIZ.between(1, 7)),
            milk=d.DBQ010.map({1: 1, 2: 0}),
            smoke=d.ECQ020.map({1: 1, 2: 0}),
            z=z,
        )
    )
    return out


if __name__ == "__main__":
    data = pd.concat([cycle(c) for c in "EFGHIJ"], verify_integrity=True)
    keep = data.z.between(-5, 5)
    valid = data[keep].copy()
    valid["target"] = (valid.z > 2).astype(int)
    valid.drop(columns="z").to_csv(root / "prepared.csv", index=False)
    with open("models/quality.txt", "w") as f:
        print(
            "Unique eligible exams",
            len(data),
            "missing/out of range",
            data.z.isna().sum(),
            "flagged extremes",
            sum(data.z.abs() > 5),
            "\n",
            valid.groupby("cycle").target.agg(["size", "sum", "mean"]),
            "\nMissing by cycle\n",
            valid.isna().groupby(valid.cycle).sum().to_string(),
            "\n",
            valid.describe().T.to_string(),
            file=f,
        )
