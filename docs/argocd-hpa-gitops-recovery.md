# Argo CD HPA GitOps Recovery

## Purpose
Keep the kubeops-app Application configuration reproducible.

## Configuration
- Repository: Zhenyaof/kubeops-platform
- Branch: main
- Path: deploy/kubernetes
- Destination namespace: default
- Ignore /spec/replicas only for Deployment/kubeops-backend in namespace kubeops.
- RespectIgnoreDifferences=true preserves HPA-managed replicas during Sync.

## Recovery
1. Inspect the current Application with kubectl get application kubeops-app -n argocd -o yaml.
2. Review differences with kubectl diff -f infrastructure/argocd/kubeops-app.yaml.
3. Restore configuration with kubectl apply -f infrastructure/argocd/kubeops-app.yaml.
4. Verify with kubectl get hpa,pods -n kubeops.
5. Verify Argo CD with kubectl get application kubeops-app -n argocd.

## Safety
- Review differences before Argo CD Sync.
- Do not manually scale kubeops-backend while HPA manages replicas.
- Do not modify redis-lab.
- This Application manifest is stored outside the current Argo CD source path and must be applied separately.

## Verified HPA Tracking Recovery

During lab validation, the HPA was the only resource reporting
OutOfSync while the application remained Healthy.

The live HPA specification matched the Git manifest, but its
Argo CD tracking annotation was missing.

Recovery procedure:

1. Open the kubeops-app Application in the Argo CD dashboard.
2. Locate HorizontalPodAutoscaler/kubeops-backend.
3. Inspect the resource diff.
4. Synchronize the HPA resource individually.
5. Verify that Argo CD tracking metadata is restored.
6. Confirm that the Application and HPA report Synced.

After recovery, all 15 managed resources reported Synced and
the Application reported Healthy.

Avoid routine kubectl apply operations on Argo CD-managed
resources when dashboard reconciliation is appropriate.
