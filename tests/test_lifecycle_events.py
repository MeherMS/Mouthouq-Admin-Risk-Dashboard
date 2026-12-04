from app.lifecycle.events import EVENT_STAGE, EventType


def test_every_event_has_a_stage():
    assert set(EVENT_STAGE) == set(EventType)


def test_event_count_matches_roadmap():
    # Roadmap section 4 lists 24 event types.
    assert len(EventType) == 24