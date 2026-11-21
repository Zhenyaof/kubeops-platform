from fastapi import APIRouter
from app.services.kubernetes_service import get_core_v1_api
from app.schemas.pod import PodResponse
from fastapi import APIRouter, HTTPException
from kubernetes.client.exceptions import ApiException

router = APIRouter(
    prefix="/api/v1",
    tags=["Pods"]
)

@router.get("/pods", response_model=list[PodResponse])
def get_pods():
    try:
        v1 = get_core_v1_api()

        pods = v1.list_pod_for_all_namespaces()

        result = []

        for pod in pods.items:
            result.append(
                PodResponse(
                    name=pod.metadata.name,
                    namespace=pod.metadata.namespace,
                    status=pod.status.phase,
                    node=pod.spec.node_name,
                    pod_ip=pod.status.pod_ip
                )
            )

        return result

    except ApiException as e:
        if e.status == 403:
            raise HTTPException(
                status_code=403,
                detail="You don't have permission to access pods"
            )

        raise HTTPException(
            status_code=500,
            detail="Kubernetes API error")