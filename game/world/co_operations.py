"""RB19 bounded staff logistics. Authority is tied to exact council-created jobs."""
from math import isfinite
from game.world.stock_scenario import free_origins
from game.world.co_squads import MAX_SQUAD

DOCTRINES=('Balanced','Guard','Advance','Recon')
PLACEMENT_ATTEMPTS=8
PLACEMENT_RADIUS=8


class Operations:
    def __init__(self):
        self.reset()

    def reset(self):
        self.enabled=False
        self.jobs={}
        self.placed=0
        self.reinforced=0
        self.elapsed=0.0

    def revoke(self):
        self.enabled=False
        self.jobs.clear()
        self.elapsed=0.0

    def toggle(self):
        if self.enabled:
            self.revoke()
        else:
            self.enabled=True
        return self.enabled

    def track(self,job):
        if self.enabled:
            self.jobs[id(job)]=job

    def collect(self,controller):
        # Only exact production completions of staff-created jobs; never grab
        # existing, manually queued, allied, selected, captured or noncombat units.
        if not controller.council.enabled: self.revoke()
        events=controller.economy.completed_production
        while events:
            job,unit=events.popleft()
            owned=self.jobs.pop(id(job),None) is job
            if (not self.enabled or not owned or not controller._combat(unit) or
                    unit.selected or not any(u is unit for u in controller.world.units)):
                continue
            candidates=[s for s in controller.squads if s.role=='auto' and
                        len(s.members)<MAX_SQUAD and id(unit) not in controller.delegated]
            if candidates:
                squad=min(candidates,key=lambda s:(len(s.members),s.name))
                if squad.add((unit,)):
                    self.reinforced+=1
                    controller.council.note(f'{squad.name} received new {unit.kind}.')
        live={id(job) for queue in controller.economy.player.queues.values() for job in queue}
        self.jobs={key:job for key,job in self.jobs.items() if key in live}

    def update_placement(self,controller,dt):
        if not self.enabled or not isfinite(dt) or dt<=0: return False
        self.elapsed+=dt
        if self.elapsed<1: return False
        self.elapsed%=1
        return self.place(controller)

    def place(self,controller):
        e=controller.economy
        h=e.player
        queue=h.queues['building']
        if (not self.enabled or not controller.council.enabled or not queue or
                self.jobs.get(id(queue[0])) is not queue[0] or h.ready_building() is None or
                e.placing or e.action_mode or controller.proposal is not None or controller.pending):
            return False
        if not h.buildings:
            return False
        job=queue[0]
        # A deterministic near-base footprint search, with the normal placement
        # checks (ore, obstruction, terrain, adjacency) as final authority.
        base=min(h.buildings,key=lambda b:(b.grid_x,b.grid_y))
        near=(base.grid_x,base.grid_y)
        for i,cell in enumerate(free_origins(controller.world,job.spec.foundation,near,
                                             PLACEMENT_RADIUS,e.ore)):
            if i>=PLACEMENT_ATTEMPTS:
                break
            if e.valid_placement(cell) and e.place(cell):
                self.jobs.pop(id(job),None)
                self.placed+=1
                controller.council.note(f'Placed staff-built {job.spec.id}.')
                return True
        return False

    def summary(self):
        return dict(enabled=self.enabled,tracked=len(self.jobs),
                    placed=self.placed,reinforced=self.reinforced)
