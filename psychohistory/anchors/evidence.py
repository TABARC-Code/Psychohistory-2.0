"""Retrospective evidence catalogue. Retrieval is not causal or predictive proof."""
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse


def load_catalogue(path):
    records=json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(records,list):
        raise ValueError("catalogue must contain a list of evidence records")
    ids=set()
    required={"id","case","domain","motifs","reference_end","published_on","source_url","observation","hypotheses","watch","divergence"}
    for r in records:
        if not isinstance(r,dict) or not required.issubset(r):
            raise ValueError("incomplete historical evidence record")
        if r["id"] in ids or not r["id"]:
            raise ValueError("duplicate or empty evidence identifier")
        ids.add(r["id"])
        ref,pub=date.fromisoformat(r["reference_end"]),date.fromisoformat(r["published_on"])
        if pub<ref:
            raise ValueError("publication precedes reference end")
        u=urlparse(r["source_url"])
        if u.scheme!="https" or not u.netloc:
            raise ValueError("HTTPS source URL required")
        for field in ("motifs","hypotheses","watch","divergence"):
            if not isinstance(r[field],list) or not r[field] or not all(isinstance(x,str) and x.strip() for x in r[field]):
                raise ValueError("missing or invalid "+field)
    return records


def retrieve_catalogue(records,as_of,*,motif=None,domain=None):
    """Date-only publications are visible only from the next calendar day.

    Motifs and watch conditions are retrospective editorial hypotheses, not
    evidence that a historical analyst would have formulated them.
    """
    cutoff=date.fromisoformat(as_of) if isinstance(as_of,str) else as_of
    visible=[]
    for r in records:
        if date.fromisoformat(r["published_on"])>=cutoff:
            continue
        if motif is not None and motif not in r["motifs"]:
            continue
        if domain is not None and r["domain"]!=domain:
            continue
        visible.append(r)
    visible.sort(key=lambda r:(r["published_on"],r["id"]))
    return {"mode":"HISTORICAL_CATALOGUE_RETROSPECTIVE_CURATED","predictive_input":False,
            "as_of":cutoff.isoformat(),"status":"DIAGNOSTIC_ONLY" if visible else "UNRESOLVED",
            "records":visible,"case_count":len({r["case"] for r in visible}),
            "warning":"Retrospective case selection and mechanism labels; not a vintage-complete or representative training set. No calibrated probabilities."}
