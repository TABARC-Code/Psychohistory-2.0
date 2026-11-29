# ruff: noqa: E401, E402, E701, E702, E731, E741, F401, F403, F405, F811, F841
"""Principal-only securitisation ledger; integer minor currency units, no double counting."""
from dataclasses import dataclass
from collections import defaultdict


def amount(n, positive=False):
    if type(n) is not int or n < int(positive):
        raise ValueError('Expected integer minor units')
    return n


@dataclass(frozen=True)
class Tranche:
    name: str
    principal: int
    owner: str
    def __post_init__(self):
        amount(self.principal, True)
        if not self.name or not self.owner: raise ValueError('Missing name or owner')


class Ledger:
    """Tranches ordered first loss to last loss. Transfers are face value, not sale cash."""
    def __init__(self, pool_id, principal, tranches):
        self.pool_id = pool_id
        self.original = amount(principal, True)
        tranches = tuple(tranches)
        if not pool_id or not tranches or len({t.name for t in tranches}) != len(tranches):
            raise ValueError('Missing pool or duplicate tranche')
        if sum(t.principal for t in tranches) != principal:
            raise ValueError('Tranches must exactly cover pool')
        self._order = tuple(t.name for t in tranches)
        self._positions = {t.name: {t.owner:t.principal} for t in tranches}
        self._losses = defaultdict(int)
        self._events = []

    def transfer(self, tranche, seller, buyer, principal):
        amount(principal, True)
        if not buyer or not seller or seller == buyer: raise ValueError('Invalid transfer')
        positions = self._positions[tranche]
        if positions.get(seller,0) < principal: raise ValueError('Insufficient holding')
        positions[seller] -= principal
        positions[buyer] = positions.get(buyer,0)+principal
        self._events.append(dict(type='transfer',tranche=tranche,seller=seller,buyer=buyer,principal=principal))
        self.reconcile()

    def write_down(self, loss):
        amount(loss, True)
        if loss > self.outstanding: raise ValueError('Loss exceeds remaining principal')
        remaining=loss; allocated=defaultdict(int); detail={}
        for name in self._order:
            p=self._positions[name]; total=sum(p.values()); take=min(total,remaining)
            if not take: continue
            # Largest remainder apportionment, stable alphabetical tie-break.
            cuts={k:take*v//total for k,v in p.items() if v}
            remainder=take-sum(cuts.values())
            ranked=sorted(cuts,key=lambda k:(-(take*p[k]%total),k))
            for k in ranked[:remainder]: cuts[k]+=1
            for k,v in cuts.items():
                p[k]-=v; self._losses[k]+=v; allocated[k]+=v
            detail[name]=cuts; remaining-=take
        assert remaining==0
        self._events.append(dict(type='write_down',loss=loss,allocation=detail))
        self.reconcile()
        return dict(allocated)

    @property
    def outstanding(self): return sum(sum(p.values()) for p in self._positions.values())

    def reconcile(self):
        if any(v<0 for p in self._positions.values() for v in p.values()): raise ArithmeticError('Negative holding')
        if self.original != self.outstanding+sum(self._losses.values()): raise ArithmeticError('Unbalanced principal')
        return True

    def report(self):
        import copy
        holders=defaultdict(int)
        for p in self._positions.values():
            for k,v in p.items(): holders[k]+=v
        return dict(pool=self.pool_id,original=self.original,outstanding=self.outstanding,
                    positions=copy.deepcopy(self._positions),holders=dict(holders),losses=dict(self._losses),events=copy.deepcopy(self._events))


def aggregate(ledgers):
    holders=defaultdict(int); losses=defaultdict(int); seen=set()
    for ledger in ledgers:
        if ledger.pool_id in seen: raise ValueError('Duplicate underlying pool')
        seen.add(ledger.pool_id); ledger.reconcile(); report=ledger.report()
        for k,v in report['holders'].items(): holders[k]+=v
        for k,v in report['losses'].items(): losses[k]+=v
    return dict(holders=dict(holders),losses=dict(losses))
