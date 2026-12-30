# Data card: Cookie Cats

| | |
|---|---|
| **Source** | Kaggle, [`yufengsui/mobile-games-ab-testing`](https://www.kaggle.com/datasets/yufengsui/mobile-games-ab-testing) (`cookie_cats.csv`), copied from [DataCamp project 184](https://www.datacamp.com/projects/184). Game by Tactile Entertainment. |
| **Licence** | **Not stated** (Kaggle field: "Unknown"; another copy says "Other" without giving terms). Used locally, not redistributed. |
| **Size** | 90,189 players, 5 columns |
| **Unit** | One row per player who installed the game during the test |
| **Groups** | `gate_30` (control), `gate_40` (treatment). A 50/50 split is assumed. |
| **Metrics** | `retention_1`, `retention_7` (came back 1 / 7 days after installing), `sum_gamerounds` (rounds in the first 14 days) |

## Known problems
- 44,700 vs 45,489 players: unusual for a 50/50 split (p = 0.009). It passes the usual SRM threshold (0.001) but not
  a stricter one (0.01).
- One control player has 49,854 rounds. The next highest value is 2,961.
- No dates, country, device, revenue or pre-period data.
- Players who never reached level 30 are included, although they saw no difference.
