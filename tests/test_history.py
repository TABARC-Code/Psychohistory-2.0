from itertools import pairwise
import math
from datetime import timedelta

from psychohistory.anchors.history import Config, guide_snapshot, guide_store, month_end, replay_snapshot
from psychohistory.core.models import Observation
from psychohistory.core.store import Store


def series():
    return {i:100*math.exp(.03*math.sin(i*math.pi/3)) for i in range(100)}


def test_future_changes_do_not_change_guidance():
    data=series()
    cfg=Config()
    before=guide_snapshot(data,80,cfg)
    assert before["status"]=="RESEARCH_GUIDANCE"
    for i in range(81,100):
        data[i]=1e8
    assert guide_snapshot(data,80,cfg)==before
    origins=sorted(m["origin"] for m in before["matches"])
    assert all(i+cfg.horizon<80-cfg.window+1 for i in origins)
    assert all(b-a>=cfg.window+cfg.horizon for a,b in pairwise(origins))


def test_abstention_and_coverage():
    data=series()
    data[80]=0
    assert guide_snapshot(data,80)["status"]=="UNRESOLVED"
    assert guide_snapshot(series(),6)["status"]=="UNRESOLVED"
    result=replay_snapshot(series(),60,80)
    assert result["origins"]==21
    assert 0<=result["coverage"]<=1
    assert result["predictive_input"] is False


def test_release_cutoff(tmp_path):
    store=Store(tmp_path/"h.db")
    offset=2020*12
    for i,v in series().items():
        store.add_observation(Observation(str(i),"x",month_end(offset+i-1),month_end(offset+i)+timedelta(days=2),v,"source"))
    cutoff=month_end(offset+80)+timedelta(days=3)
    result=guide_store(store,cutoff,"x","source")
    assert result["status"]=="RESEARCH_GUIDANCE"
    assert result["predictive_input"] is False
    store.add_observation(Observation("revision","x",month_end(offset+79),cutoff+timedelta(days=1),99999,"source",vintage="second"))
    assert guide_store(store,cutoff,"x","source")==result
