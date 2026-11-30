from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from kubernetes.client.exceptions import ApiException
from kubernetes.config.config_exception import ConfigException

from app.main import app
from app.api.routes import events

client = TestClient(app)

URL = "/api/v1/cluster/events"


def at(minute):
    return datetime(2026, 11, 1, 12, minute, tzinfo=timezone.utc)


def make_event(
    reason="BackOff",
    event_type="Warning",
    kind="Pod",
    name="web-7d9f",
    count=3,
    first=None,
    last=None,
    event_time=None,
    series=None
):
    return SimpleNamespace(
        metadata=SimpleNamespace(
            namespace="default",
            creation_timestamp=at(0)
        ),
        type=event_type,
        reason=reason,
        message=f"{reason} message",
        involved_object=SimpleNamespace(kind=kind, name=name),
        count=count,
        first_timestamp=first,
        last_timestamp=last,
        event_time=event_time,
        series=series
    )


def mock_api_with(monkeypatch, items):
    mock_api = MagicMock()
    mock_api.list_event_for_all_namespaces.return_value = SimpleNamespace(items=items)
    mock_api.list_namespaced_event.return_value = SimpleNamespace(items=items)

    monkeypatch.setattr(
        events,
        "get_core_v1_api",
        lambda: mock_api
    )

    return mock_api


def test_get_events_success(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [
        make_event(first=at(1), last=at(5))
    ])

    response = client.get(URL)

    assert response.status_code == 200
    assert response.json() == [
        {
            "namespace": "default",
            "type": "Warning",
            "reason": "BackOff",
            "message": "BackOff message",
            "object_kind": "Pod",
            "object_name": "web-7d9f",
            "count": 3,
            "first_seen": "2026-11-01T12:01:00Z",
            "last_seen": "2026-11-01T12:05:00Z"
        }
    ]
    mock_api.list_event_for_all_namespaces.assert_called_once_with(field_selector="")


def test_events_newest_first(monkeypatch):
    mock_api_with(monkeypatch, [
        make_event(reason="Scheduled", last=at(1)),
        make_event(reason="BackOff", last=at(9)),
        make_event(reason="Pulled", last=at(4))
    ])

    reasons = [event["reason"] for event in client.get(URL).json()]

    assert reasons == ["BackOff", "Pulled", "Scheduled"]


def test_events_limit(monkeypatch):
    mock_api_with(monkeypatch, [
        make_event(reason=f"Event{minute}", last=at(minute))
        for minute in range(10)
    ])

    data = client.get(URL, params={"limit": 3}).json()

    assert [event["reason"] for event in data] == ["Event9", "Event8", "Event7"]


def test_new_style_event_uses_event_time(monkeypatch):
    # Newer events have no first/last timestamp, only event_time and series
    mock_api_with(monkeypatch, [
        make_event(
            count=None,
            event_time=at(7),
            series=SimpleNamespace(count=4)
        )
    ])

    data = client.get(URL).json()[0]

    assert data["first_seen"] == "2026-11-01T12:07:00Z"
    assert data["last_seen"] == "2026-11-01T12:07:00Z"
    assert data["count"] == 4


def test_filter_by_namespace_and_resource(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [])

    response = client.get(URL, params={
        "namespace": "kubeops",
        "kind": "Pod",
        "name": "web-7d9f",
        "type": "Warning"
    })

    assert response.status_code == 200
    mock_api.list_namespaced_event.assert_called_once_with(
        "kubeops",
        field_selector="involvedObject.kind=Pod,involvedObject.name=web-7d9f,type=Warning"
    )
    mock_api.list_event_for_all_namespaces.assert_not_called()


def test_events_empty(monkeypatch):
    mock_api_with(monkeypatch, [])

    response = client.get(URL)

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("params", [
    {"namespace": "Default"},     # uppercase namespace
    {"kind": "pod"},              # kind starts with an uppercase letter
    {"kind": "Pod,type=Normal"},  # no extra selectors
    {"name": "Web_1"},            # invalid resource name
    {"type": "Error"},            # only Normal or Warning
    {"limit": 0},                 # at least 1
    {"limit": 1001},              # at most 1000
])
def test_invalid_parameters_return_422(monkeypatch, params):
    mock_api = mock_api_with(monkeypatch, [])

    response = client.get(URL, params=params)

    assert response.status_code == 422
    mock_api.list_event_for_all_namespaces.assert_not_called()
    mock_api.list_namespaced_event.assert_not_called()


def test_events_without_kubernetes_config(monkeypatch):
    def mock_get_core_v1_api():
        raise ConfigException("Kubernetes config not found")

    monkeypatch.setattr(
        events,
        "get_core_v1_api",
        mock_get_core_v1_api
    )

    response = client.get(URL)

    assert response.status_code == 503


def test_events_forbidden(monkeypatch):
    mock_api = mock_api_with(monkeypatch, [])
    mock_api.list_event_for_all_namespaces.side_effect = ApiException(
        status=403,
        reason="Forbidden"
    )

    response = client.get(URL)

    assert response.status_code == 403
    assert response.json() == {
        "detail": "You don't have permission to access events"
    }
