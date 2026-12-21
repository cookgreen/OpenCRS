"""RB17: player-scoped, opt-in RTS co-commander.

A provider chooses an offered plan ID, never a script, coordinate or unit ID.
Only the simulation thread reads/mutates the world. Online requests are explicit.
"""
from dataclasses import dataclass, field
from queue import Empty, Queue
from threading import Thread
from time import monotonic
from types import SimpleNamespace

from game.world.combat import available_weapons, distance, hostile
from game.world.stock_scenario import PROFILES, scout_destination
from game.world.co_language import clean_request, recognize, production_mentions
from game.world.co_squads import Squad, SQUAD_NAMES, MAX_SQUAD, ROLES
from game.world.co_strategy import StrategyMemory
from game.world.co_operations import Operations
from game.world.co_council import (StaffCouncil, StaffFacts, SquadReport, ProductionQuote,
                                   CREDIT_RESERVE)

MAX_CONTACTS = 4
PLAN_TTL = 30.0
ONLINE_TIMEOUT = 10.0
DEMO_PROFILE = dict(power='POWER', refinery='REFINERY', barracks='BARRACKS',
                    factory='FACTORY', radar='RADAR', infantry='RIFLE',
                    harvester='HARVESTER', tank='TANK')


@dataclass(frozen=True)
class Option:
    id: str
    label: str
    reason: str
    action: str
    target: object = field(default=None, repr=False, compare=False)
    cost: int = 0


@dataclass(frozen=True)
class Briefing:
    units: tuple
    orders: tuple
    options: tuple
    summary: dict
    created: float


def _order(unit):
    return (id(unit.attack_target), id(unit.capture_target), unit.goal)


def _kind(entity):
    spec = getattr(entity, 'unit_type', None) or getattr(entity, 'build_spec', None)
    return str(getattr(spec, 'id', getattr(entity, 'kind', 'contact')))[:32]


def _worker(requester, payload, result):
    # No world, game state, widgets or controller are passed into this thread.
    try:
        result.put((True, requester(payload)))
    except Exception:
        # API exceptions may contain secrets or remote response bodies.
        result.put((False, None))


class CoCommander:
    def __init__(self, economy, *, requester=None, clock=monotonic, unshrouded=False, ally=None):
        self.economy = economy
        self.world = economy.world
        self.owner = self.world.player_owner
        self.unshrouded = unshrouded
        self.ally=ally
        self.clock = clock
        if requester is None:
            from game.world.llm_commander import request_plan
            requester = request_plan
        self.requester = requester
        self.briefing = None
        self.proposal = None
        self.reason = ''
        self.source = ''
        self.status = 'Select combat units, or ask for production advice.'
        self.squads = [Squad(name) for name in SQUAD_NAMES]
        self.active_squad = 0
        self.memory=StrategyMemory()
        self.council=StaffCouncil()
        self.operations=Operations()
        self.outlook=None
        self._defense_elapsed = 0.0
        self._scout_cursor = 0
        self._job = None
        self._closed = False

    def _combat(self, unit):
        return (self.world.controllable(unit) and bool(unit.weapons)
                and not getattr(unit, 'engineer', False)
                and getattr(unit, 'kind', '').upper() != 'HARVESTER')

    def _selected(self):
        return tuple(u for u in self.world.units if u.selected and self._combat(u))

    def _visible_enemy(self, entity):
        vis = self.world.visibility
        return (entity.health > 0
                and hostile(SimpleNamespace(owner=self.owner), entity, self.world.allies)
                and (vis.sees(entity) if vis is not None else self.unshrouded))

    def _contacts(self):
        return [e for e in self.world.units + self.world.buildings if self._visible_enemy(e)]

    def _near_base(self, target):
        return any(b.health > 0 and b.owner.casefold() == self.owner.casefold()
                   and distance(target, b) <= 6 for b in self.world.buildings)

    def _production(self):
        """Offer affordable available types; only one job may be approved."""
        self.economy.sync()
        house = self.economy.player
        profile = PROFILES.get(self.owner, DEMO_PROFILE if self.owner == 'Player' else {})
        owned = {b.build_spec.id.casefold() for b in house.buildings}
        harvesters = any(u.health > 0 and u.owner.casefold() == self.owner.casefold()
                         and getattr(u, 'kind', '').upper() == 'HARVESTER' for u in self.world.units)
        keys = ['power', 'refinery', 'barracks', 'factory', 'radar', 'infantry',
                *(['harvester','tank'] if not harvesters else ['tank','harvester'])]
        options = []
        for key in keys:
            identifier = profile.get(key)
            spec = self.economy.specs.get(identifier.casefold()) if identifier else None
            if not spec or house.queues.get(spec.category) or house.eligibility(spec):
                continue
            if spec.category == 'building' and spec.id.casefold() in owned and not (key == 'power' and not house.powered):
                continue
            policy = house.production_policy
            cost = policy.quote(spec)[0] if policy is not None else spec.cost
            if cost > house.credits or cost < 0:
                continue
            options.append(Option('queue_' + key, 'Queue ' + spec.id + f' ({cost} credits)',
                                  'Expand or reinforce using the normal production queue.',
                                  'queue', spec, cost))
        return options

    def _make_briefing(self):
        selected = self._selected()
        # More than MAX_SQUAD never means implicit control of a subset.
        units = selected if len(selected) <= MAX_SQUAD else ()
        contacts = self._contacts()
        options = []
        if units:
            compatible = [e for e in contacts if any(available_weapons(u, e) for u in units)]
            compatible.sort(key=lambda e: (not self._near_base(e),
                                            min(distance(u, e) for u in units)))
            for i, e in enumerate(compatible[:MAX_CONTACTS]):
                defenders = sum(bool(available_weapons(u, e)) for u in units)
                cell = (round(e.grid_x), round(e.grid_y))
                options.append(Option(f'engage_{i}', f"Engage {_kind(e)} at {cell} ({defenders} unit{'s' if defenders!=1 else ''})",
                                      'Intercept a visible threat near our base.' if self._near_base(e)
                                      else 'Attack a currently visible contact with compatible units.',
                                      'engage', e))
        options.extend(self._production())
        if units and self.world.visibility is not None and any(self._idle(u) for u in units):
            options.append(Option('scout','Scout with up to two idle selected units',
                                  'Explore concealed cells using bounded existing pathfinding.','scout'))
        if units:
            options.append(Option('hold', f'Halt {len(units)} selected combat units',
                                  'Keep the selected squad in place and await orders.', 'hold'))
        if self.ally is not None and self.ally.can_support():
            options.append(Option('ally_support','Request allied defense for 20 seconds',
                                  'Ask the independent AI teammate to prioritize friendly defense.',
                                  'ally_support',self.ally))
        options.append(Option('observe', 'Observe; no orders',
                              'Wait for a better opportunity.', 'observe'))
        summary=self._statistics(contacts)
        summary.update(selected_combat=len(selected),
                       squads=[dict(name=s.name,role=s.role,count=len(s.members)) for s in self.squads],
                       choices=[dict(id=o.id,label=o.label,purpose=o.reason) for o in options])
        self.outlook=self.memory.outlook(summary,can_scout=self._can_scout())
        summary['strategy']=self.outlook.copy()
        if self.ally is not None: summary['ally']=self.ally_status()
        if self.council.enabled:
            summary['council']=self.council.summary()
            summary['operations']=self.operations.summary()
        return Briefing(units, tuple(_order(u) for u in units), tuple(options), summary, self.clock())

    def command_ally(self, mode, pos=None):
        """Validate a player-selected target using the existing fog-of-war boundary."""
        if self.ally is None or not self.ally.can_support():
            return False
        if mode in ("guard","plan"):
            if pos is None:
                return False
            cell=self.world.map.screen_to_grid(*pos)
            return self.ally.request_directive(mode,cell=cell)
        if mode=="strike":
            target=self.world.enemy_at(pos) if pos is not None else None
            if target is None or not self._visible_enemy(target):
                return False
            return self.ally.request_directive(mode,target=target)
        if mode=="aid":
            return self.ally.request_support()
        return self.ally.request_directive(mode)

    def ally_status(self):
        if self.ally is None:
            return None
        name=self.ally.house.name.casefold()
        return dict(available=self.ally.can_support(),
                    units=sum(u.health>0 and u.owner.casefold()==name for u in self.world.units),
                    buildings=sum(b.health>0 and b.owner.casefold()==name for b in self.world.buildings),
                    support_seconds=round(self.ally.support_remaining,1),
                    directive=self.ally.directive, launched=self.ally.directive_launched)

    def _can_scout(self):
        vis=self.world.visibility
        if vis is None:
            return False
        m=self.world.map
        total=len(m.tiles) if m.tiles is not None else m.rows*m.cols
        return len(vis.explored)<total or any(c not in vis.visible for c in self.memory.contacts)

    def _statistics(self,contacts):
        house=self.economy.player
        return dict(credits=int(house.credits),power_output=int(house.power_output),
                    power_drain=int(house.power_drain),
                    own_units=sum(self.world.controllable(u) for u in self.world.units),
                    own_buildings=sum(b.health>0 and b.owner.casefold()==self.owner.casefold()
                                      for b in self.world.buildings),
                    visible_hostiles=len(contacts),
                    visible_base_threats=sum(self._near_base(e) for e in contacts))

    def _record_memory(self,dt):
        if not self.memory.advance(dt):
            return
        contacts=self._contacts()
        observed={id(e) for e in contacts}
        vis=self.world.visibility
        structures={(b.grid_x,b.grid_y) for b in self.world.buildings if id(b) in observed
                    and (vis is None or (b.grid_x,b.grid_y) in vis.explored)}
        # Only previously remembered or actually seen structure cells.
        seen=vis.visible if vis is not None else set(self.memory.contacts) if self.unshrouded else set()
        data=self._statistics(contacts)
        self.memory.record(data,seen,structures)
        self.outlook=self.memory.outlook(data,can_scout=self._can_scout())

    def memory_snapshot(self):
        return self.memory.snapshot()

    def restore_memory(self,data):
        vis=self.world.visibility
        self.memory=StrategyMemory.restore(data,lambda c:self.world.map.contains(c) and
            (c in vis.explored if vis is not None else self.unshrouded))
        self.outlook=None

    def toggle_council(self):
        if self._closed:
            return False
        enabled=self.council.toggle()
        if not enabled: self.operations.revoke()
        self.status=('Council enabled. Set delegated squads to AUTO; spending disabled.'
                     if enabled else 'Council disabled and production authority revoked.')
        return enabled

    def toggle_council_budget(self):
        if self._closed or not self.council.toggle_budget():
            return False
        self.status=f'Council production authorization: {self.council.budget} credits.'
        return True

    def cycle_budget_limit(self):
        return not self._closed and self.council.cycle_budget_limit()

    def cycle_doctrine(self):
        if not self._closed:
            return self.council.cycle_doctrine()

    def toggle_operations(self):
        if self._closed or not self.council.enabled:
            return False
        return self.operations.toggle()

    def _unpaid_commitments(self):
        # Normal staged retail production pays over time. Check outstanding
        # commitments across ALL existing queues before authorizing another job.
        return sum(max(0,job.price-job.paid)
                   for queue in self.economy.player.queues.values() for job in queue
                   if job.stage is not None)

    def _staff_facts(self, contacts, options):
        stats=self._statistics(contacts)
        outlook=self.memory.outlook(stats,can_scout=self._can_scout())
        threats=[e for e in contacts if self._near_base(e)]
        squads=[]
        for squad in self.squads:
            members=tuple(u for u in squad.members.values() if self._combat(u) and not u.selected)
            idle=tuple(u for u in members if self._idle(u))
            # Include already busy members' compatibility in the intended role:
            # existing orders are never interrupted, even when priority changes.
            squads.append(SquadReport(squad.name,squad.role,len(members),len(idle),
                                      any(available_weapons(u,e) for u in members for e in threats),
                                      any(available_weapons(u,e) for u in members for e in contacts)))
        return StaffFacts(stats['credits'],self._unpaid_commitments(),self.economy.player.powered,
                          stats['own_units'],stats['visible_base_threats'],stats['visible_hostiles'],
                          self._can_scout(),len(self.memory.contacts),outlook['phase'],outlook['unit_change'],
                          self.ally is not None and self.ally.can_support(),
                          tuple(ProductionQuote(o.id,o.cost,o.target.category) for o in options),
                          tuple(squads))

    def staff_preview(self):
        options=self._production()
        decision=self.council.evaluate(self._staff_facts(self._contacts(),options))
        return dict(objective=decision.objective,
                    officers=[dict(officer=r.officer,priority=r.priority,message=r.message)
                              for r in decision.reports], assignments=dict(decision.assignments),
                    ally_advice=decision.ally_advice)

    def council_report(self):
        # Read-only even if council is disabled; a text request grants no authority.
        decision=self.staff_preview()
        self.briefing=self.proposal=None
        self.source='STAFF REPORT: '+decision['objective']
        self.reason=' | '.join(f"{r['officer']}: {r['priority']}" for r in decision['officers'])
        self.status='Advisory only; open Staff for council controls.'

    def _council_produce(self, option):
        if not self.council.enabled or self.proposal is not None or self.pending:
            return False
        if self.economy.placing or self.economy.action_mode:
            return False
        # Re-evaluate the exact offered record on the simulation thread; neither
        # an officer nor an online model can choose arbitrary purchase identifiers.
        fresh=next((o for o in self._production() if o.id==option.id and
                    o.target is option.target and o.cost==option.cost),None)
        if (fresh is None or type(fresh.cost) is not int or
                not 0<fresh.cost<=self.council.budget or
                self.economy.player.credits-self._unpaid_commitments()-fresh.cost<CREDIT_RESERVE):
            return False
        if not self.economy.enqueue(fresh.target.id):
            return False
        self.council.debit(fresh.cost)
        self.operations.track(self.economy.player.queues[fresh.target.category][-1])
        self.council.note(f'Queued {fresh.target.id}: {fresh.cost} credits; {self.council.budget} remaining.')
        return True

    def _update_council(self, dt):
        if not self.council.due(dt):
            return
        options=self._production()
        decision=self.council.decide(self._staff_facts(self._contacts(),options))
        if decision.production:
            # RB19 logistics can fill independent production lanes in one
            # council cycle. Each exact quote is revalidated separately.
            names=(decision.reports[0].options if self.operations.enabled else
                   (decision.production,))
            lanes=set()
            offered={o.id:o for o in options}
            for name in names:
                option=offered.get(name)
                if option is not None and option.target.category not in lanes:
                    if self._council_produce(option):
                        lanes.add(option.target.category)
                        if len(lanes)>=3: break

    def _set_plan(self, briefing, option, source, reason=None):
        self.briefing = briefing
        self.proposal = option
        self.reason = reason or option.reason
        self.source = source
        self.status = (f'Select at most {MAX_SQUAD} combat units for squad orders.'
                       if briefing.summary['selected_combat'] > MAX_SQUAD
                       else 'Review and approve, or request a new plan.')

    def _local(self, briefing, source='Local'):
        # The offered option order prioritizes visible base threats, then
        # compatible contacts, useful affordable production, halt, observe.
        self._set_plan(briefing, briefing.options[0], source)

    def battle_report(self):
        briefing = self._make_briefing()
        data = briefing.summary
        self.briefing = self.proposal = None
        self.source = 'BATTLE REPORT'
        self.reason = (f"Credits {data['credits']} | Power {data['power_output']}/{data['power_drain']} | "
                       f"Own units {data['own_units']}, buildings {data['own_buildings']} | "
                       f"Visible hostiles {data['visible_hostiles']}, base threats {data['visible_base_threats']}. Strategy: {data['strategy']['phase']}.")
        self.status = 'Current player-visible situation; no orders issued.'
        if 'ally' in data: self.reason+=f" Ally: {data['ally']['units']} units, {data['ally']['buildings']} buildings."

    def _intent_options(self, briefing, intent, request=''):
        if intent == 'defend':
            return [o for o in briefing.options if o.action=='engage' and self._near_base(o.target)]
        if intent == 'attack':
            return [o for o in briefing.options if o.action=='engage']
        if intent == 'hold':
            return [o for o in briefing.options if o.action=='hold']
        if intent in ('produce','economy'):
            preferred=production_mentions(request)
            if len(preferred)>1:
                return []
            if preferred:
                return [o for o in briefing.options if o.id=='queue_'+preferred[0]]
            if intent=='economy':
                return [o for o in briefing.options if o.id in ('queue_power','queue_refinery','queue_harvester')]
            return [o for o in briefing.options if o.action=='queue']
        if intent=='ally':
            return [o for o in briefing.options if o.action=='ally_support']
        if intent=='scout':
            return [o for o in briefing.options if o.action=='scout']
        return []

    def local_plan(self, request=''):
        if self._closed:
            return
        intent = recognize(request)
        if intent == 'council':
            self.council_report()
            return
        if intent == 'report':
            self.battle_report()
            return
        briefing = self._make_briefing()
        if intent == 'auto':
            self._local(briefing)
            return
        if intent=='strategy':
            strategy=briefing.summary['strategy']
            choices=self._intent_options(briefing,strategy['intent'])
            option=choices[0] if choices else next(o for o in briefing.options if o.action=='observe')
            self._set_plan(briefing,option,'Strategy: '+strategy['phase'],strategy['reason']+' Next: '+strategy['roadmap'][1]+'.')
            return
        choices = self._intent_options(briefing,intent,request)
        if choices:
            self._set_plan(briefing,choices[0],'Local request')
        else:
            self.briefing = self.proposal = None
            self.source = 'LOCAL REQUEST'
            self.reason = ''
            self.status = ('Try defend, attack, hold, produce, economy, scout, strategy, staff, report or ally support.'
                           if intent == 'unknown' else 'No currently valid option for that request.')

    @property
    def pending(self):
        return self._job is not None and self._job[0] is self.briefing and self.proposal is None

    def online_plan(self, request=''):
        if self._closed:
            return
        if self._job is not None:
            self.status = 'Previous online request still finishing; use Local Plan.'
            return
        briefing = self._make_briefing()
        text = clean_request(request)
        if text: briefing.summary['player_request'] = text
        queue = Queue(maxsize=1)
        self._job = (briefing, queue, self.clock())
        self.briefing = briefing
        self.proposal = None
        self.reason = ''
        self.source = 'LLM'
        self.status = 'Sending visible game summary to configured endpoint...'
        thread = Thread(target=_worker, args=(self.requester, briefing.summary, queue),
                        daemon=True, name='opencrs-co-commander')
        try:
            thread.start()
        except RuntimeError:
            self._job = None
            self._fallback(briefing, 'Local fallback')

    def _fallback(self, old, source):
        text = old.summary.get('player_request','')
        self.local_plan(text)
        if self.proposal is not None:
            self.source = source
        else:
            self.source = source
            self.status = 'LLM unavailable. ' + self.status

    def poll(self):
        if self._job is None or self._closed:
            return
        briefing, queue, started = self._job
        current = self.briefing is briefing and self.proposal is None
        try:
            ok, answer = queue.get_nowait()
        except Empty:
            if current and self.clock() - started >= ONLINE_TIMEOUT:
                self._fallback(briefing, 'Local fallback (timeout)')
            return
        self._job = None
        if not current:
            return
        if self.clock() - started >= ONLINE_TIMEOUT:
            self._fallback(briefing, 'Local fallback (timeout)')
            return
        if (ok and isinstance(answer, dict) and set(answer) == {'choice', 'reason'}
                and type(answer['choice']) is str and type(answer['reason']) is str
                and len(answer['reason']) <= 240):
            option = next((o for o in briefing.options if o.id == answer['choice']), None)
            reason = ' '.join(''.join(c for c in answer['reason'][:240] if c.isprintable()).split())
            if option is not None and reason:
                self._set_plan(briefing, option, 'LLM', reason)
                return
        self._fallback(briefing, 'Local fallback (unavailable or invalid)')

    def _fresh_squad(self, briefing):
        current = self._selected()
        return (bool(briefing.units) and tuple(map(id, current)) == tuple(map(id, briefing.units))
                and tuple(_order(u) for u in current) == briefing.orders)

    def _engage(self, unit, target):
        unit.attack_target = target
        unit.capture_target = None
        unit.stop()
        unit.chase_retry = 0.0

    def approve(self):
        """Single-use confirmation, revalidated against the current world."""
        briefing, option = self.briefing, self.proposal
        if self._closed or not briefing or not option:
            self.status = 'No plan to approve.'
            return False
        self.briefing = self.proposal = None
        self.reason = self.source = ''
        if self.clock() - briefing.created > PLAN_TTL:
            self.status = 'Plan expired. Request a new one.'
            return False
        if option.action == 'observe':
            self.status = 'Observation acknowledged; no orders issued.'
            return True
        if option.action=='ally_support':
            if option.target is not self.ally or not self.ally.request_support():
                self.status='Ally is no longer available.'
                return False
            self.status='Ally acknowledged: defensive support requested.'
            return True
        if option.action == 'queue':
            spec = self.economy.specs.get(option.target.id.casefold())
            self.economy.sync()
            house = self.economy.player
            queue_available = spec is option.target and not house.queues.get(spec.category) and not house.eligibility(spec)
            price = (house.production_policy.quote(spec)[0] if queue_available and house.production_policy
                     else spec.cost if queue_available else -1)
            if not queue_available or price != option.cost or not 0 <= price <= house.credits:
                self.status = 'Production changed. Request a new plan.'
                return False
            if not self.economy.enqueue(spec.id):
                self.status = 'Production rejected by normal game rules.'
                return False
            self.status = 'Approved: ' + option.label
            return True
        if not self._fresh_squad(briefing):
            self.status = 'Selection or orders changed. Request a new plan.'
            return False
        if option.action == 'engage':
            target = option.target
            if (not any(e is target for e in self.world.units + self.world.buildings)
                    or not self._visible_enemy(target)):
                self.status = 'Contact lost. Request a new plan.'
                return False
            units = [u for u in briefing.units if available_weapons(u, target)]
            if not units:
                self.status = 'No compatible units remain.'
                return False
            for u in units:
                self._engage(u, target)
        elif option.action == 'scout':
            if not self._send_scouts(briefing.units,2):
                self.status='No reachable concealed destination for idle units.'
                return False
        elif option.action == 'hold':
            for u in briefing.units:
                u.attack_target = u.capture_target = None
                u.stop()
        else:
            self.status = 'Unsupported plan.'
            return False
        self.status = 'Approved: ' + option.label
        return True

    @property
    def delegated(self):
        return {key:u for squad in self.squads for key,u in squad.members.items()}

    @property
    def squad(self):
        return self.squads[self.active_squad]

    def set_role(self, role):
        if role not in ROLES:
            return False
        self.squad.role=role
        self.status=f'{self.squad.name}: {role.title()} - idle units only.'
        return True

    def cycle_role(self):
        return self.set_role(ROLES[(ROLES.index(self.squad.role)+1)%len(ROLES)])

    def select_squad(self, index):
        if type(index) is not int or not 0<=index<len(self.squads):
            return False
        self.active_squad=index
        self.status=f'{self.squad.name}: {self.squad.role.title()} | {len(self.squad.members)} units.'
        return True

    def delegate_selected(self):
        if self._closed:
            return False
        # Remove manually selected units from their earlier squad before assigning.
        self.reclaim_selected()
        units = self._selected()
        if not units or not self.squad.add(units):
            self.status = f'Select combat units; {self.squad.name} holds at most {MAX_SQUAD}.'
            return False
        for u in units:
            u.selected = False
        self.status = f'Delegated to {self.squad.name}. Reselect units to reclaim.'
        return True

    def release_squad(self):
        self.squad.members.clear()
        self.status = f'{self.squad.name} released; existing orders remain.'

    def release_all(self):
        for squad in self.squads:
            squad.members.clear()
        if self.council.enabled: self.council.toggle()
        self.operations.revoke()
        self.status = 'All delegation and council budget revoked; existing orders remain.'

    def reclaim_selected(self):
        for squad in self.squads:
            for key,unit in list(squad.members.items()):
                if unit.selected:
                    del squad.members[key]

    @staticmethod
    def _idle(u):
        return (u.attack_target is None and u.capture_target is None and not u.movement.path and u.goal is None)

    def _send_scouts(self, units, limit):
        vis=self.world.visibility
        if vis is None:
            return 0
        candidates=[u for u in units if self._combat(u) and self._idle(u)]
        if not candidates:
            return 0
        offset=self._scout_cursor%len(candidates)
        ordered=candidates[offset:]+candidates[:offset]
        sent=0
        for u in ordered[:limit]:
            blocked=self.world.blocked_cells(u)|self.world.occupied_by_others(u)
            goal=scout_destination(self.world,u,vis,set(self.memory.contacts),blocked)
            if goal is not None and u.move_to(goal,self.world.map,blocked):
                sent+=1
        self._scout_cursor+=min(limit,len(candidates))
        return sent

    def update(self, dt):
        if self._closed:
            return
        self.poll()
        self._record_memory(dt)
        self.operations.collect(self)
        self.operations.update_placement(self,dt)
        if not self.delegated and not self.council.enabled:
            return
        live = {id(u): u for u in self.world.units}
        # Manual selection immediately revokes permission before any AI order.
        for squad in self.squads:
            for key,u in list(squad.members.items()):
                if live.get(key) is not u or not self._combat(u) or u.selected:
                    del squad.members[key]
        if self.council.enabled: self._update_council(dt)
        self._defense_elapsed += max(0.0, dt)
        if self._defense_elapsed < 1.0 or not self.delegated:
            return
        self._defense_elapsed %= 1.0
        contacts=self._contacts()
        threats=[e for e in contacts if self._near_base(e)]
        scouts=[]
        for squad in self.squads:
            role=self.council.role(squad)
            for u in squad.members.values():
                if not self._idle(u):
                    continue
                if role=='scout':
                    scouts.append(u)
                    continue
                if role=='reserve':
                    continue
                pool=contacts if role=='assault' else threats
                targets=[e for e in pool if available_weapons(u,e)]
                if targets:
                    self._engage(u,min(targets,key=lambda e:distance(u,e)))
        # At most two exploration searches per tick across all squads.
        self._send_scouts(scouts,2)

    def reset(self):
        """A restored checkpoint carries game orders, not permissions or plans."""
        self.release_all()
        self.council.reset()
        self.operations.reset()
        self.economy.completed_production.clear()
        self.memory=StrategyMemory()
        self.outlook=None
        self.active_squad=0
        for squad in self.squads: squad.role='defense'
        self.briefing = self.proposal = None
        self.reason = self.source = ''
        self._defense_elapsed = 0.0
        self._scout_cursor = 0
        self.status = 'Select combat units, or ask for production advice.'
        # An in-flight result is detached. Keep its slot until it completes.

    def close(self):
        self.reset()
        self._closed = True
        self._job = None
