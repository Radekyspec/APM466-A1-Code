import math

import matplotlib.pyplot as plt

from utils import *

df = pd.read_excel("hw1.xlsx", sheet_name=0)

for c in ["Issue Date", "Maturity Date", "Coupon Start Date",
          "Final Coupon Date"]:
    if c in df.columns:
        df[c] = pd.to_datetime(df[c], errors="coerce")

df["ISIN"] = df["ISIN"].astype(str)
df["Coupon"] = df["Coupon"].astype(float)

price_cols = ["Close Price"] + [c for c in df.columns if
                                str(c).startswith("Unnamed")]
price_cols = [c for c in price_cols if c in df.columns]

trade_dates = pd.bdate_range("2026-01-05", "2026-01-18",
                             freq="B")

prices = df[["ISIN"] + price_cols].copy()
prices.columns = ["ISIN"] + list(trade_dates)
prices = prices.set_index("ISIN").astype(float)

bonds = df.head(11)[["ISIN", "Maturity Date", "Coupon"]].sort_values(
    "Maturity Date").reset_index(drop=True)


def bootstrap_zero_curve(val_date, bonds_df, clean_price_series):
    val_date = pd.Timestamp(val_date).normalize()
    b = bonds_df.sort_values("Maturity Date").reset_index(drop=True)

    df_map = {}
    taus = []
    rs = []

    def df_for_date(cf_date):
        cf_date = pd.Timestamp(cf_date).normalize()
        if cf_date in df_map:
            return df_map[cf_date]

        tau = (cf_date - val_date).days / 365.0

        if tau <= taus[0]:
            r = rs[0]
        elif tau >= taus[-1]:
            r = rs[-1]
        else:
            j = np.searchsorted(taus, tau)
            tL, tR = taus[j - 1], taus[j]
            rL, rR = rs[j - 1], rs[j]
            w = (tR - tau) / (tR - tL)
            r = w * rL + (1 - w) * rR

        return math.exp(-r * tau)

    out_rows = []

    for _, row in b.iterrows():
        isin = row["ISIN"]
        T = pd.Timestamp(row["Maturity Date"]).normalize()
        c = float(row["Coupon"])

        clean = float(clean_price_series.loc[isin])
        P_dirty = dirty_from_clean(clean, val_date, T, c)

        cfs = future_cashflows(val_date, T, c)
        (T_last, cf_last) = cfs[-1]

        pv_known = 0.0
        for d, cf in cfs[:-1]:
            pv_known += cf * df_for_date(d)

        DF_T = (P_dirty - pv_known) / cf_last
        tau_T = (T_last - val_date).days / 365.0

        r_T = -math.log(DF_T) / tau_T

        df_map[T_last] = DF_T
        taus.append(tau_T)
        rs.append(r_T)

        out_rows.append({
            "maturity_date": T_last.date(),
            "tau": tau_T,
            "discount_factor": DF_T,
            "zero_rate": r_T
        })

    return pd.DataFrame(out_rows)


def interp_zero_rates(curve_df, target_taus):
    taus = curve_df["tau"].to_numpy()
    rs = curve_df["zero_rate"].to_numpy()

    out = []
    for tau in target_taus:
        if tau <= taus[0]:
            r = rs[0]
        elif tau >= taus[-1]:
            r = rs[-1]
        else:
            j = np.searchsorted(taus, tau)
            tL, tR = taus[j - 1], taus[j]
            rL, rR = rs[j - 1], rs[j]
            w = (tR - tau) / (tR - tL)
            r = w * rL + (1 - w) * rR
        out.append(r)
    return np.array(out)


curves_by_day = {}
for d in trade_dates:
    clean_series = prices[d]
    clean_series = clean_series.reindex(bonds["ISIN"]).astype(float)
    curves_by_day[d] = bootstrap_zero_curve(d, bonds, clean_series)

grid = np.arange(0.5, 5.0 + 0.5, 0.5)

yields_0_5y = pd.DataFrame(
    {d: interp_zero_rates(curves_by_day[d], grid) for d in trade_dates},
    index=grid
)

yields_0_5y.index.name = "years"
plt.figure(figsize=(9, 5))
for d in trade_dates:
    plt.plot(grid, yields_0_5y[d].to_numpy() * 100.0, label=str(d.date()))

plt.xlabel("years")
plt.ylabel("yield (%)")
plt.title("0–5Y Bootstrapped Yield Curves")
plt.grid(True, alpha=0.3)
plt.legend(ncol=2, fontsize=8, frameon=False)
plt.tight_layout()
plt.show()
print("0-5Y (semiannual grid) continuously-compounded zero yields:")
print(yields_0_5y)

yields_1_5 = yields_0_5y.loc[[1, 2, 3, 4, 5], :]
y_lr = log_returns(yields_1_5)  # 5 x 9
cov_yield = pd.DataFrame(np.cov(y_lr.to_numpy(), ddof=1),
                         index=y_lr.index, columns=y_lr.index)
print(cov_yield)

eigvals_y, expl_y, eigvecs_y = eig_sorted(cov_yield)

print("\nYields eigenvalues:")
print(eigvals_y)
print("\nYields variance explained:")
print(expl_y)
print("\nYields eigenvectors (columns are PCs):")
print(eigvecs_y)
