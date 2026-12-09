import logging
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.params import NamespaceQuery, POD_NAME_PATTERN
from app.api.responses import CLUSTER_ERRORS, error_responses
from app.services.kubernetes_service import get_core_v1_api
from app.schemas.event import EventResponse


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/cluster",
    tags=["Events"]
)

OLDEST = datetime.min.replace(tzinfo=timezone.utc)


def get_field_selector(kind, name, event_type):
    selectors = []

    if kind:
        selectors.append(f"involvedObject.kind={kind}")

    if name:
        selectors.append(f"involvedObject.name={name}")

    if event_type:
        selectors.append(f"type={event_type}")

    return ",".join(selectors)


def to_event_response(event):
    # Older events fill first/last timestamp, newer ones only event_time
    created = event.metadata.creation_timestamp
    first_seen = event.first_timestamp or event.event_time or created
    last_seen = event.last_timestamp or event.event_time or created

    count = event.count
    if not count and event.series:
        count = event.series.count

    involved = event.involved_object

    return EventResponse(
        namespace=event.metadata.namespace,
        type=event.type,
        reason=event.reason,
        message=event.message,
        object_kind=involved.kind if involved else None,
        object_name=involved.name if involved else None,
        count=count or 1,
        first_seen=first_seen,
        last_seen=last_seen
    )


@router.get(
    "/events",
    response_model=list[EventResponse],
    summary="List Events",
    responses=error_responses(*CLUSTER_ERRORS)
)
def get_events(
    namespace: NamespaceQuery = None,
    kind: Annotated[
        str | None,
        Query(
            max_length=63,
            pattern=r"^[A-Z][A-Za-z0-9]*$",
            description="Kind of the related resource, e.g. Pod or Deployment",
            examples=["Pod"]
        )
    ] = None,
    name: Annotated[
        str | None,
        Query(
            max_length=253,
            pattern=POD_NAME_PATTERN,
            description="Name of the related resource",
            examples=["nginx-7d9f8b6c5-x2k4p"]
        )
    ] = None,
    type: Annotated[
        Literal["Normal", "Warning"] | None,
        Query(description="Only return events of this type")
    ] = None,
    limit: Annotated[
        int,
        Query(ge=1, le=1000, description="Maximum number of events, newest first")
    ] = 100
):
    """Kubernetes Events, newest first. Filter by namespace, by the related
    resource (`kind` and `name`) and by `type`."""
    v1 = get_core_v1_api()

    field_selector = get_field_selector(kind, name, type)

    if namespace:
        events = v1.list_namespaced_event(
            namespace,
            field_selector=field_selector
        )
    else:
        events = v1.list_event_for_all_namespaces(
            field_selector=field_selector
        )

    result = [to_event_response(event) for event in events.items]

    result.sort(key=lambda event: event.last_seen or OLDEST, reverse=True)

    logger.info("Successfully retrieved %d events", len(result))

    return result[:limit]
