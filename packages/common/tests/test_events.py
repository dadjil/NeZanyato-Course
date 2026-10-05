from nezanyato_common.kafka.events import EventEnvelope, EventType


def test_event_envelope_round_trip() -> None:
    event = EventEnvelope(
        event_type=EventType.BOOKING_CREATED,
        producer="booking",
        correlation_id="request-1",
        payload={"booking_id": "6f1c1f1e-6a4d-4f2c-9f4c-1a2b3c4d5e6f"},
    )

    restored = EventEnvelope.model_validate_json(event.to_json())

    assert restored.event_id == event.event_id
    assert restored.event_type == EventType.BOOKING_CREATED
    assert restored.occurred_at == event.occurred_at
    assert restored.payload == event.payload


def test_event_type_is_serialized_as_string() -> None:
    event = EventEnvelope(
        event_type=EventType.ROOM_CREATED,
        producer="catalog",
        payload={},
    )

    assert b'"event_type":"room.created"' in event.to_json()
