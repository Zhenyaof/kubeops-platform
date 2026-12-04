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
