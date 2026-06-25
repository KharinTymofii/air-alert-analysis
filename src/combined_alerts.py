from __future__ import annotations

import pandas as pd


def combine_oblast_and_raion_alerts(
    oblast_alerts: pd.DataFrame,
    raion_alerts: pd.DataFrame,
) -> pd.DataFrame:
    """Combine official oblast rows with raion rows keyed by parent oblast.

    Downstream metric builders merge overlapping intervals by oblast, so this
    combined set can fill source-level gaps without double-counting periods
    where oblast and raion rows overlap.
    """
    columns = ["oblast", "started_at", "finished_at", "source", "source_level"]
    combined = pd.concat(
        [
            oblast_alerts.loc[:, columns],
            raion_alerts.loc[:, columns],
        ],
        ignore_index=True,
    )
    combined["source_level"] = combined["source_level"].astype("string")
    return combined.sort_values(["oblast", "started_at", "finished_at"]).reset_index(
        drop=True
    )
