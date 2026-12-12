# Customer segmentation for retention decisions

## Scope and data quality

The UCI Online Retail workbook covers one UK retailer from 1 December 2010 through 9 December 2011. The analysis retained **397,884 of 541,909 line items**, linking **18,532 unique invoices** to **4,338 customers** and **£8,911,407.90** in observed sales. Ordered exclusions removed 135,080 rows with missing customer IDs, 8,905 additional cancellation rows and 40 additional rows with non-positive prices. The [cleaning audit](../outputs/tables/cleaning_audit.csv) shows how overlapping conditions were counted once. Identical-looking lines were retained because the source lacks a unique line-item identifier to distinguish purchases from duplicates.

Observed sales equal quantity × unit price on the retained lines. This scope excludes returns and unidentified buyers. The resulting totals describe the usable transaction sample. Average invoice value (£480.87) exceeded median invoice value (£303.04), a first indication that a small set of large invoices could influence monetary features. December 2011 ends on the ninth, so monthly comparisons use care around the endpoint.

## Raw RFM as a high-value account review

Recency uses calendar days to the snapshot, frequency counts unique invoices, and monetary value sums observed sales in GBP. The full-sample snapshot is 10 December 2011. The script compares raw and log1p RFM after standardizing each representation before clustering.

| Raw-RFM segment | Customers | Mean days since purchase | Mean invoices | Share of observed sales |
| --- | ---: | ---: | ---: | ---: |
| Core buyers | 3,060 | 44.4 | 3.7 | 46.6% |
| Potential loyal buyers | 204 | 16.0 | 22.3 | 29.1% |
| High-value frequent buyers | 13 | 7.6 | 82.5 | 18.6% |
| Long-inactive buyers | 1,061 | 249.2 | 1.6 | 5.7% |

The two-cluster raw model had the highest silhouette (0.896) and isolated a 26-customer cluster. The four-cluster raw baseline had a silhouette of 0.616 and mean agreement across seeds of 0.996 (adjusted Rand index). Four groups give the business distinct audiences for account review, repeat purchase and win-back. The five-cluster raw model had similar silhouette (0.617) and reduced the smallest cluster to six customers. Use the [full diagnostics](../outputs/tables/model_diagnostics.csv) to see the trade-off between geometric separation and audience size.

Feature transformation changed the high-value label materially. With four clusters, the log model's high-value group contained **720 customers** and accounted for **64.9% of observed sales**. It included all 13 flagged raw-model accounts, giving a Jaccard overlap of **1.8%**. High agreement across raw-model seeds therefore supports repeatability for the same specification. For those 13 accounts, review individual order patterns and any evidence of wholesale or exceptional purchases before assigning benefits.

## Temporal evaluation and recommended CRM use

A separate snapshot fitted both four-cluster specifications using only pre-11 October transactions. The 60-day holdout included **3,741 known customers**. Customers first observed during the holdout were excluded because the team could not have assigned them in advance. The outcome is at least one positive purchase in the evaluation window.

| Segment | Raw RFM customers | Raw purchase rate | Log RFM customers | Log purchase rate | Log 95% Wilson interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| High-value frequent | 21 | 100.0% | 590 | 84.7% | 81.6%–87.4% |
| Potential loyal | 5 | 100.0% | 1,001 | 54.2% | 51.1%–57.3% |
| Core | 2,505 | 56.5% | 767 | 45.6% | 42.1%–49.2% |
| Long-inactive | 1,210 | 27.9% | 1,383 | 27.9% | 25.6%–30.3% |

The raw potential-loyal rate came from five customers, with a Wilson interval of 56.6%–100%. The log model gives the business larger groups and a clear ordering by observed purchase rate across these four audiences. Use it as a candidate for CRM testing and revisit the profiles across more snapshots before a sustained rollout. This single autumn window includes the year-end shopping period, so the observed rates may differ in other months.

| CRM audience | Proposed action | Measurement |
| --- | --- | --- |
| High-value frequent | Review exceptional raw-model accounts individually. Test early access within the broader log-model group when volumes allow. | 60-day purchasing and incremental contribution per assigned customer. |
| Potential loyal | Test category-based recommendations against usual communications. | Repeat purchase and contribution per assigned customer. |
| Core | Use a low-cost recommendations or replenishment message where purchase history makes one relevant. | Additional purchase rate and unsubscribe rate. |
| Long-inactive | Pilot a personalised reminder before considering discount incentives. | 60-day return purchase, incremental contribution and unsubscribe guardrails. |

The [experiment plan](experiment_plan.md) defines randomization and rollout criteria. Historical purchase rates describe behaviour in the available data. Campaign lift and contribution require campaign assignments, discounts, costs and returns collected during a live test.

## Reproducible evidence

[Raw profiles](../segment_summary.csv) · [Log profiles](../outputs/tables/segment_summary_log.csv) · [VIP membership sensitivity](../outputs/tables/vip_sensitivity.csv) · [Full holdout results](../outputs/tables/holdout_summary.csv)
