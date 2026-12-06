"""Optional HTTP API around the deterministic claim calculation engine."""
from fastapi import FastAPI, HTTPException

from .claim_engine import ClaimInputs, ClaimEstimate, estimate_claim

app = FastAPI(title="Insii Claim Engine", version="0.1.0",
    description="Deterministic claim estimate API. This is not an insurer adjudication endpoint.")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/claims/estimate", response_model=ClaimEstimate)
def create_estimate(payload: ClaimInputs) -> ClaimEstimate:
    try:
        return estimate_claim(payload)
    except (ArithmeticError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Unable to calculate estimate from supplied inputs") from exc
