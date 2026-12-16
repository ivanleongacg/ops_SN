"""Compare GS statement margin for OSE (JPY OSE column) with the MarginResult files (JPX calculator output).

Accounts: GS account number -> Enfusion custodian mapping -> display-name number -> MarginResult id
(MASTER<n>, AccountID GS). Prints ratios and counts only.
usage: compare_marginresult.py <parsed dir> <MarginResult dir> <mapping csv>
"""
import sys, glob, os, re, pandas as pd
d, mdir, mapf = sys.argv[1:4]
s = pd.read_csv(f"{d}/gs_summary.csv"); g = pd.read_csv(f"{d}/gs_parse_log.csv")
keep = set(g.sort_values("mtime").groupby("statement_date").file.last()) if "mtime" in g else set(s.file)
im = s[s.file.isin(keep) & (s["item"] == "Initial Margin Requirement") & (s.column == "JPY OSE")]
c = pd.read_csv(mapf, dtype=str)
c["key"] = c["custodianAccountNumber.value"].str.replace(" ", "")
c["num"] = c["custodianAccountDisplayName.value"].str.split().str[0].str.replace(r"\D", "", regex=True)
acct2num = c.drop_duplicates("key").set_index("key").num
im = im.assign(num=im.account.str.replace(" ", "").map(acct2num))
rows = []
for f in glob.glob(os.path.join(mdir, "MarginResult_*.csv")):
    dt = re.search(r"MarginResult_(\d{8})", f).group(1)
    m = pd.read_csv(f, skiprows=2)
    m = m[m.AccountID == "GS"]
    for _, r in m.iterrows():
        rows.append(dict(statement_date=f"{dt[:4]}-{dt[4:6]}-{dt[6:]}", num=re.sub(r"\D", "", str(r["id"])),
                         mr=float(r["MarginRequirement"]), mr_file=os.path.basename(f)))
mr = pd.DataFrame(rows)
# a date may have two MarginResult files: keep the latest by name
mr = mr.sort_values("mr_file").groupby(["statement_date", "num"]).last().reset_index()
x = im.merge(mr, on=["statement_date", "num"])
x = x[(x.value != 0) | (x.mr != 0)]
x["ratio"] = x.mr / x.value
x.to_csv(f"{d}/gs_vs_marginresult.csv", index=False)
print("pairs:", len(x), "| dates:", x.statement_date.nunique(), "| accounts:", x.num.nunique())
print("MarginResult / GS ratio: median %.4f | p10 %.4f | p90 %.4f" % (x.ratio.median(), x.ratio.quantile(.1), x.ratio.quantile(.9)))
for tol in (0.001, 0.01, 0.05):
    print(f"  within {tol:.1%}: {((x.ratio - 1).abs() <= tol).mean():.0%}")
print("by account (masked) median ratio:", x.groupby("num").ratio.median().round(3).reset_index(drop=True).to_dict())
