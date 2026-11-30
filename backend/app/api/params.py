from typing import Annotated

from fastapi import Path, Query


# Kubernetes namespace names follow the DNS label rules (RFC 1123)
NAMESPACE_PATTERN = r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$"

# Pod names follow the DNS subdomain rules (RFC 1123), so dots are allowed
POD_NAME_PATTERN = r"^[a-z0-9]([-a-z0-9.]*[a-z0-9])?$"

NamespaceQuery = Annotated[
    str | None,
    Query(
        min_length=1,
        max_length=63,
        pattern=NAMESPACE_PATTERN,
        description="Only return resources in this namespace",
        examples=["default"]
    )
]

NamespacePath = Annotated[
    str,
    Path(
        max_length=63,
        pattern=NAMESPACE_PATTERN,
        description="Namespace of the resource",
        examples=["default"]
    )
]

ContainerQuery = Annotated[
    str | None,
    Query(
        min_length=1,
        max_length=63,
        pattern=NAMESPACE_PATTERN,
        description="Container name. Required when the Pod has more than one container",
        examples=["app"]
    )
]

PodNamePath = Annotated[
    str,
    Path(
        max_length=253,
        pattern=POD_NAME_PATTERN,
        description="Name of the Pod",
        examples=["nginx-7d9f8b6c5-x2k4p"]
    )
]
