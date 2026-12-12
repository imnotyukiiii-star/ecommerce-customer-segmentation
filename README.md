# E-commerce customer segmentation & CRM strategy

**Business question** · Which customers should receive a manual retention review, and which audiences are large enough for a measurable CRM pilot?

**397,884** cleaned line items · **18,532** invoices · **4,338** customers · **£8.91m** observed sales

This portfolio case study uses Python, pandas and scikit-learn to turn historical transactions into customer audiences, test how sensitive those audiences are to modelling choices, and define a controlled win-back pilot.

## What the analysis found

| Evidence | Business use |
| --- | --- |
| **13 customers (0.3%) accounted for 18.6% of observed sales** under standardized raw RFM. The same high-value label covered **720 customers** under log-RFM. | Use the 13-customer list for manual account review. Treat segment size and sales concentration as sensitive to feature scaling. |
| In a 60-day holdout, the raw-RFM high-frequency and potential-loyal groups contained **21 and 5** eligible customers. Under log-RFM, the equivalent groups contained **590 and 1,001**. | Use log-RFM as the candidate for a CRM pilot with broader audiences. Keep the raw model as a benchmark and exception list. |
| The log-RFM high-value and long-inactive groups recorded **84.7%** and **27.9%** observed purchase rates. The other two groups fell between them. | Test a reminder for eligible long-inactive customers against a randomized holdout. Use observed purchase rates for planning and campaign assignments to estimate incremental lift. |

![Observed 60-day purchase rates and 95% Wilson intervals for raw and log RFM](outputs/figures/holdout_purchase_rates.png)

## From data to decision

1. **Audit the transaction scope.** Apply an ordered cleaning waterfall and reconcile line items, unique invoices, customers and sales. Calculate observed sales in GBP using quantity × unit price after exclusions.
2. **Build and test customer segments.** Construct recency, distinct invoice frequency and observed spend. Compare standardized raw RFM with standardized log1p RFM across **k = 2–8** using inertia, silhouette, cluster size and adjusted Rand index across seeds.
3. **Evaluate against later behaviour.** Freeze customer memberships using purchases before **11 October 2011**. Observe purchase and sales outcomes from **11 October to 9 December 2011**, with 95% Wilson intervals for purchase rates.
4. **Design a measurable action.** Specify customer eligibility, randomized assignment, return-purchase rate, incremental contribution and unsubscribe guardrails for a CRM pilot.

[Business report](reports/business_report.md) · [CRM experiment plan](reports/experiment_plan.md) · [Jupyter walkthrough](notebooks/ecommerce_customer_segmentation.ipynb) · [Evidence tables](outputs/tables)

## Reproduce locally

With Python 3.12, run from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/customer_segmentation_analysis.py --output-root run
```

The script downloads the [UCI Online Retail workbook](https://doi.org/10.24432/C5BW33) on first use. Use `--input "/path/to/Online Retail.xlsx"` to run with a local copy. The command writes charts to `run/outputs/figures/` and tables to `run/data/processed/`, including aggregate results and customer-level assignments for both four-cluster models. The notebook displays published aggregate results. Install Jupyter separately if using it locally.

The dataset represents one UK retailer and includes positive sales from customers with known identifiers. Cancelled invoices and non-positive quantities or prices are excluded. Customer margins, marketing costs and campaign assignments are unavailable.

## 中文项目摘要

基于 39.8 万条英国电商交易明细，对比原始 RFM 与对数 RFM 的 K-Means 分群结果，使用 60 天时间留出检验各客群后续购买行为。原始分群适合识别少数高价值客户，对数分群可为 CRM 试点提供规模更大的候选客群。项目同时提出了针对长期未购客群的随机对照试验，以复购率和增量贡献评估召回效果。
