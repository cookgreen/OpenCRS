"""Player-authorized squad roster. Runtime references are never serialized."""
from dataclasses import dataclass, field

SQUAD_NAMES=('Alpha','Bravo','Charlie','Delta')
ROLES=('defense','assault','scout','reserve','auto')
MAX_SQUAD=16


@dataclass
class Squad:
    name: str
    members: dict = field(default_factory=dict)
    role: str = 'defense'

    def add(self, units):
        if len(set(self.members)|{id(u) for u in units})>MAX_SQUAD:
            return False
        self.members.update((id(u),u) for u in units)
        return True

    def remove(self, unit):
        self.members.pop(id(unit),None)
