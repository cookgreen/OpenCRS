"""RB17.4 bounded player-intelligence history and advisory strategy director."""
from collections import deque
from math import isfinite

INTERVAL=5.0
MAX_HISTORY=120
MAX_REMEMBERED=64
CONTACT_TTL=180.0
FIELDS=('credits','power_output','power_drain','own_units','own_buildings',
        'visible_hostiles','visible_base_threats')


def _real(value, high=1e12):
    if type(value) not in (float,int) or not isfinite(value) or not 0<=value<=high:
        raise ValueError('Invalid co-commander memory number')
    return float(value)


def _count(value):
    if type(value) is not int or not 0<=value<=10**12:
        raise ValueError('Invalid co-commander memory count')
    return value


class StrategyMemory:
    def __init__(self):
        self.elapsed=0.0
        self.next_sample=0.0
        self.samples=deque(maxlen=MAX_HISTORY)
        self.contacts={}

    def advance(self,dt):
        if type(dt) in (float,int) and isfinite(dt) and dt>=0:
            self.elapsed+=dt
        return self.elapsed>=self.next_sample

    def record(self,summary,visible_cells,observed_structure_cells):
        """Observed cells only; remove a remembered anchor when seen empty."""
        row={key:_count(int(summary[key])) for key in FIELDS}
        row['time']=self.elapsed
        self.samples.append(row)
        observed=set(observed_structure_cells)
        self.contacts={c:t for c,t in self.contacts.items()
                       if c not in visible_cells and self.elapsed-t<=CONTACT_TTL}
        self.contacts.update((c,self.elapsed) for c in observed)
        # Keep newest observations; deterministic tie breaking.
        self.contacts=dict(sorted(self.contacts.items(),key=lambda item:(-item[1],item[0]))[:MAX_REMEMBERED])
        self.next_sample=self.elapsed+INTERVAL

    def outlook(self,current,*,can_scout=False):
        former=self.samples[0] if self.samples else current
        # Trends report observed changes, not inferred hidden enemy forces.
        delta=int(current['credits']-former['credits'])
        losses=int(current['own_units']-former['own_units'])
        if current['visible_base_threats']:
            phase,intent,reason='Defend','defend','Visible hostile contacts threaten the base.'
        elif current['power_drain']>current['power_output'] or current['credits']<500:
            phase,intent,reason='Economy','economy','Preserve capacity and address power or credit shortage.'
        elif current['own_units']<5 or losses<=-3:
            phase,intent,reason='Reinforce','produce','Current force size or recorded unit decline suggests reinforcement.'
        elif current['visible_hostiles']:
            phase,intent,reason='Pressure','attack','Consider engaging visible compatible contacts.'
        elif can_scout:
            phase,intent,reason='Recon','scout','Gather information in concealed areas.'
        else:
            phase,intent,reason='Develop','produce','Develop available production capacity.'
        roadmap={
            'Defend':['Intercept visible base threats','Restore economic capacity','Reassess visible pressure'],
            'Economy':['Restore power and income','Reinforce combat units','Reassess contacts'],
            'Reinforce':['Build available combat units','Scout concealed terrain','Reassess pressure'],
            'Pressure':['Engage visible compatible contacts','Preserve reinforcements','Reassess supply and threats'],
            'Recon':['Explore reachable concealed cells','Review remembered observations','Decide defense or development'],
            'Develop':['Complete available infrastructure','Build combat reserves','Reassess visible threats'],
        }[phase]
        return dict(phase=phase,intent=intent,reason=reason,roadmap=roadmap,credits_change=delta,
                    unit_change=losses,history_samples=len(self.samples),
                    remembered_structures=len(self.contacts),
                    history_span_seconds=round(self.elapsed-former.get('time',self.elapsed),1))

    def snapshot(self):
        return dict(version=1,elapsed=self.elapsed,
                    samples=[dict(row) for row in self.samples],contacts=[[x,y,t] for (x,y),t in sorted(self.contacts.items())])

    @classmethod
    def restore(cls,data,contains):
        if not isinstance(data,dict) or set(data)!={'version','elapsed','samples','contacts'} or type(data['version']) is not int or data['version']!=1:
            raise ValueError('Invalid co-commander memory version')
        obj=cls();obj.elapsed=_real(data['elapsed'])
        samples,contacts=data['samples'],data['contacts']
        if not isinstance(samples,list) or len(samples)>MAX_HISTORY or not isinstance(contacts,list) or len(contacts)>MAX_REMEMBERED:
            raise ValueError('Co-commander memory exceeds bounds')
        last=-1.0
        for row in samples:
            if not isinstance(row,dict) or set(row)!=set(FIELDS)|{'time'}:
                raise ValueError('Invalid co-commander memory row')
            time=_real(row['time'],obj.elapsed)
            if time<=last:
                raise ValueError('Unordered co-commander memory')
            obj.samples.append(dict(time=time,**{k:_count(row[k]) for k in FIELDS}))
            last=time
        for row in contacts:
            if not isinstance(row,(list,tuple)) or len(row)!=3:
                raise ValueError('Invalid remembered structure')
            x,y,t=row
            if type(x) is not int or type(y) is not int or not contains((x,y)) or (x,y) in obj.contacts:
                raise ValueError('Invalid remembered cell')
            obj.contacts[x,y]=_real(t,obj.elapsed)
        obj.next_sample=(last+INTERVAL) if obj.samples else 0
        return obj
