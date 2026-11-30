from typing import Annotated

from fastapi import Query


# Kubernetes namespace names follow the DNS label rules (RFC 1123)
NAMESPACE_PATTERN = r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$"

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
