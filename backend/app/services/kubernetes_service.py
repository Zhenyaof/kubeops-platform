import os
from functools import lru_cache

from kubernetes import client, config
from urllib3.util.retry import Retry

from app.core.config import get_settings


class TimeoutApiClient(client.ApiClient):
    # The Kubernetes client waits forever by default. This client adds a
    # timeout to every request that does not set its own.
    def __init__(self, configuration, default_timeout):
        super().__init__(configuration)
        self.default_timeout = default_timeout

    def call_api(self, *args, **kwargs):
        if kwargs.get("_request_timeout") is None:
            kwargs["_request_timeout"] = self.default_timeout

        return super().call_api(*args, **kwargs)


def load_kubernetes_config(configuration):
    if os.getenv("KUBERNETES_SERVICE_HOST"):
        # Also refreshes the ServiceAccount token when it rotates
        config.load_incluster_config(client_configuration=configuration)
    else:
        config.load_kube_config(client_configuration=configuration)


@lru_cache(maxsize=1)
def get_api_client():
    # Loaded once and shared by all requests. If loading fails, nothing is
    # cached, so the next request tries again.
    settings = get_settings()

    configuration = client.Configuration()
    load_kubernetes_config(configuration)

    configuration.retries = Retry(
        total=settings.kubernetes_retries,
        backoff_factor=0.5,
        status_forcelist=()
    )

    return TimeoutApiClient(
        configuration,
        default_timeout=(
            settings.kubernetes_connect_timeout,
            settings.kubernetes_read_timeout
        )
    )


def get_core_v1_api():
    return client.CoreV1Api(get_api_client())


def get_apps_v1_api():
    return client.AppsV1Api(get_api_client())


def get_version_api():
    return client.VersionApi(get_api_client())


def get_custom_objects_api():
    # metrics.k8s.io has no typed client, so it is read as custom objects
    return client.CustomObjectsApi(get_api_client())
