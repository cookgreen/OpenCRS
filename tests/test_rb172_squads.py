import unittest
import pygame
import test_rb17_co_commander as base
from game.world.co_squads import MAX_SQUAD
from game.ui.co_commander_panel import CoCommanderPanel


class SquadTests(unittest.TestCase):
    setUp=base.CoCommanderTests.setUp
    tearDown=base.CoCommanderTests.tearDown

    def test_independent_roster_and_release(self):
        self.assertTrue(self.co.delegate_selected())
        self.co.select_squad(1)
        self.unselected.selected=True
        self.assertTrue(self.co.delegate_selected())
        self.assertEqual([len(s.members) for s in self.co.squads],[1,1,0,0])
        self.co.release_squad()
        self.assertIn(id(self.own),self.co.delegated)
        self.assertNotIn(id(self.unselected),self.co.delegated)

    def test_reassignment_no_duplicate_permission(self):
        self.co.delegate_selected()
        self.own.selected=True
        self.co.select_squad(3)
        self.co.delegate_selected()
        self.assertEqual([len(s.members) for s in self.co.squads],[0,0,0,1])
        self.assertEqual(len(self.co.delegated),1)

    def test_per_squad_limit_and_multi_squad_capacity(self):
        for i in range(MAX_SQUAD-1):
            u=self.economy.create_unit('RIFLE',4,4)
            u.owner='Soviet';u.selected=True;self.world.add_unit(u)
        self.assertTrue(self.co.delegate_selected())
        self.unselected.selected=True
        self.assertFalse(self.co.delegate_selected())
        self.co.select_squad(1)
        self.assertTrue(self.co.delegate_selected())
        self.assertEqual(len(self.co.delegated),MAX_SQUAD+1)

    def test_dead_member_pruned_and_reset(self):
        self.co.delegate_selected()
        self.own.health=0
        self.co.update(1)
        self.assertFalse(self.co.delegated)
        self.co.select_squad(2)
        self.co.reset()
        self.assertEqual(self.co.active_squad,0)

    def test_panel_squad_selector(self):
        panel=CoCommanderPanel();panel.open=True
        viewport=pygame.Rect(0,0,850,700)
        pos=panel.layout(viewport)[1]['squad_2'].center
        for t in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP):
            consumed,action=panel.event(pygame.event.Event(t,button=1,pos=pos),viewport)
            self.assertTrue(consumed);panel.perform_action(action,self.co)
        self.assertEqual(self.co.active_squad,2)


if __name__=='__main__':unittest.main()
