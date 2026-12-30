# Data card: e-commerce landing page test

| | |
|---|---|
| **Source** | Kaggle, [`zhangluyuan/ab-testing`](https://www.kaggle.com/datasets/zhangluyuan/ab-testing) (`ab_data.csv`). The same file is used in a Udacity data analysis course. |
| **Licence** | **Not stated** (Kaggle field: "Unknown"). Used locally for analysis, not redistributed. |
| **Size** | 294,478 rows, 5 columns, 2 to 24 January 2017 |
| **Unit** | One row per visit, almost always one per user |
| **Groups** | `control` (old page), `treatment` (new page), 50/50 |
| **Metric** | `converted` (0/1) |

## Columns
`user_id`, `timestamp`, `group`, `landing_page` (page really shown), `converted`.
Added by `abkit/datasets.py`: `day_type` (weekday/weekend) and `day_part`, both from the timestamp.

## Known problems
- 3,893 rows contradict themselves: the page shown is not the page of the assigned group. They are removed.
- 3,894 rows repeat a user already seen. Most of them disappear with the previous rule, and one remains.
- No revenue, device, country or pre-period data.
- The origin of the test (company, exact change) is not documented. The data may have been modified for teaching.
