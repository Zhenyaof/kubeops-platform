from fastapi import Response


# Response header with the token for the next page. Sent in a header so the
# response body stays a plain list, like before pagination existed.
CONTINUE_HEADER = "X-Continue-Token"


def pagination_args(limit, continue_token):
    # Only pass what was asked for, so unpaged calls stay exactly the same
    args = {}

    if limit:
        args["limit"] = limit

    if continue_token:
        args["_continue"] = continue_token

    return args


def set_continue_header(response: Response, result):
    metadata = getattr(result, "metadata", None)
    token = getattr(metadata, "_continue", None)

    if token:
        response.headers[CONTINUE_HEADER] = token
