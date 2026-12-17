from fastapi import FastAPI

app = FastAPI(title="Desafio Gogroup: Operações")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
