import pandas as pd
import numpy as np

SEGMENTS = ["Retail Banking", "Corporate", "SME"]

# Seed parameters per segment
_PARAMS: dict[str, dict] = {
    "Retail Banking": {
        "portfolio_base": 4_200_000_000,
        "portfolio_growth": 0.008,
        "npl_base": 0.032,
        "npl_vol": 0.003,
        "var_base": 0.018,
        "var_vol": 0.002,
        "car_base": 0.148,
        "car_vol": 0.005,
    },
    "Corporate": {
        "portfolio_base": 7_800_000_000,
        "portfolio_growth": 0.005,
        "npl_base": 0.021,
        "npl_vol": 0.004,
        "var_base": 0.025,
        "var_vol": 0.003,
        "car_base": 0.162,
        "car_vol": 0.006,
    },
    "SME": {
        "portfolio_base": 2_100_000_000,
        "portfolio_growth": 0.012,
        "npl_base": 0.055,
        "npl_vol": 0.005,
        "var_base": 0.031,
        "var_vol": 0.004,
        "car_base": 0.135,
        "car_vol": 0.007,
    },
}


def _generate_segment(segment: str, rng: np.random.Generator) -> pd.DataFrame:
    """Generate 12 months of risk data for a single segment."""
    p = _PARAMS[segment]
    months = pd.date_range("2025-01", periods=12, freq="MS")

    growth = np.arange(12) * p["portfolio_growth"]
    portfolio_value = (
        p["portfolio_base"] * (1 + growth) + rng.normal(0, p["portfolio_base"] * 0.005, 12)
    ).round(0).astype(int)

    # Rates are clipped to realistic bounds
    npl_rate = np.clip(
        p["npl_base"] + rng.normal(0, p["npl_vol"], 12), 0.005, 0.15
    ).round(4)
    var = np.clip(
        p["var_base"] + rng.normal(0, p["var_vol"], 12), 0.005, 0.10
    ).round(4)
    car = np.clip(
        p["car_base"] + rng.normal(0, p["car_vol"], 12), 0.08, 0.30
    ).round(4)

    return pd.DataFrame(
        {
            "month": months,
            "segment": segment,
            "portfolio_value": portfolio_value,
            "npl_rate": npl_rate,
            "var": var,
            "car": car,
        }
    )


def _build_dataset(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    frames = [_generate_segment(seg, rng) for seg in SEGMENTS]
    df = pd.concat(frames, ignore_index=True).sort_values(["month", "segment"])
    df["month"] = df["month"].dt.to_period("M").astype(str)
    return df


_DATA: pd.DataFrame = _build_dataset()


def get_data(
    segments: list[str] | None = None,
    n_months: int = 12,
) -> pd.DataFrame:
    """Return synthetic financial risk data filtered by segment and recency.

    Args:
        segments: Subset of SEGMENTS to include. None returns all three.
        n_months: Number of most-recent months to return (1–12).

    Returns:
        DataFrame with columns: month, segment, portfolio_value, npl_rate, var, car.
    """
    if n_months < 1 or n_months > 12:
        raise ValueError("n_months must be between 1 and 12")

    df = _DATA.copy()

    if segments is not None:
        invalid = set(segments) - set(SEGMENTS)
        if invalid:
            raise ValueError(f"Unknown segment(s): {invalid}. Valid: {SEGMENTS}")
        df = df[df["segment"].isin(segments)]

    all_months = sorted(df["month"].unique())
    recent_months = all_months[-n_months:]
    return df[df["month"].isin(recent_months)].reset_index(drop=True)
