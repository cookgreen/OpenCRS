import unittest
import test_rb17_co_commander as base
from game.world.co_language import preferred_production


class RolesTests(unittest.TestCase):
    setUp=base.CoCommanderTests.setUp
    tearDown=base.CoCommanderTests.tearDown

    def test_defense_vs_assault_and_reserve(self):
        # A visible contact away from the base is valid for assault only.
        self.enemy.movement.x,self.enemy.movement.y=(11,4)
        self.world.visibility.visible.add((11,4))
        self.assertFalse(self.co._near_base(self.enemy))
        self.co.delegate_selected()
        self.co.update(1)
        self.assertIsNone(self.own.attack_target)
        self.co.set_role('reserve')
        self.co.update(1)
        self.assertIsNone(self.own.attack_target)
        self.co.set_role('assault')
        self.co.update(1)
        self.assertIs(self.own.attack_target,self.enemy)

    def test_scout_uses_concealed_cells_not_hidden_contacts(self):
        self.enemy.health=0
        self.co.set_role('scout')
        self.co.delegate_selected()
        self.co.update(1)
        self.assertIsNotNone(self.own.goal)
        self.assertNotIn(self.own.goal,self.world.visibility.explored)
        self.assertIsNone(self.own.attack_target)

    def test_manual_scout_plan_needs_approval(self):
        self.co.local_plan('scout')
        self.assertEqual(self.co.proposal.id,'scout')
        self.assertIsNone(self.own.goal)
        self.assertTrue(self.co.approve())
        self.assertIsNotNone(self.own.goal)

    def test_specific_production_does_not_substitute(self):
        self.assertEqual(preferred_production('build a tank'),'tank')
        self.co.local_plan('produce a tank')
        self.assertIsNone(self.co.proposal)
        self.co.local_plan('build power plant')
        self.assertEqual(self.co.proposal.id,'queue_power')

    def test_role_change_no_override_and_reset(self):
        self.co.delegate_selected()
        self.own.goal=(6,5)
        self.co.set_role('assault')
        self.co.update(1)
        self.assertEqual(self.own.goal,(6,5))
        self.assertIsNone(self.own.attack_target)
        self.co.reset()
        self.assertTrue(all(s.role=='defense' for s in self.co.squads))

    def test_economy_plan_is_approval_only(self):
        self.co.local_plan('economy')
        self.assertEqual(self.co.proposal.id,'queue_power')
        self.assertEqual(self.economy.player.credits,1500)
        self.assertFalse(self.economy.player.queues['building'])
        self.assertTrue(self.co.approve())
        self.assertEqual(self.economy.player.credits,1200)


if __name__=='__main__':unittest.main()
