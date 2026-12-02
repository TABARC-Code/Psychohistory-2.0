"""HER presence in a unified research run without predictive admission."""
from ..core.unified import ModuleReport, ModuleStatus


def report_her(registry, as_of):
    if registry is None:
        return ModuleReport("HER", ModuleStatus.UNAVAILABLE, note="No HER registry supplied")
    packet = registry.export(as_of)
    ids = tuple(r["datum_id"] for r in packet["records"])
    return ModuleReport("HER", ModuleStatus.DIAGNOSTIC_ONLY if ids else ModuleStatus.ZERO_EVIDENCE,
                        evidence_ids=ids, note="Evidence only; not admitted as predictive input")
