
from fastapi import FastAPI

app = FastAPI(
    title="CYBER-03 API",
    description="AI Agent Authorization Assurance Layer",
    version="0.1.0"
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "CYBER-03 API"
    }
