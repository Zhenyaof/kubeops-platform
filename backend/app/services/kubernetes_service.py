import os

from kubernetes import client, config


def load_kubernetes_config():
    if os.getenv("KUBERNETES_SERVICE_HOST"):
        config.load_incluster_config()
    else:
        config.load_kube_config()


def get_core_v1_api():
    load_kubernetes_config()
    return client.CoreV1Api()


def get_apps_v1_api():
    load_kubernetes_config()
    return client.AppsV1Api()