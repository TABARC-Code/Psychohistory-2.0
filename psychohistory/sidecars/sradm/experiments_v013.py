# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Illustrative contrarian review of hypothetical software adoption; no empirical data."""
from .contrarian import *
from .psychohistory_sidecar import Diagnostic,sidecar
from datetime import datetime,timedelta,timezone
from pathlib import Path

T=datetime(2026,1,1,tzinfo=timezone.utc)
artifact=sidecar([Diagnostic('relative_cost_advantage',.4,'fraction',T,T,('synthetic-price-survey',),'12 months','invented price survey')],T,'software',synthetic=True)
claim=Claim('software-example','primary analyst','A cheaper professional software alternative will produce substantial migration within 12 months.','software',T,'12 months',('price',),'opportunity',digest(artifact))
# A prospective-style synthetic fixture. In real work these must be registered and independently gathered.
base=Evidence('price',T,('synthetic-price-survey',),'invented price survey')
contracts={
 'structural':('Compatibility limitations prevent adoption','share of workflows that fail compatibility tests','fraction',.25,True,.12,.04),
 'incentives':('Switching costs offset licence savings','switching cost / annual licence savings','ratio',1,True,1.6,.2),
 'behaviour':('Users resist migration','share of pilot users completing migration','fraction',.5,False,.52,.1),
 'accumulation':('Maintenance burden offsets savings','extra maintenance / annual licence savings','ratio',1,True,.3,.1),
 'triggers':('A scheduled release is delayed','delay beyond deadline','months',2,True,None,None),
 'contagion':('Interoperability limits diffusion','share of partner organisations unable to exchange files','fraction',.3,True,.4,.15),
 'contradiction':('Headline downloads overstate active adoption','share of downloads active after 90 days','fraction',.3,False,.2,.04),
 'threshold':('Training capacity cannot sustain migration','training hours needed / available','ratio',1,True,.7,.15),
}
ch=[];fs=[];ev=[base]
for k,(rival,metric,unit,threshold,higher,value,uncertainty) in contracts.items():
    c=Challenge(k,digest(claim),'contrarian reviewer',rival,metric,unit,threshold,higher,T+timedelta(days=1));ch.append(c)
    if value is None:continue
    ev.append(Evidence(k,T+timedelta(days=2),('synthetic-'+k,), 'invented '+k+' pilot'))
    lo,hi=value-uncertainty,value+uncertainty
    opposed=lo>threshold if higher else hi<threshold
    survives=hi<threshold if higher else lo>threshold
    response=('Primary analyst acknowledges that the rival is supported; substantial migration claim requires revision.' if opposed else 'Primary analyst acknowledges that the test is inconclusive; more evidence is required.' if not survives else 'Primary analyst retains this part of the hypothesis conditionally.')
    reviewer_response=('Counterargument sustained; do not retain original conclusion unchanged.' if opposed else 'Uncertainty straddles threshold; no clearance.' if not survives else 'Specified rival did not survive this test; no wider causal claim.')
    fs.append(Finding(digest(c),(k,),value,uncertainty,response,reviewer_response,T+timedelta(days=3)))
result=attach_review(artifact,claim,ch,fs,ev,T+timedelta(days=4))
if __name__=='__main__':
    (Path(__file__).resolve().parent / 'data/contrarian_review_example.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['contrarian_review_status'])
    for r in result['contrarian_review']['reviews']:print(r['mechanism'],r['status'])
