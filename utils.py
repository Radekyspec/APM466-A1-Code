import numpy as np
import pandas as pd
from dateutil.relativedelta import relativedelta


def log_returns(level_df):
    vals = level_df.to_numpy(dtype=float)
    lr = np.log(vals[:, 1:] / vals[:, :-1])
    return pd.DataFrame(lr, index=level_df.index, columns=level_df.columns[1:])


def eig_sorted(cov_df):
    w, v = np.linalg.eigh(cov_df.to_numpy())
    idx = np.argsort(w)[::-1]
    w = w[idx]
    v = v[:, idx]
    eigvals = pd.Series(w, index=[f"PC{k + 1}" for k in range(len(w))])
    eigvecs = pd.DataFrame(v, index=cov_df.index, columns=eigvals.index)
    expl = eigvals / eigvals.sum()
    return eigvals, expl, eigvecs


def future_cashflows(val_date, maturity_date, coupon_rate, notional=100.0,
                     freq=2):
    val_date = pd.Timestamp(val_date).normalize()
    maturity_date = pd.Timestamp(maturity_date).normalize()
    step = relativedelta(months=12 // freq)

    cpn = notional * coupon_rate / freq

    dates = []
    d = maturity_date
    while d > val_date:
        dates.append(d)
        d -= step
    dates = sorted(dates)

    cfs = []
    for d in dates:
        amt = cpn
        if d == maturity_date:
            amt += notional
        cfs.append((d, amt))
    return cfs


def prev_coupon_date(val_date, maturity_date, freq=2):
    val_date = pd.Timestamp(val_date).normalize()
    step = relativedelta(months=12 // freq)
    d = pd.Timestamp(maturity_date).normalize()
    while d > val_date:
        d -= step
    return d


def accrued_interest(val_date, maturity_date, coupon_rate, notional=100.0):
    last = prev_coupon_date(val_date, maturity_date, freq=2)
    n = (pd.Timestamp(val_date).normalize() - last).days
    annual_coupon = coupon_rate * notional
    return (n / 365.0) * annual_coupon


def dirty_from_clean(clean, val_date, maturity_date, coupon_rate):
    return float(clean) + accrued_interest(val_date, maturity_date, coupon_rate)