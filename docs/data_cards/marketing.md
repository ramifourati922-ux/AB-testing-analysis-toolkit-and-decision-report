# Data card: marketing campaign (ad vs PSA)

| | |
|---|---|
| **Source** | Kaggle, [`faviovaz/marketing-ab-testing`](https://www.kaggle.com/datasets/faviovaz/marketing-ab-testing) (`marketing_AB.csv`) |
| **Licence** | **CC0 1.0, public domain**, as declared by the uploader. Redistributed here as `data/demo/marketing.parquet`. |
| **Size** | 588,101 users, 6 columns after removing the row index |
| **Unit** | One row per user |
| **Groups** | `ad` (treatment, 96%), `psa` (control: public service announcement, 4%) |
| **Metric** | `converted` (bought the product, 0/1) |

## Columns
`user_id`, `test_group`, `converted`, `total_ads` (ads seen), `most_ads_day`, `most_ads_hour`.

## Known problems
- The planned split is not documented. 96/4 is inferred from the data, so the sample ratio check has little value here.
- `total_ads`, `most_ads_day` and `most_ads_hour` are measured **after** the assignment. They must not be used as
  segments or as CUPED covariates.
- No dates, no campaign cost, no revenue. The company is not named.
