# Local Image Deployment with Kubernetes and Argo CD

## 1. Overview

This document describes how the KubeOps backend was deployed to the local Kubernetes cluster using a locally built container image and Argo CD.

The deployment workflow:

1. Build the backend image locally using Podman.
2. Export the image as a TAR archive.
3. Import the image into containerd.
4. Update the Kubernetes Deployment manifest in Git.
5. Push the change through a feature branch and pull request.
6. Merge the pull request into main.
7. Refresh and manually synchronize the Argo CD application.
8. Verify the deployment and test the backend APIs.

This approach demonstrates GitOps-based deployment without requiring a public container registry.

## 2. Build the Backend Image

From the repository root:

    podman build -t localhost/kubeops-backend:cd-test ./backend

Verify the image:

    podman images | grep kubeops-backend

## 3. Export the Image

    podman save -o /tmp/kubeops-backend-cd-test.tar localhost/kubeops-backend:cd-test

## 4. Import the Image into containerd

    sudo ctr -n k8s.io images import /tmp/kubeops-backend-cd-test.tar

Verify:

    sudo ctr -n k8s.io images list | grep kubeops-backend

Expected image:

    localhost/kubeops-backend:cd-test

## 5. Update the Kubernetes Deployment Manifest

Manifest location:

    deploy/kubernetes/fastapi-deployment.yaml

Container image configuration:

    image: localhost/kubeops-backend:cd-test
    imagePullPolicy: Never

imagePullPolicy: Never tells Kubernetes not to pull the image from a registry. The image must already exist in the container runtime on the node where the Pod is scheduled.

## 6. Commit and Push the Git Change

Create a feature branch:

    git switch main
    git pull origin main
    git switch -c feature/cd-local-image-deployment

Review the changes:

    git diff --check
    git diff

Commit:

    git add deploy/kubernetes/fastapi-deployment.yaml
    git commit -m "feat(cd): deploy updated local backend image"

Push:

    git push -u origin feature/cd-local-image-deployment

Create a pull request on GitHub and merge it into main after review.

## 7. Synchronize with Argo CD

The Argo CD application is configured with:

| Setting | Value |
|---|---|
| Application | kubeops-app |
| Repository | https://github.com/Zhenyaof/kubeops-platform.git |
| Revision | main |
| Path | deploy/kubernetes |
| Destination | https://kubernetes.default.svc |
| Namespace | default |

After merging the pull request:

1. Open the Argo CD UI.
2. Open the kubeops-app application.
3. Refresh the application to retrieve the latest Git revision.
4. Confirm that the application shows OutOfSync.
5. Click Sync to apply the updated manifests.
6. Wait for synchronization and health checks to complete.

Automatic sync remains disabled. Pruning is also disabled to avoid automatically deleting resources that are no longer present in Git.

## 8. Verify the Deployment

Check the Argo CD application:

    kubectl get application kubeops-app -n argocd

Expected status:

    NAME          SYNC STATUS   HEALTH STATUS
    kubeops-app   Synced        Healthy

Check the backend rollout:

    kubectl rollout status deployment/kubeops-backend -n kubeops

Check the backend Pods:

    kubectl get pods -n kubeops -l app.kubernetes.io/name=kubeops-backend

The backend Pod should be Running and ready.

## 9. Verify the Backend APIs

The backend is accessible through the Nginx LoadBalancer at:

    http://192.168.166.10

### Health endpoint

    curl -i http://192.168.166.10/health

### OpenAPI endpoints

Check the API paths exposed by the deployed backend:

    curl -s http://192.168.166.10/openapi.json | python3 -c "import json,sys; print('\n'.join(json.load(sys.stdin)['paths'].keys()))"

The deployed API includes:

- /health
- /api/v1/cluster/pods
- /api/v1/cluster/pods/{namespace}/{pod_name}
- /api/v1/cluster/nodes
- /api/v1/cluster/services
- /api/v1/cluster/deployments
- /api/v1/cluster/namespaces
- /api/v1/cluster/pods/{namespace}/{pod_name}/logs
- /api/v1/cluster/events

### Kubernetes Events API

    curl -i http://192.168.166.10/api/v1/cluster/events

### Pod Logs API

Retrieve the current backend Pod name:

    POD_NAME=$(kubectl get pods -n kubeops -l app.kubernetes.io/name=kubeops-backend -o jsonpath='{.items[0].metadata.name}')

Request its logs:

    curl -i "http://192.168.166.10/api/v1/cluster/pods/kubeops/${POD_NAME}/logs"

Successful responses with HTTP 200 OK confirm that the tested endpoints are accessible through the deployment.

## 10. Current Limitations and Future Improvements

This deployment demonstrates a working local-image GitOps workflow, but it is not yet a fully automated CI/CD pipeline.

Current limitations:

- The image is built manually using Podman.
- The image is transferred manually as a TAR archive.
- The image must be imported into containerd before deployment.
- The local image must be available on the Kubernetes node where the Pod runs.
- Argo CD synchronization is performed manually.
- Private GHCR image authentication has not yet been configured.

Future improvements:

1. Configure authenticated access to the private GitHub Container Registry (GHCR) package.
2. Automate image publishing through GitHub Actions.
3. Update Kubernetes manifests with published image tags.
4. Improve the deployment pipeline and image version management.
5. Consider enabling automated Argo CD synchronization after validating the workflow.

## 11. Result

The local-image GitOps deployment was successfully completed.

The updated backend image was imported into containerd, the Kubernetes Deployment manifest was updated through Git, and Argo CD synchronized the merged configuration from the main branch.

The application reached Synced and Healthy status, the backend rollout completed successfully, and the Events and Pod Logs APIs returned HTTP 200 OK.

This milestone establishes the foundation for the next stage: automated image publishing and a more complete CI/CD workflow.
