from __future__ import annotations

from pathlib import Path


def predict_pass(models_dir: Path, activity_kind: str, runtime_ms: float) -> dict | None:
    path = models_dir / "activity.joblib"
    if not path.is_file():
        return None
    import joblib

    bundle = joblib.load(path)
    kinds = list(bundle.get("kinds") or [])
    kind = str(activity_kind or "")
    features = [[float(runtime_ms), float(kinds.index(kind) if kind in kinds else -1)]]
    model = bundle["model"]
    probability = float(model.predict_proba(features)[0][1])
    return {
        "passed": probability >= 0.5,
        "probability": round(probability, 4),
        "activityKind": kind,
        "runtimeMs": float(runtime_ms),
    }
