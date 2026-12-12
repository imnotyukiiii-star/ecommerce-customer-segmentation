"""
E-commerce Customer Segmentation and Marketing Strategy Analysis

This script downloads the UCI Online Retail dataset, cleans the data,
builds and evaluates RFM customer segments, and exports the supporting evidence.
"""

import argparse
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import ZipFile

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = PROJECT_ROOT / "data" / "raw" / "Online Retail.xlsx"
DATA_URL = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
RFM_COLUMNS = ["Recency", "Frequency", "Monetary"]
INPUT_COLUMNS = [
    "InvoiceNo", "Description", "Quantity", "InvoiceDate",
    "UnitPrice", "CustomerID", "Country",
]
SEED = 42
BASELINE_K = 4
HOLDOUT_DAYS = 60
VIP = "High-value frequent buyers"
PROMISING = "Potential loyal buyers"
LAPSED = "Long-inactive buyers"
CORE = "Core buyers"


def download_dataset(destination):
    """Read the workbook from the UCI archive and cache it locally."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(DATA_URL, timeout=60) as response:
        with ZipFile(BytesIO(response.read())) as archive:
            workbook = archive.read("Online Retail.xlsx")
    with NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(workbook)
            handle.close()
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)


def clean_data(raw):
    """Apply mutually exclusive exclusions in order and return an audit trail."""
    missing = set(INPUT_COLUMNS).difference(raw.columns)
    if missing:
        raise ValueError(f"Missing input columns: {', '.join(sorted(missing))}")

    cleaned = raw.copy()
    audit = [{"Step": "Input rows", "RowsRemoved": 0, "RowsRemaining": len(cleaned)}]

    # Effective masks are reindexed after each step, so rows are counted once.
    rules = [
        ("Missing customer ID", raw["CustomerID"].isna()),
        ("Cancelled invoice", raw["InvoiceNo"].astype("string").str.upper().str.startswith("C", na=False)),
        ("Invalid or non-positive quantity", ~raw["Quantity"].gt(0)),
        ("Invalid or non-positive unit price", ~raw["UnitPrice"].gt(0)),
        ("Missing invoice number or invalid invoice date",
         raw["InvoiceNo"].isna() | pd.to_datetime(raw["InvoiceDate"], errors="coerce").isna()),
    ]
    for step, excluded in rules:
        previous_rows = len(cleaned)
        cleaned = cleaned.loc[~excluded.reindex(cleaned.index)].copy()
        audit.append({
            "Step": step,
            "RowsRemoved": previous_rows - len(cleaned),
            "RowsRemaining": len(cleaned),
        })
    if cleaned.empty:
        raise ValueError("No transactions remain after cleaning.")

    cleaned["InvoiceDate"] = pd.to_datetime(cleaned["InvoiceDate"])
    cleaned["InvoiceNo"] = cleaned["InvoiceNo"].astype(str)
    cleaned["CustomerID"] = cleaned["CustomerID"].astype(int).astype(str)
    cleaned["Revenue"] = cleaned["Quantity"] * cleaned["UnitPrice"]
    return cleaned, pd.DataFrame(audit)


def save_chart(path):
    """Save a chart with consistent spacing and close the figure."""
    plt.tight_layout()
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()


def create_eda_charts(df, figures_dir):
    """Create the exploratory charts required for the portfolio project."""
    monthly_revenue = (
        df.set_index("InvoiceDate")
        .resample("ME")["Revenue"]
        .sum()
        .reset_index()
    )
    monthly_customers = (
        df.set_index("InvoiceDate")
        .resample("ME")["CustomerID"]
        .nunique()
        .reset_index(name="ActiveCustomers")
    )
    country_revenue = df.groupby("Country")["Revenue"].sum().sort_values(ascending=False).head(10)
    product_revenue = (
        df.groupby("Description")["Revenue"].sum().sort_values(ascending=False).head(10)
    )
    order_values = df.groupby("InvoiceNo")["Revenue"].sum()

    plt.figure(figsize=(10, 5))
    plt.plot(monthly_revenue["InvoiceDate"], monthly_revenue["Revenue"], marker="o", color="#1f77b4")
    plt.title("Monthly Revenue Trend")
    plt.xlabel("Month")
    plt.ylabel("Observed sales (£)")
    plt.xticks(rotation=45)
    save_chart(figures_dir / "monthly_revenue_trend.png")

    plt.figure(figsize=(10, 5))
    country_revenue.sort_values().plot(kind="barh", color="#2ca02c")
    plt.title("Top 10 Countries by Revenue")
    plt.xlabel("Observed sales (£)")
    plt.ylabel("Country")
    save_chart(figures_dir / "top_10_countries_by_revenue.png")

    plt.figure(figsize=(10, 6))
    product_revenue.sort_values().plot(kind="barh", color="#ff7f0e")
    plt.title("Top 10 Products by Revenue")
    plt.xlabel("Observed sales (£)")
    plt.ylabel("Product")
    save_chart(figures_dir / "top_10_products_by_revenue.png")

    plt.figure(figsize=(9, 5))
    order_values[order_values <= order_values.quantile(0.99)].plot(
        kind="hist", bins=40, color="#9467bd", edgecolor="white"
    )
    plt.title("Distribution of Order Value")
    plt.xlabel("Order value (£), up to the 99th percentile")
    plt.ylabel("Number of Orders")
    save_chart(figures_dir / "order_value_distribution.png")

    plt.figure(figsize=(10, 5))
    plt.plot(
        monthly_customers["InvoiceDate"],
        monthly_customers["ActiveCustomers"],
        marker="o",
        color="#d62728",
    )
    plt.title("Active Customers by Month")
    plt.xlabel("Month")
    plt.ylabel("Number of Active Customers")
    plt.xticks(rotation=45)
    save_chart(figures_dir / "active_customers_by_month.png")

def rfm_features(transactions, as_of):
    """Build customer features using invoices strictly before the snapshot."""
    history = transactions.loc[transactions["InvoiceDate"] < as_of]
    if history.empty:
        raise ValueError("The snapshot has no transaction history.")
    return history.groupby("CustomerID").agg(
        Recency=("InvoiceDate", lambda dates: (as_of - dates.max().normalize()).days),
        Frequency=("InvoiceNo", "nunique"),
        Monetary=("Revenue", "sum"),
    )


def model_features(rfm, log_transform=False):
    values = rfm[RFM_COLUMNS]
    if log_transform:
        values = np.log1p(values)
    return StandardScaler().fit_transform(values)


def fit_model(features, k, seed=SEED):
    # Small tabular workloads can be slower with large BLAS/OpenMP thread pools.
    with threadpool_limits(limits=1):
        return KMeans(n_clusters=k, random_state=seed, n_init=10).fit(features)


def segment_names(rfm, labels):
    """Label the four baseline clusters from their original RFM profiles."""
    profiles = rfm.groupby(labels)[RFM_COLUMNS].mean()
    if len(profiles) != BASELINE_K:
        raise ValueError("Four distinct customer clusters are required.")
    value_rank = (
        profiles["Frequency"].rank()
        + profiles["Monetary"].rank()
        + profiles["Recency"].rank(ascending=False)
    )
    vip = value_rank.idxmax()
    remaining = profiles.drop(vip)
    lapsed = remaining["Recency"].idxmax()
    remaining = remaining.drop(lapsed)
    core = remaining["Monetary"].idxmin()
    promising = remaining.drop(core).index[0]
    return {vip: VIP, lapsed: LAPSED, core: CORE, promising: PROMISING}


def segment_customers(rfm, log_transform=False):
    model = fit_model(model_features(rfm, log_transform), BASELINE_K)
    names = segment_names(rfm, model.labels_)
    return rfm.assign(Cluster=model.labels_, Segment=pd.Series(model.labels_, index=rfm.index).map(names))


def compare_models(rfm, baseline):
    """Compare cluster separation, seed stability and concentration sensitivity."""
    diagnostics = []
    vip_sensitivity = []
    reference_vip = baseline["Segment"].eq(VIP).to_numpy()
    for name, log_transform in (("Raw RFM", False), ("Log RFM", True)):
        features = model_features(rfm, log_transform)
        for k in range(2, min(8, len(rfm) - 1) + 1):
            model = fit_model(features, k)
            labels = model.labels_
            counts = np.unique(labels, return_counts=True)[1]
            if len(counts) != k:
                continue
            alternate = [fit_model(features, k, seed).labels_ for seed in (7, 21, 84, 105)]
            with threadpool_limits(limits=1):
                silhouette = silhouette_score(features, labels)
            diagnostics.append({
                "Features": name,
                "K": k,
                "Inertia": model.inertia_,
                "Silhouette": silhouette,
                "MeanSeedARI": np.mean([adjusted_rand_score(labels, other) for other in alternate]),
                "MinSeedARI": min(adjusted_rand_score(labels, other) for other in alternate),
                "SmallestClusterCustomers": counts.min(),
            })
            if k == BASELINE_K:
                names = segment_names(rfm, labels)
                is_vip = np.array([names[label] == VIP for label in labels])
                vip_sensitivity.append({
                    "Features": name,
                    "VIPCustomers": is_vip.sum(),
                    "VIPCustomerShare": is_vip.mean(),
                    "VIPSalesShare": rfm.loc[is_vip, "Monetary"].sum() / rfm["Monetary"].sum(),
                    "VIPOverlapWithBaseline": (is_vip & reference_vip).sum() / (is_vip | reference_vip).sum(),
                })
    return pd.DataFrame(diagnostics), pd.DataFrame(vip_sensitivity)


def summarize_segments(segments):
    summary = segments.groupby("Segment").agg(
        Customers=("Monetary", "size"),
        AvgRecency=("Recency", "mean"),
        AvgFrequency=("Frequency", "mean"),
        AvgMonetary=("Monetary", "mean"),
        TotalRevenue=("Monetary", "sum"),
    )
    summary["CustomerPct"] = summary["Customers"] / summary["Customers"].sum()
    summary["RevenuePct"] = summary["TotalRevenue"] / summary["TotalRevenue"].sum()
    return summary.sort_values("TotalRevenue", ascending=False)


def evaluate_holdout(transactions, end, days=HOLDOUT_DAYS, log_transform=False):
    """Freeze audiences before the evaluation window and observe later purchases."""
    start = end - pd.Timedelta(days=days)
    prior = rfm_features(transactions, start)
    if start <= transactions["InvoiceDate"].min().normalize() or len(prior) < BASELINE_K:
        raise ValueError("The holdout requires history with at least four known customers.")

    assigned = segment_customers(prior, log_transform)
    future = transactions.loc[
        transactions["InvoiceDate"].ge(start) & transactions["InvoiceDate"].lt(end)
    ]
    future_sales = future.groupby("CustomerID")["Revenue"].sum()
    outcomes = assigned.assign(
        Purchased=assigned.index.isin(future_sales.index),
        FutureSales=assigned.index.map(future_sales).fillna(0),
    )
    result = outcomes.groupby("Segment").agg(
        Customers=("Purchased", "size"),
        Buyers=("Purchased", "sum"),
        ObservedSalesGBP=("FutureSales", "sum"),
    )
    result["PurchaseRate"] = result["Buyers"] / result["Customers"]
    result["SalesPerCustomerGBP"] = result["ObservedSalesGBP"] / result["Customers"]
    # Wilson intervals keep small groups visibly uncertain, including 0% / 100%.
    n = result["Customers"]
    p = result["PurchaseRate"]
    z = 1.95996398454
    midpoint = (p + z**2 / (2 * n)) / (1 + z**2 / n)
    half_width = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / (1 + z**2 / n)
    result["PurchaseRateLower95"] = (midpoint - half_width).clip(lower=0)
    result["PurchaseRateUpper95"] = (midpoint + half_width).clip(upper=1)
    return start, result.sort_values("PurchaseRate", ascending=False)


def plot_model_diagnostics(diagnostics, figures_dir):
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))
    for name, rows in diagnostics.groupby("Features", sort=False):
        for ax, column, label in zip(
            axes, ["Inertia", "Silhouette", "MeanSeedARI"],
            ["Inertia (compare within scale)", "Silhouette", "Mean seed agreement (ARI)"],
        ):
            ax.plot(rows["K"], rows[column], marker="o", label=name)
            ax.set(xlabel="Number of clusters", ylabel=label, xticks=rows["K"])
            ax.axvline(BASELINE_K, color="#94a3b8", linestyle=":", linewidth=1)
    axes[0].legend(frameon=False)
    fig.suptitle("RFM model diagnostics")
    save_chart(figures_dir / "model_diagnostics.png")

    raw = diagnostics.loc[diagnostics["Features"].eq("Raw RFM")]
    fig, ax = plt.subplots(figsize=(7.6, 4))
    ax.plot(raw["K"], raw["Inertia"], marker="o", color="#186a65")
    ax.axvline(BASELINE_K, color="#94a3b8", linestyle=":", linewidth=1)
    ax.set(xlabel="Number of clusters", ylabel="Inertia", xticks=raw["K"])
    ax.set_title("K-Means elbow for standardized raw RFM")
    save_chart(figures_dir / "kmeans_elbow_plot.png")


def plot_segment_shares(summary, figures_dir):
    fig, ax = plt.subplots(figsize=(8.6, 3.4))
    positions = np.arange(len(summary))
    for offset, column, label, color in [
        (-0.17, "CustomerPct", "Share of customers", "#8ca8c7"),
        (0.17, "RevenuePct", "Share of observed sales", "#186a65"),
    ]:
        bars = ax.barh(positions + offset, 100 * summary[column], height=0.30, label=label, color=color)
        ax.bar_label(bars, fmt="%.1f%%", padding=4, fontsize=9)
    max_share = 100 * summary[["CustomerPct", "RevenuePct"]].to_numpy().max()
    ax.set(yticks=positions, yticklabels=summary.index, xlim=(0, max_share + 13))
    ax.invert_yaxis()
    ax.legend(frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Customer mix and observed sales contribution")
    save_chart(figures_dir / "segment_contribution.png")


def plot_holdout(holdout, figures_dir):
    fig, axes = plt.subplots(1, 2, figsize=(11.7, 3.8), sharex=True, sharey=True)
    labels = [VIP, PROMISING, CORE, LAPSED]
    for ax, method in zip(axes, ["Raw RFM", "Log RFM"]):
        rows = holdout.loc[holdout["Features"].eq(method)].reindex(labels)
        rates = rows["PurchaseRate"].to_numpy()
        error = np.vstack([
            rates - rows["PurchaseRateLower95"].to_numpy(),
            rows["PurchaseRateUpper95"].to_numpy() - rates,
        ])
        y = np.arange(len(rows))
        ax.errorbar(100 * rates, y, xerr=100 * error.clip(min=0), fmt="o",
                    color="#186a65", capsize=4)
        for pos, row in enumerate(rows.itertuples()):
            ax.annotate(f"{row.PurchaseRate:.1%} · n={row.Customers:,}",
                        (100 * row.PurchaseRate, pos), xytext=(0, 9),
                        textcoords="offset points", ha="center", fontsize=8)
        ax.set(title=method, xlabel="60-day purchase rate (%)", yticks=y,
               yticklabels=labels, xlim=(-3, 106), ylim=(3.5, -0.6))
        ax.grid(axis="x", alpha=0.25)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Observed purchase rates after the snapshot (95% Wilson intervals)")
    save_chart(figures_dir / "holdout_purchase_rates.png")


def reconcile(transactions, audit, segments, summary):
    """Check each grain before exporting results."""
    assert audit.iloc[0]["RowsRemaining"] - audit["RowsRemoved"].sum() == len(transactions)
    assert len(segments) == transactions["CustomerID"].nunique() == summary["Customers"].sum()
    assert np.isclose(summary["TotalRevenue"].sum(), transactions["Revenue"].sum(), rtol=0, atol=0.01)
    assert np.isclose(summary["RevenuePct"].sum(), 1)


def run(input_path, output_root):
    """Run the analysis and export data, charts and a quantitative snapshot."""
    if not input_path.exists():
        if input_path != DEFAULT_INPUT:
            raise FileNotFoundError(input_path)
        download_dataset(input_path)

    data_dir = output_root / "data" / "processed"
    figures_dir = output_root / "outputs" / "figures"
    for folder in (data_dir, figures_dir):
        folder.mkdir(parents=True, exist_ok=True)

    raw = pd.read_excel(input_path)
    cleaned, audit = clean_data(raw)
    end = cleaned["InvoiceDate"].max().normalize() + pd.Timedelta(days=1)
    features = rfm_features(cleaned, end)
    segments = segment_customers(features)
    summary = summarize_segments(segments)
    log_segments = segment_customers(features, log_transform=True)
    log_summary = summarize_segments(log_segments)
    diagnostics, sensitivity = compare_models(features, segments)
    start, raw_holdout = evaluate_holdout(cleaned, end)
    _, log_holdout = evaluate_holdout(cleaned, end, log_transform=True)
    holdout = pd.concat(
        [raw_holdout.assign(Features="Raw RFM"), log_holdout.assign(Features="Log RFM")]
    )
    reconcile(cleaned, audit, segments, summary)
    reconcile(cleaned, audit, log_segments, log_summary)

    output_tables = {
        "online_retail_cleaned": cleaned,
        "cleaning_audit": audit,
        "rfm_segments": segments.reset_index(),
        "segment_summary": summary.reset_index(),
        "rfm_segments_log": log_segments.reset_index(),
        "segment_summary_log": log_summary.reset_index(),
        "model_diagnostics": diagnostics,
        "vip_sensitivity": sensitivity,
        "holdout_summary": holdout.reset_index(),
    }
    for name, table in output_tables.items():
        table.to_csv(data_dir / f"{name}.csv", index=False)

    create_eda_charts(cleaned, figures_dir)
    plot_model_diagnostics(diagnostics, figures_dir)
    plot_segment_shares(summary, figures_dir)
    plot_holdout(holdout, figures_dir)

    print(f"{len(cleaned):,} line items | {cleaned['InvoiceNo'].nunique():,} invoices | "
          f"{len(segments):,} customers | £{cleaned['Revenue'].sum():,.2f} observed sales")
    print(f"Holdout: {start.date()} through {(end - pd.Timedelta(days=1)).date()} (inclusive)")
    for name in ("cleaning_audit", "segment_summary", "segment_summary_log", "model_diagnostics", "vip_sensitivity", "holdout_summary"):
        print(f"\n{name}\n{output_tables[name].to_csv(index=False, float_format='%.6f')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Path to an Online Retail workbook.")
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT, help="Directory for generated outputs.")
    args = parser.parse_args()
    run(args.input.resolve(), args.output_root.resolve())


if __name__ == "__main__":
    main()

