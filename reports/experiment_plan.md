# CRM pilot design

## Decision

Test whether a purchase-history reminder generates incremental return purchases from long-inactive customers. Defer discounts until a reminder-only pilot establishes a baseline and the team can measure contribution after discounts and fulfilment costs.

## Audience and assignment

- Freeze segment membership before the send date using purchase history available on that date. Keep only customers the CRM team can lawfully email, with a deliverable address and consent where required. Apply suppression rules before assignment.
- Randomly assign eligible customers 1:1 to a personalised reminder based on past product categories or a holdout with business-as-usual communications. Stratify by time since last purchase and past spend when audience size allows. Suppress overlapping win-back campaigns in both arms.
- Count every assigned customer in the denominator, including customers whose message bounces. Determine feasible minimum detectable lift using the eligible audience and baseline purchase rate before setting the launch date. A small pilot may be useful for assessing feasibility while leaving commercial lift uncertain.

## Measurement and rollout

| Measure | Definition | Use |
| --- | --- | --- |
| 60-day return-purchase rate | Assigned customers with at least one valid post-assignment purchase ÷ all assigned customers | Primary outcome. Report the reminder-minus-holdout difference in percentage points with a 95% confidence interval. |
| Incremental contribution per assigned customer | Difference in mean realised contribution between arms after returns, product cost, incremental fulfilment and campaign cost | Commercial decision. Calculate sales after discounts so the discount is counted once. |
| Unsubscribe and complaint rates | Events per delivered message, tracked separately | Guardrails. Agree acceptable limits with CRM before launch. |

Scale the campaign only if the experiment supports the pre-agreed minimum commercial effect on incremental contribution and guardrails pass. If the result is imprecise, extend recruitment or repeat the pilot. If costs exceed incremental contribution, stop or redesign the offer. A separate test can compare reminder-only with reminder-plus-incentive once there is sufficient traffic.

Historical segment outcomes provide planning inputs. The public transaction file has no campaign assignments, email-consent records, product margins or marketing costs, so this project estimates neither campaign lift nor profitability.
