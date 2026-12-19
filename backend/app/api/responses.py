from app.schemas.error import ErrorResponse


# Error responses shown in the OpenAPI docs, with the real message as example
ERRORS = {
    400: (
        "Kubernetes rejected the request",
        'previous terminated container "app" in pod "web-7d9f" not found'
    ),
    401: (
        "Missing or invalid API key",
        "Missing or invalid API key"
    ),
    403: (
        "The backend ServiceAccount is not allowed to read this resource",
        "You don't have permission to access pods"
    ),
    404: (
        "The resource, its namespace or the container does not exist",
        "Kubernetes resource not found"
    ),
    410: (
        "The pagination token has expired, start again from the first page",
        "The provided continue parameter is too old"
    ),
    500: (
        "Unexpected Kubernetes API or server error",
        "Kubernetes API error"
    ),
    503: (
        "The cluster is unreachable or busy, or the backend cannot "
        "authenticate to it",
        "Kubernetes cluster is unavailable"
    ),
    504: (
        "The Kubernetes API did not answer in time",
        "Kubernetes API request timed out"
    ),
}

# Every endpoint that calls the Kubernetes API can return these
CLUSTER_ERRORS = (403, 500, 503, 504)


def error_responses(*codes):
    responses = {}

    for code in codes:
        description, example = ERRORS[code]

        responses[code] = {
            "model": ErrorResponse,
            "description": description,
            "content": {"application/json": {"example": {"detail": example}}}
        }

    return responses
