from fastapi import FastAPI

app = FastAPI(
    title="KubeOps Platform",
    description="Kubernetes Cluster Management API",
    version="1.0.0"
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "message": "KubeOps Backend is running"
    }