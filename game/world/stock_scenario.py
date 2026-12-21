"""Original-art battle setup on actual TMP terrain or a stock map."""
from types import SimpleNamespace
from game.world.pathfinding import nearest_reachable
from game.world.stock_setup import faction_of
from game.world.economy import footprint
from game.world.formation import occupied_cells, anchor_blocked
from game.world.combat import hostile, distance, available_weapons
from game.world.ai_teams import TeamDirector
from parsers.ini_parser import IniParser
from math import isfinite
from itertools import islice

PROFILES={
    'Soviet': dict(country='Russians',yard='NACNST',power='NAPOWR',barracks='NAHAND',
        refinery='NAREFN',factory='NAWEAP',radar='NARADR',infantry='E2',tank='HTNK',harvester='HARV'),
    'Allied': dict(country='Americans',yard='GACNST',power='GAPOWR',barracks='GAPILE',
        refinery='GAREFN',factory='GAWEAP',radar='GAAIRC',infantry='E1',tank='MTNK',harvester='CMIN'),
}


def flat_terrain(atlas, size=32):
    """Construct a test arena from the original theater's clear tile, not a stock map."""
    tile=atlas.cell(0,0)
    if tile is None or tile.land in (7,8,9,15):
        raise ValueError('Theater tile zero is not a supported clear tile')
    tiles={(x,y):SimpleNamespace(index=0,subtile=0,height=0) for x in range(size) for y in range(size)}
    return SimpleNamespace(rows=size,cols=size,tiles=tiles,normalize=lambda x,y:(x,y),terrain_objects={})


def free_origins(world, size, near, radius=None, ore=()):
    blocked=world.blocked_cells()|set(ore)|set().union(*(occupied_cells(u.movement) for u in world.units))
    if radius is not None:
        cells=((x,y) for x in range(max(0,near[0]-radius),min(world.map.cols,near[0]+radius+1))
               for y in range(max(0,near[1]-radius),min(world.map.rows,near[1]+radius+1))
               if abs(x-near[0])+abs(y-near[1])<=radius and world.map.contains((x,y)))
    else:
        cells=world.map.tiles if world.map.tiles is not None else ((x,y) for x in range(world.map.cols) for y in range(world.map.rows))
    for cell in sorted(cells,key=lambda c:(abs(c[0]-near[0])+abs(c[1]-near[1]),c)):
        if radius is not None and abs(cell[0]-near[0])+abs(cell[1]-near[1])>radius:
            break
        used=footprint(cell,size)
        if not used&blocked and all(world.map.contains(c) for c in used) and len({world.map.height_at(*c) for c in used})==1:
            yield cell


def seed_side(world, factory, create_unit, specs, owner, near, ore=()):
    p=PROFILES[faction_of(owner)]
    # Start with a real construction yard and power plant; no invented art.
    for key in ('yard','power'):
        identifier=p[key]
        cell=next(free_origins(world,specs[identifier.casefold()].foundation,near,8,ore),None)
        if cell is None: raise ValueError('No starting footprint for '+identifier)
        world.add_building(factory.create(identifier,*cell,owner))
    for key in ('infantry','infantry','tank'):
        identifier=p[key]
        cell=next(free_origins(world,(1,1),near,8,ore),None)
        if cell is None: raise ValueError('No starting cell for '+identifier)
        u=create_unit(identifier,*cell)
        if getattr(u.movement,'footprint',(1,1))!=(1,1):
            cell=next(free_origins(world,u.movement.footprint,near,8,ore),None)
            if cell is None: raise ValueError('No starting vehicle footprint')
            u=create_unit(identifier,*cell)
        u.owner=owner
        world.add_unit(u)


MAX_CONTACTS=256
SUPPORT_DURATION=20.0

def refresh_contacts(previous, visible, observed):
    """Remember only observed hostile structures; clear when their cell is seen empty."""
    contacts=(set(previous)-set(visible)) | set(observed)
    # Deterministic bound for large custom maps.
    return set(sorted(contacts)[:MAX_CONTACTS])


def scout_destination(world, unit, visibility, contacts, blocked):
    """One bounded search: unexplored area or a concealed remembered contact."""
    anchors=anchor_blocked(blocked,world.map.cols,world.map.rows,unit.movement.footprint)
    # A building anchor is normally occupied. Approach a nearby cell instead.
    approaches={(x+dx,y+dy) for x,y in contacts for dx in range(-3,4)
                for dy in range(-3,4) if abs(dx)+abs(dy)<=3}
    return nearest_reachable(unit.movement.cell,world.map.cols,world.map.rows,anchors,
        lambda c:world.map.contains(c) and (c not in visibility.explored
                   or (c in approaches and c not in visibility.visible)),
        can_step=getattr(world.map,'bridge_gate',lambda unit:None)(unit))


class StockAI:
    """Use stock IDs and House economics; no injected credits."""
    def __init__(self,economy,owner,attack_size=5,*,support_owner=None):
        self.economy=economy
        self.world=economy.world
        self.house=economy.house(owner,PROFILES[faction_of(owner)]['country'])
        self.profile=PROFILES[faction_of(owner)]
        self.attack_size=attack_size
        self.support_owner=support_owner
        self.support_remaining=0.0
        self.directive="auto"
        self.directive_cell=None
        self.directive_target=None
        self.directive_launched=False
        self._new_directive=False
        self.elapsed=0
        self.raiding=False
        self.scout_cursor=0
        self.contacts=set()
        self.team_director=None
        registry=getattr(economy,'registry',None)
        if registry is not None:
            cfg=registry.rules.section('ChronoStormAI')
            if cfg.get('teams','').strip():
                try:
                    source=cfg.get('source','').strip()
                    definitions=IniParser.load(source,economy.factory.assets) if source else registry.rules
                    self.team_director=TeamDirector.from_ini(registry.rules,definitions)
                except (ValueError,FileNotFoundError) as exc:
                    print(f'RB09 team AI disabled: {exc}')

    def can_support(self):
        if not self.support_owner:
            return False
        a,b=self.house.name.casefold(),self.support_owner.casefold()
        w=self.world
        return ((a,b) in w.allies or (b,a) in w.allies) and any(
            e.health>0 and e.owner.casefold()==a for e in w.units+w.buildings)

    def request_support(self):
        """Player may request a temporary independent defensive posture."""
        if not self.can_support():
            return False
        self.request_directive("auto")
        self.support_remaining=SUPPORT_DURATION
        return True

    def request_directive(self, mode, cell=None, target=None):
        """Explicit player orders for an independent allied house only."""
        if not self.can_support() or mode not in ("auto","guard","plan","strike"):
            return False
        w=self.world
        if mode in ("guard","plan") and (cell is None or not w.map.contains(cell)):
            return False
        if mode=="strike":
            if (target is None or not any(target is e for e in w.units+w.buildings)
                or target.health<=0 or not hostile(SimpleNamespace(owner=self.house.name),target,w.allies)
                or w.intelligence is not None and not w.intelligence.sees(self.house.name,target)):
                return False
        self.directive=mode
        self.directive_cell=cell if mode in ("guard","plan") else None
        self.directive_target=target if mode=="strike" else None
        self.directive_launched=False
        self.support_remaining=0.0
        self._new_directive=True
        return True

    def _dispatch_directive(self, fighters, enemies, threats):
        """Respond to commands without commandeering the player's or scripted teams' units."""
        w=self.world
        if self._new_directive:
            for u in fighters:
                u.attack_target=None
                u.stop()
            self._new_directive=False
        if self.directive=="auto":
            return False
        if self.directive=="strike":
            if not any(self.directive_target is v for v in enemies):
                # An unseen contact cannot be followed using hidden world state.
                self.request_directive("auto")
                for u in fighters:
                    u.attack_target=None
                    u.stop()
                return True
            targets=[self.directive_target]
        else:
            if self.directive=="plan" and len(fighters)>=self.attack_size:
                self.directive_launched=True
            if self.directive=="plan" and not self.directive_launched:
                targets=threats
            else:
                x,y=self.directive_cell
                targets=[v for v in enemies if abs(v.grid_x-x)+abs(v.grid_y-y)<=7]
        # Local defense is always possible; do not attack unrelated distant contacts.
        candidates=[]
        for u in fighters:
            eligible=[v for v in (threats or targets) if available_weapons(u,v)]
            if eligible:
                target=min(eligible,key=lambda v:distance(u,v))
                if u.attack_target is not target:
                    u.attack_target=target;u.stop();u.chase_retry=0
            else:
                if u.attack_target is not None:
                    u.attack_target=None;u.stop()
                if (self.directive in ("guard","plan") and
                    (self.directive=="guard" or self.directive_launched) and
                    not u.movement.path and u.goal is None and
                    abs(u.grid_x-self.directive_cell[0])+abs(u.grid_y-self.directive_cell[1])>3):
                    candidates.append(u)
        reservations={u.goal for u in w.units if u.goal is not None}
        # Bound pathfinding work and rotate through the participating troops.
        if candidates:
            offset=self.scout_cursor%len(candidates)
            for u in (candidates[offset:]+candidates[:offset])[:2]:
                blocked=w.blocked_cells(u)|w.occupied_by_others(u)
                choices=list(islice((c for c in free_origins(w,u.movement.footprint,self.directive_cell,5,self.economy.ore)
                           if c not in reservations),6))
                cell=choices[(self.scout_cursor//len(candidates))%len(choices)] if choices else None
                if cell is not None and u.move_to(cell,w.map,blocked):
                    reservations.add(cell)
            self.scout_cursor+=min(2,len(candidates))
        return True

    def _support_bases(self):
        if not self.can_support():
            return []
        return [b for b in self.world.buildings if b.health>0 and
                b.owner.casefold()==self.support_owner.casefold()]

    def _send_guards(self,units,bases):
        if not bases:
            return
        w=self.world
        reservations={u.goal for u in w.units if u.goal is not None}
        candidates=[u for u in units if u.attack_target is None and u.capture_target is None and
                    not u.movement.path and u.goal is None and
                    min(distance(u,b) for b in bases)>6]
        for u in candidates[:2]:
            b=min(bases,key=lambda b:distance(u,b))
            near=(b.grid_x,b.grid_y)
            blocked=w.blocked_cells(u)|w.occupied_by_others(u)
            for i,c in enumerate(free_origins(w,u.movement.footprint,near,6,self.economy.ore)):
                if i>=6: break
                if c not in reservations and u.move_to(c,w.map,blocked):
                    reservations.add(c)
                    break

    def update(self,dt):
        if not isfinite(dt) or dt<0: return
        self.support_remaining=max(0.0,self.support_remaining-dt)
        self.elapsed+=dt
        if self.elapsed<1: return
        ticks=int(self.elapsed)
        self.elapsed%=1
        e,w,h,p=self.economy,self.world,self.house,self.profile
        e.sync()
        ids={b.build_spec.id.casefold() for b in h.buildings}
        units=[u for u in w.units if u.owner==h.name and u.health>0]
        ready=h.ready_building()
        if ready and h.buildings:
            near=(h.buildings[0].grid_x,h.buildings[0].grid_y)
            for c in free_origins(w,ready.foundation,near,12,e.ore):
                if e.place(c,h): break
        elif not h.queues['building']:
            keys=('power','barracks','refinery','factory','radar')
            if not h.powered:
                keys=('power',)
            for k in keys:
                if p[k].casefold() not in ids or k=='power' and not h.powered:
                    spec=e.specs.get(p[k].casefold())
                    if spec: h.enqueue(spec)
                    break
        if len(units)<16:
            for k,category in [('infantry','infantry'),('harvester' if e.ore and not any(getattr(u,'kind','')=='HARVESTER' for u in units) else 'tank','vehicle')]:
                spec=e.specs.get(p[k].casefold())
                if spec and not h.queues[category]: h.enqueue(spec)
        managed=self.team_director.update(ticks,w,h) if self.team_director is not None else set()
        fighters=[u for u in units if id(u) not in managed and u.weapons and getattr(u,'kind','')!='HARVESTER' and not getattr(u,'engineer',False)]
        if len(fighters)>=self.attack_size: self.raiding=True
        intel=w.intelligence
        enemies=[v for v in w.units+w.buildings if v.health>0 and hostile(SimpleNamespace(owner=h.name),v,w.allies) and (intel is None or intel.sees(h.name,v))]
        if intel is not None:
            view=intel.for_owner(h.name)
            observed={(b.grid_x,b.grid_y) for b in w.buildings
                      if b in enemies}
            self.contacts=refresh_contacts(self.contacts,view.visible,observed)
        threats=[v for v in enemies if any(distance(v,b)<6 for b in h.buildings)]
        if self.support_owner:
            if not self.can_support() and self.directive!="auto":
                self.directive="auto";self.directive_cell=None;self.directive_target=None
                self.directive_launched=False;self._new_directive=True
            if self._dispatch_directive(fighters,enemies,threats):
                return
        support_bases=self._support_bases()
        partner_threats=[v for v in enemies if any(distance(v,b)<6 for b in support_bases)]
        support_active=self.support_remaining>0 and bool(support_bases)
        scouts=[]
        for u in fighters:
            targets=[v for v in (threats or partner_threats or (enemies if self.raiding and not support_active else [])) if available_weapons(u,v)]
            if targets:
                target=min(targets,key=lambda v:distance(u,v))
                if u.attack_target is not target:
                    u.attack_target=target;u.stop();u.chase_retry=0
            elif self.raiding and not support_active and not u.movement.path and intel:
                scouts.append(u)
        if support_active and not threats and not partner_threats:
            self._send_guards(fighters,support_bases)
        # Schedule at most two exploration searches per AI tick, round robin.
        if scouts:
            offset=self.scout_cursor%len(scouts)
            ordered=scouts[offset:]+scouts[:offset]
            view=intel.for_owner(h.name)
            for u in ordered[:2]:
                blocked=w.blocked_cells(u)|w.occupied_by_others(u)
                goal=scout_destination(w,u,view,self.contacts,blocked)
                if goal is not None: u.move_to(goal,w.map,blocked)
            self.scout_cursor+=min(2,len(scouts))
