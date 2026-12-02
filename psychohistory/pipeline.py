from .core.validation import validate_observations
from .core.unified import required_modules
from .g1.memetics import analyse_memetic_observations
from .validation.scoring import brier


def evaluate(store, as_of):
    obs = store.observations_as_of(as_of)
    scored = store.scored(as_of)
    measurement = validate_observations(obs, as_of)
    g1 = analyse_memetic_observations([o for o in obs if o.effective_at <= as_of]) if measurement["valid"] else {
        "status": "INVALID", "predictive_input": False, "reason": "measurement validation failed"
    }
    return {
        "execution_status": "DEVELOPMENT_ONLY",
        "integrated_forecast": False,
        "unified_execution": {
            "reported_modules": ["G1_MEMETICS"],
            "not_executed": [m for m in required_modules() if m != "G1_MEMETICS"],
            "reason": "ledger evaluation is not the full unified execution graph"
        },
        "as_of": as_of.isoformat(),
        "measurement": measurement,
        "n_observations": len(obs),
        "g1_memetics": g1,
        "scoring": brier(scored),
        "claims": {
            "overall_brier": "MEASURED" if scored else "UNMEASURED",
            "calibration": "UNMEASURED",
            "false_alert_rate": "UNMEASURED",
            "lead_time_advantage": "UNMEASURED",
        },
    }
