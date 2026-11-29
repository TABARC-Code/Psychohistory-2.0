# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Synthetic software-disruption scenario and native ledger replay of prior IRENA data."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from .consequences import Link,ablate
from .ledger_transitions import annual_transition
from .transitions import read_releases

UTC=timezone.utc
T=datetime(2025,1,1,tzinfo=UTC)
NODES={'alternative_capability':'software','switching':'software','incumbent_revenue':'software','training_demand':'education','service_creation':'business','compatibility_friction':'software','creator_access':'culture'}

def links():
    def l(i,s,t,lo,hi,lag,m,f):return Link(i,s,t,lo,hi,lag,T,('synthetic:software:'+i,),m,f)
    return [l('a','alternative_capability','switching',.4,.8,1,'Improved capability encourages switching','Matched users do not switch more'),l('b','switching','incumbent_revenue',-.7,-.3,1,'Switching reduces incumbent revenue','Revenue remains unaffected after controlling for prices'),l('c','switching','training_demand',.3,.7,2,'New workflows require training','Training enrolment does not increase'),l('d','training_demand','service_creation',.3,.7,2,'Training supports new services','No increase in service formation'),l('e','alternative_capability','creator_access',.4,.8,1,'Lower barriers expand access','New users do not enter'),l('f','creator_access','service_creation',.2,.6,2,'New creators demand supporting services','Service activity remains unchanged'),l('g','switching','compatibility_friction',.3,.7,1,'Switching introduces interoperability costs','Migration does not increase support burden'),l('h','compatibility_friction','switching',-.6,-.2,1,'Friction discourages switching','Switching remains insensitive to compatibility'),l('i','service_creation','alternative_capability',.1,.3,2,'Complementary services enhance capability','Capability does not improve following service growth')]

def main():
    root=Path(__file__).parent
    scenario=ablate(NODES,links(),'alternative_capability',.1,T,horizon=8,include_hypotheses=True)
    (root/'data/consequence_report.json').write_text(json.dumps(scenario,indent=2,allow_nan=False)+'\n')
    from psychohistory.core.store import Store
    from psychohistory.core.models import Observation
    releases=read_releases(root/'data/renewable_releases.csv'); results=[]
    with TemporaryDirectory() as tmp:
        p=Path(tmp)/'replay.db';store=Store(p)
        try:
            for r in releases:
                # Date-only source: next day 12 UTC avoids claiming intraday availability.
                effective=datetime(r.period,12,31,tzinfo=UTC); available=datetime.combine(r.available,datetime.min.time(),UTC)+timedelta(hours=36)
                for name,value in [('share',r.share),('additions',r.additions)]:
                    store.add_observation(Observation(f'{r.period}:{name}',name,effective,available,value,r.source,ancestry=(r.ancestry,)))
            before=p.read_bytes()
            for r in releases:
                cutoff=datetime.combine(r.available,datetime.min.time(),UTC)+timedelta(hours=36)
                results.append(annual_transition(p,cutoff,'renewable_energy','share','additions','GW'))
            assert p.read_bytes()==before
        finally:store.db.close()
    (root/'data/native_transition_replay.json').write_text(json.dumps({'status':'EXPLORATORY_REPLAY','warning':'Prior manually transcribed IRENA releases; temporary native ledger; date-only availability conservatively shifted 36h from midnight UTC; no empirical validation or new independent evidence.','results':results},indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
