import math

import matplotlib.pyplot as plt

from utils import *

df = pd.read_excel("hw1.xlsx", sheet_name=0)

for c in ["Issue Date", "Maturity Date", "Coupon Start Date",
          "Final Coupon Date"]:
    if c in df.columns:
        df[c] = pd.to_datetime(df[c], errors="coerce")

df = df.dropna(subset=["ISIN", "Maturity Date", "Coupon"]).copy()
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


def yearfrac(d0, d1):
    return (pd.Timestamp(d1).normalize() - pd.Timestamp(
        d0).normalize()).days / 365.0


def df_from_spot(r, t):
    return 1.0 / ((1.0 + r) ** t)


def spot_from_df(df_, t):
    return (df_ ** (-1.0 / t)) - 1.0


def interp_log_df(nodes_tau, nodes_df, target_tau):
    if target_tau <= nodes_tau[0]:
        return nodes_df[0]
    if target_tau >= nodes_tau[-1]:
        return nodes_df[-1]
    j = np.searchsorted(nodes_tau, target_tau)
    tL, tR = nodes_tau[j - 1], nodes_tau[j]
    dfL, dfR = nodes_df[j - 1], nodes_df[j]
    w = (tR - target_tau) / (tR - tL)
    ln_df = w * math.log(dfL) + (1 - w) * math.log(dfR)
    return math.exp(ln_df)


def bootstrap_spot_curve_discrete(val_date, bonds_df, clean_price_series):
    val_date = pd.Timestamp(val_date).normalize()
    b = bonds_df.sort_values("Maturity Date").reset_index(drop=True)

    node_dates, node_tau, node_r, node_df = [], [], [], []

    def df_for_cashflow_date(cf_date):
        tau = yearfrac(val_date, cf_date)
        return interp_log_df(np.array(node_tau), np.array(node_df), tau)

    for _, row in b.iterrows():
        isin = row["ISIN"]
        T_date = pd.Timestamp(row["Maturity Date"]).normalize()
        c = float(row["Coupon"])

        P_clean = float(clean_price_series.loc[isin])
        P_dirty = dirty_from_clean(P_clean, val_date, T_date, c)

        cfs = future_cashflows(val_date, T_date, c)
        last_date, last_cf = cfs[-1]
        tau_T = yearfrac(val_date, last_date)

        pv_known = 0.0
        for d, cf in cfs[:-1]:
            pv_known += cf * df_for_cashflow_date(d)

        residual = P_dirty - pv_known

        r_T = (last_cf / residual) ** (1.0 / tau_T) - 1.0
        df_T = df_from_spot(r_T, tau_T)

        node_dates.append(last_date)
        node_tau.append(tau_T)
        node_r.append(r_T)
        node_df.append(df_T)

    return pd.DataFrame({
        "node_date": node_dates,
        "tau": node_tau,
        "spot_rate": node_r,
        "discount_factor": node_df
    }).sort_values("tau").reset_index(drop=True)


targets = np.arange(0.5, 5.0 + 0.5, 0.5)
spot_1_5_by_day = {}
node_curves_by_day = {}

for d in trade_dates:
    clean_series = prices[d].reindex(bonds["ISIN"])
    curve = bootstrap_spot_curve_discrete(d, bonds, clean_series)
    node_curves_by_day[d] = curve

    nodes_tau = curve["tau"].to_numpy()
    nodes_df = curve["discount_factor"].to_numpy()

    spot_targets = []
    for T in targets:
        df_T = interp_log_df(nodes_tau, nodes_df, T)
        spot_targets.append(spot_from_df(df_T, T))
    spot_1_5_by_day[d] = spot_targets

spot_1_5 = pd.DataFrame(spot_1_5_by_day, index=targets)
spot_1_5.index.name = "years"

plt.figure(figsize=(9, 5))
for d in trade_dates:
    plt.plot(targets, spot_1_5[d].to_numpy() * 100.0, label=str(d.date()))
plt.xlabel("years")
plt.ylabel("spot (%)")
plt.title("1–5Y Spot Curves")
plt.grid(True, alpha=0.3)
plt.legend(ncol=2, fontsize=8, frameon=False)
plt.tight_layout()
plt.show()

print(spot_1_5)


def forward_from_spot_discrete(S_t, S_T, t, T):
    n = T - t
    return ((1.0 + S_T) ** T / (1.0 + S_t) ** t) ** (1.0 / n) - 1.0


def forward_curve_starting_at(spot_df):
    ends = np.arange(2, 6, 1.0)
    lens = ends - 1.0

    S_start = spot_df.loc[1.0]

    fwd_df = pd.DataFrame(index=lens, columns=spot_df.columns, dtype=float)
    for n, T in zip(lens, ends):
        S_T = spot_df.loc[T]
        fwd_df.loc[n] = forward_from_spot_discrete(S_start, S_T, 1.0, T)

    fwd_df.index.name = "forward_length_years"
    return fwd_df


fwd_1y_start = forward_curve_starting_at(spot_1_5)

print("\nForward curve starting at 1Y (n=1..4):")
print(fwd_1y_start)

plt.figure(figsize=(9, 5))
x = fwd_1y_start.index.to_numpy()
for d in trade_dates:
    plt.plot(x, fwd_1y_start[d].to_numpy() * 100.0, label=str(d.date()))

plt.xlabel("years length")
plt.ylabel("Forward rate (%)")
plt.title("Forward Curve")
plt.grid(True, alpha=0.3)
plt.legend(ncol=2, fontsize=8, frameon=False)
plt.tight_layout()
plt.show()

f_lr = log_returns(fwd_1y_start)
cov_fwd = pd.DataFrame(np.cov(f_lr.to_numpy(), ddof=1),
                       index=f_lr.index, columns=f_lr.index)
print("\nCovariance of daily log-returns: forwards (1yr-1yr .. 1yr-4yr)")
print(cov_fwd)
eigvals_f, expl_f, eigvecs_f = eig_sorted(cov_fwd)

print("\nForwards eigenvalues:")
print(eigvals_f)
print("\nForwards variance explained:")
print(expl_f)
print("\nForwards eigenvectors (columns are PCs):")
print(eigvecs_f)
