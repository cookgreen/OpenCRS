"""Cooperative roster, team sight, independent economy, and support requests."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch
import pygame
import test_rb17_co_commander as base
from game.world.stock_setup import StockSetup,assign_starts,ally_owner,owner_color,setup_identity
from game.world.stock_scenario import StockAI,SUPPORT_DURATION
from game.world.match_session import MatchSession
from game.world.combat import hostile
from game.map_menu import Lobby


class TeamSetupTests(unittest.TestCase):
    def test_ally_uses_separate_slot_and_color(self):
        starts={i:(i*10,0) for i in range(8)}
        setup=StockSetup(opponents=6,ally=True)
        roster=assign_starts(starts,setup)
        self.assertEqual(len(roster),8)
        self.assertEqual(roster[1],(ally_owner(setup),(10,0)))
        self.assertEqual(len({owner_color(o) for o,_ in roster}),8)
        self.assertEqual(len({cell for _,cell in roster}),8)
        with self.assertRaises(ValueError):StockSetup(opponents=7,ally=True)
        with self.assertRaises(ValueError):assign_starts({0:(0,0),1:(20,20)},StockSetup(ally=True))
        with self.assertRaises(ValueError):StockSetup(ally=1)

    def test_preserve_solo_checkpoint_identity(self):
        old=dict(faction='Soviet',spawn=None,opponents=1,credits=10000,difficulty='normal')
        self.assertEqual(setup_identity(StockSetup(**old)),old)
        self.assertEqual(setup_identity(StockSetup(ally=True)),dict(old,ally=True))

    def test_team_elimination_and_scoreboard(self):
        w=NS(units=[NS(owner='Soviet:7',health=100),NS(owner='Allied',health=100)],buildings=[])
        m=MatchSession('Soviet',('Allied',),allied_houses=('Soviet:7',))
        e=NS(houses={})
        self.assertEqual(m.advance(w,1),'playing')
        self.assertEqual([r[0] for r in m.scoreboard(w,e)],['Soviet','Soviet:7','Allied'])
        w.units[1].health=0
        self.assertEqual(m.advance(w,1),'victory')

    def test_lobby_toggle_and_map_capacity(self):
        def entry(name,players):
            return NS(name=name,reference=name,filename=name,theater='TEMPERATE',archive='test',
                      modes=(),max_players=players,width=40,height=40)
        entries=[entry('A small',2),entry('B larger',4)]
        def details(self,entry):
            return None,{i:(i*8,i*8) for i in range(entry.max_players)},'',''
        with patch.object(Lobby,'details',details):
            lobby=Lobby(entries,'ra2')
            self.assertEqual(lobby.options[5],[False])
            lobby.change(1)
            lobby.cycle(5,1)
            self.assertTrue(lobby.launch().setup.ally)
            self.assertEqual(lobby.options[2],[1,2])
            lobby.change(-1)
            self.assertFalse(lobby.launch().setup.ally)


class AllyTests(unittest.TestCase):
    def setUp(self):
        base.CoCommanderTests.setUp(self)
        self.world.allies.add(('soviet','soviet:7'))
        self.world.shared_vision=True
        self.ally_unit=self.economy.create_unit('RIFLE',14,3)
        self.ally_unit.owner='Soviet:7'
        self.world.add_unit(self.ally_unit)
        # The ally owns its own real Building and House in the synthetic test grid.
        b=self.economy.factory.create('YARD',14,0,'Soviet:7')
        b.build_spec=self.economy.specs['nacnst']
        self.world.add_building(b)
        self.ally_base=b
        self.ally=StockAI(self.economy,'Soviet:7',attack_size=5,support_owner='Soviet')
        self.ally.house.credits=1500
        self.co.ally=self.ally
        self.world.intelligence.update(self.world)

    tearDown=base.CoCommanderTests.tearDown

    def test_ally_independent_economy_and_defensive_response(self):
        self.assertFalse(hostile(self.ally_unit,self.own,self.world.allies))
        self.assertFalse(self.world.controllable(self.ally_unit))
        self.assertTrue(self.world.intelligence.sees('Soviet:7',self.enemy))
        self.ally.update(1)
        self.assertIs(self.ally_unit.attack_target,self.enemy)
        self.assertEqual(self.economy.player.credits,1500)
        self.assertEqual(self.ally.house.credits,1200)
        self.assertEqual(self.ally.house.queues['building'][0].spec.id,'NAPOWR')
        self.assertIsNone(self.own.attack_target)

    def test_ally_own_base_threat_has_priority(self):
        self.hidden.movement.x,self.hidden.movement.y=(12,3)
        self.world.intelligence.update(self.world)
        self.ally.update(1)
        self.assertIs(self.ally_unit.attack_target,self.hidden)

    def test_shared_vision_never_reuses_old_ally_mask(self):
        self.hidden.movement.x,self.hidden.movement.y=(15,5)
        self.world.intelligence.update(self.world)
        self.assertTrue(self.world.visibility.sees(self.hidden))
        self.ally_unit.health=0;self.ally_base.health=0
        self.world.intelligence.update(self.world)
        self.assertFalse(self.world.visibility.sees(self.hidden))
        self.assertIn((15,5),self.world.visibility.explored)

    def test_ally_support_request_is_approved_and_expires(self):
        self.co.local_plan('ally support')
        self.assertEqual(self.co.proposal.id,'ally_support')
        self.assertEqual(self.ally.support_remaining,0)
        self.assertTrue(self.co.approve())
        self.assertEqual(self.ally.support_remaining,SUPPORT_DURATION)
        self.ally.update(SUPPORT_DURATION)
        self.assertEqual(self.ally.support_remaining,0)

    def test_ally_can_move_idle_guard_to_player(self):
        for u in self.world.units:
            if u.owner=='Allied': u.health=0
        self.world.buildings[1].health=0
        self.world.intelligence.update(self.world)
        self.assertTrue(self.ally.request_support())
        self.ally.update(1)
        self.assertIsNotNone(self.ally_unit.goal)
        self.assertIsNone(self.ally_unit.attack_target)
        self.assertGreater(self.ally.support_remaining,0)

    def test_ally_contact_not_enemy_or_delegated(self):
        self.ally_unit.selected=True
        self.own.selected=False
        self.co.local_plan()
        self.assertNotIn(self.ally_unit,self.co._contacts())
        self.assertFalse(self.co.delegate_selected())

    def test_ally_eliminated_rejects_stale_approval(self):
        self.co.local_plan('盟友支援')
        self.assertEqual(self.co.proposal.id,'ally_support')
        self.ally_unit.health=0;self.ally_base.health=0
        self.assertFalse(self.co.approve())
        self.assertEqual(self.ally.support_remaining,0)


if __name__=='__main__':unittest.main()
