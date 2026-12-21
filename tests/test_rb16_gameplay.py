import unittest
from types import SimpleNamespace as NS
from game.world.stock_scenario import refresh_contacts,scout_destination,MAX_CONTACTS
from game.world.world import World
from game.world.map import IsometricMap

class ContactTests(unittest.TestCase):
    def test_remember_only_observed_and_clear_seen_empty(self):
        self.assertEqual(refresh_contacts({(4,4),(5,5)}, {(4,4)}, {(7,7)}), {(5,5),(7,7)})
        self.assertEqual(refresh_contacts(set(),set(),set()),set())
        self.assertEqual(len(refresh_contacts(set(),set(),{(i,0) for i in range(500)})),MAX_CONTACTS)

    def test_reacquire_in_fully_explored_map(self):
        m=IsometricMap(16,16,None)
        w=NS(map=m)
        u=NS(movement=NS(cell=(1,1),footprint=(1,1)),kind='INFANTRY')
        # Disable bridge gate for synthetic grid.
        m.bridge_gate=lambda u:None
        explored={(x,y) for x in range(16) for y in range(16)}
        vis=NS(explored=explored,visible={(1,1),(1,2),(2,1)})
        self.assertIsNone(scout_destination(w,u,vis,set(),set()))
        goal=scout_destination(w,u,vis,{(12,12)},{(12,12)})
        self.assertIsNotNone(goal)
        self.assertLessEqual(abs(goal[0]-12)+abs(goal[1]-12),3)
        self.assertIsNone(scout_destination(w,u,vis,{(12,12)},{(2,y) for y in range(16)}))

    def test_capture_validity(self):
        w=NS(buildings=[],allies={('player','friend')})
        u=NS(owner='Player',engineer=True)
        b=NS(owner='Neutral',health=100,capturable=True,is_constructing=False)
        w.buildings.append(b)
        self.assertTrue(World.valid_capture_target(w,u,b))
        b.owner='Friend';self.assertFalse(World.valid_capture_target(w,u,b))
        b.owner='Enemy';self.assertTrue(World.valid_capture_target(w,u,b))
        b.is_constructing=True;self.assertFalse(World.valid_capture_target(w,u,b))

if __name__=='__main__':unittest.main()
