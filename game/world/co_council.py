"""RB18 deterministic staff officers and bounded RTS command arbitration.

The staff receives immutable, player-visible facts. No officer can mutate a
world, house, queue or unit. The simulation thread applies its decisions using
existing controller permissions and validation. No model or thread is needed.
"""
from dataclasses import dataclass
from math import isfinite

COUNCIL_INTERVAL = 5.0
BUDGET_GRANT = 1000
CREDIT_RESERVE = 500
MAX_LOG = 12


@dataclass(frozen=True)
class ProductionQuote:
    id: str
    cost: int
    category: str


@dataclass(frozen=True)
class SquadReport:
    name: str
    role: str
    count: int
    idle: int
    can_defend: bool
    can_attack: bool


@dataclass(frozen=True)
class StaffFacts:
    credits: int
    committed: int
    powered: bool
    own_units: int
    threats: int
    hostiles: int
    can_scout: bool
    remembered: int
    phase: str
    unit_change: int
    ally_available: bool
    quotes: tuple
    squads: tuple


@dataclass(frozen=True)
class Advice:
    officer: str
    priority: str
    message: str
    options: tuple = ()


@dataclass(frozen=True)
class CouncilDecision:
    objective: str
    reports: tuple
    assignments: tuple
    production: str | None
    ally_advice: bool


class EconomyOfficer:
    def advise(self, facts):
        if not facts.powered:
            names=('queue_power',)
            priority='Restore power'
        elif facts.phase in ('Defend','Reinforce') or facts.unit_change <= -3:
            names=('queue_tank','queue_infantry','queue_barracks','queue_factory',
                   'queue_refinery','queue_harvester','queue_power')
            priority='Reinforce'
        else:
            names=('queue_power','queue_refinery','queue_harvester','queue_barracks',
                   'queue_factory','queue_radar','queue_tank','queue_infantry')
            priority='Develop economy'
        quotes={q.id:q for q in facts.quotes}
        # Account for the unpaid portions of normal staged production jobs.
        free=max(0,facts.credits-facts.committed-CREDIT_RESERVE)
        options=tuple(name for name in names if name in quotes and
                      0<quotes[name].cost<=free)
        message=(f'{free} credits available above reserve; consider {options[0][6:]}.'
                 if options else f'{free} credits available above reserve; hold spending.')
        return Advice('Economy',priority,message,options)


class IntelligenceOfficer:
    def advise(self, facts):
        if facts.threats:
            return Advice('Intelligence','Threat alert',f'{facts.threats} visible base threats.')
        if facts.hostiles:
            return Advice('Intelligence','Visible contacts',f'{facts.hostiles} observed hostile contacts.')
        if facts.can_scout:
            return Advice('Intelligence','Reconnaissance',f'Concealed terrain; {facts.remembered} remembered structures.')
        return Advice('Intelligence','Monitor','No visible hostile contacts; no exploration requested.')


class TacticalOfficer:
    def advise(self, facts):
        auto=tuple(s for s in facts.squads if s.role=='auto' and s.count)
        fixed_defenders=sum(s.count for s in facts.squads if s.role=='defense')
        return Advice('Tactics','Allocate forces',
                      f'{sum(s.count for s in auto)} AUTO units; {fixed_defenders} fixed defense units.',
                      tuple(s.name for s in auto))

    def allocate(self, facts, objective):
        # Fixed-role squads, including explicit reserves, are never reassigned.
        # Each AUTO squad receives at most one mission; busy orders are untouched.
        auto=[s for s in facts.squads if s.role=='auto' and s.count]
        ordered=sorted(auto,key=lambda s:(-s.idle,-s.count,s.name))
        roles={s.name:'reserve' for s in ordered}
        if facts.threats:
            for s in ordered:
                if s.can_defend:
                    roles[s.name]='defense'
        elif objective in ('Protect logistics','Reinforce'):
            # Protect automatic troops during economy recovery/reinforcement.
            for s in ordered:
                roles[s.name]='defense'
        else:
            # Maintain one automatic defense squad when no fixed defenders exist,
            # unless the only available squad is needed for a combat/recon mission.
            fixed=any(s.role=='defense' and s.count for s in facts.squads)
            if len(ordered)>1 and not fixed:
                # Keep strongest roster on defense; use the remaining missions
                # for pressure and reconnaissance.
                guard=max(ordered,key=lambda s:(s.count,s.idle,s.name))
                roles[guard.name]='defense'
                ordered.remove(guard)
            if facts.hostiles:
                for s in ordered:
                    if s.can_attack:
                        roles[s.name]='assault'
            if facts.can_scout and objective!='Reinforce':
                scout=next((s for s in ordered if roles[s.name]=='reserve' and s.idle),None)
                if scout is not None:
                    roles[scout.name]='scout'
            # Do not launch an omniscient attack or move idle reserves blindly.
        return tuple((s.name,roles[s.name]) for s in auto)


class StrategyOfficer:
    def advise(self, facts, economy, intelligence, tactics):
        # Resolve conflicting staff priorities: visible danger beats economy,
        # then restore supply and replenish losses before seeking pressure/recon.
        if intelligence.priority=='Threat alert':
            objective='Protect base'
        elif economy.priority=='Restore power' or facts.phase=='Economy':
            objective='Protect logistics'
        elif economy.priority=='Reinforce':
            objective='Reinforce'
        elif intelligence.priority=='Visible contacts':
            objective='Visible pressure'
        elif intelligence.priority=='Reconnaissance':
            objective='Gather intelligence'
        else:
            objective='Develop'
        ally=bool(facts.ally_available and intelligence.priority=='Threat alert')
        message=('Consider approved ally defense.' if ally else
                 'No AUTO squads; keep fixed roles.' if not tactics.options else
                 f'Coordinate {economy.priority.lower()} and {intelligence.priority.lower()}.')
        return Advice('Strategy',objective,message,('ally_support',) if ally else ())


class StaffCouncil:
    """Session-local authority and bounded decision journal."""
    def __init__(self):
        self.economy=EconomyOfficer()
        self.intelligence=IntelligenceOfficer()
        self.tactics=TacticalOfficer()
        self.strategy=StrategyOfficer()
        self.reset()

    def reset(self):
        self.enabled=False
        self.budget=0
        self.spent=0
        self.elapsed=0.0
        self.decision=None
        self.cycles=0
        self.journal=[]

    def note(self, message):
        self.journal.append(str(message)[:180])
        del self.journal[:-MAX_LOG]

    def toggle(self):
        self.enabled=not self.enabled
        self.budget=0
        self.decision=None
        self.elapsed=COUNCIL_INTERVAL
        self.note('Council enabled (no spending authority).' if self.enabled else 'Council disabled; budget revoked.')
        return self.enabled

    def toggle_budget(self):
        if not self.enabled:
            return False
        # Revoke remaining authority or grant exactly one new budget deliberately.
        self.budget=0 if self.budget else BUDGET_GRANT
        self.note(f'Production authorization: {self.budget} credits remaining.')
        return True

    def due(self, dt):
        if not self.enabled or not isinstance(dt,(int,float)) or not isfinite(dt) or dt<=0:
            return False
        self.elapsed+=dt
        if self.elapsed<COUNCIL_INTERVAL:
            return False
        self.elapsed%=COUNCIL_INTERVAL
        return True

    def evaluate(self, facts):
        econ=self.economy.advise(facts)
        intel=self.intelligence.advise(facts)
        tactics=self.tactics.advise(facts)
        strategy=self.strategy.advise(facts,econ,intel,tactics)
        assignments=self.tactics.allocate(facts,strategy.priority)
        quotes={q.id:q for q in facts.quotes}
        production=next((name for name in econ.options if quotes[name].cost<=self.budget),None)
        return CouncilDecision(strategy.priority,(econ,intel,tactics,strategy),
                               assignments,production,bool(strategy.options))

    def decide(self, facts):
        self.decision=self.evaluate(facts)
        self.cycles+=1
        self.note(f'{self.decision.objective}: '+(', '.join(f'{name} {role}' for name,role in self.decision.assignments) or 'no AUTO squads'))
        return self.decision

    def role(self, squad):
        if squad.role!='auto':
            return squad.role
        if not self.enabled or self.decision is None:
            return 'reserve'
        return dict(self.decision.assignments).get(squad.name,'reserve')

    def debit(self, cost):
        # Count gross authorized commitments, not refunds or staged payments.
        if type(cost) is not int or not self.enabled or not 0<cost<=self.budget:
            return False
        self.budget-=cost
        self.spent+=cost
        return True

    def summary(self):
        decision=self.decision
        return dict(enabled=self.enabled,budget=self.budget,committed=self.spent,cycles=self.cycles,
                    objective=decision.objective if decision else 'Awaiting council' if self.enabled else 'Offline',
                    officers=[dict(officer=r.officer,priority=r.priority,message=r.message) for r in decision.reports] if decision else [],
                    assignments=dict(decision.assignments) if decision else {},
                    ally_advice=bool(decision and decision.ally_advice),
                    latest=self.journal[-1] if self.journal else '')
