from datetime import datetime, timezone

import pandas as pd

from app.lifecycle.baseline import split


def _row(deal_id, created, checkpoint_at):
    return {
        "deal_id": deal_id,
        "deal_created_at": created,
        "checkpoint_at": checkpoint_at,
        "late": 0,
    }


def test_split_keeps_deal_together_and_purges_gap():
    rows = [
        _row(1, datetime(2026, 2, 15, tzinfo=timezone.utc), datetime(2026, 2, 15, tzinfo=timezone.utc)),
        # Created in May, later checkpoints in June: still in train, all of them.
        _row(2, datetime(2026, 5, 31, tzinfo=timezone.utc), datetime(2026, 5, 31, tzinfo=timezone.utc)),
        _row(2, datetime(2026, 5, 31, tzinfo=timezone.utc), datetime(2026, 6, 3, tzinfo=timezone.utc)),
        # June and July: purged.
        _row(3, datetime(2026, 6, 20, tzinfo=timezone.utc), datetime(2026, 6, 20, tzinfo=timezone.utc)),
        # August: test.
        _row(4, datetime(2026, 8, 5, tzinfo=timezone.utc), datetime(2026, 8, 5, tzinfo=timezone.utc)),
    ]
    df = pd.DataFrame(rows)
    train, test = split(df)
    assert set(train.deal_id) == {1, 2}
    assert len(train[train.deal_id == 2]) == 2
    assert set(test.deal_id) == {4}