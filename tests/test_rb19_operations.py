"""RB19 logistics provenance, doctrine/budget controls and real lab smoke."""
import contextlib
import io
import tempfile
import unittest
from dataclasses import replace
import pygame

from game.skirmish_demo import create_match
from game.world.skirmish_state import MatchSettings
from game.world.co_commander import CoCommander
from game.world.co_council import StaffCouncil, BUDGET_LEVELS
from game.ui.co_commander_panel import CoCommanderPanel
from test_rb18_staff import facts


class OperationPolicyTests(unittest.TestCase):
    def test_doctrine_respects_danger_and_logistics(self):
        c=StaffCouncil()
        c.cycle_doctrine()
        self.assertEqual(c.evaluate(facts(hostiles=3,phase='Pressure')).objective,'Hold position')
        c.cycle_doctrine()
        self.assertEqual(c.evaluate(facts(hostiles=3,phase='Reinforce')).objective,'Visible pressure')
        self.assertEqual(c.evaluate(facts(hostiles=3,threats=2)).objective,'Protect base')
        self.assertEqual(c.evaluate(facts(hostiles=3,powered=False)).objective,'Protect logistics')
        c.cycle_doctrine()
        d=c.evaluate(facts(hostiles=3,can_scout=True,phase='Pressure'))
        self.assertEqual(d.objective,'Gather intelligence')
        self.assertIn('scout',dict(d.assignments).values())

    def test_budget_level_choice_does_not_grant_or_expand(self):
        c=StaffCouncil()
        self.assertEqual(c.budget_limit,BUDGET_LEVELS[0])
        c.cycle_budget_limit();self.assertEqual(c.budget_limit,3000)
        self.assertEqual(c.budget,0)
        c.toggle();c.toggle_budget()
        self.assertEqual(c.budget,3000)
        self.assertFalse(c.cycle_budget_limit())
        self.assertEqual(c.budget,3000)
        c.toggle_budget();c.cycle_budget_limit()
        self.assertEqual(c.budget_limit,5000)
        c.reset();self.assertEqual(c.budget_limit,1000)


class LogisticsTests(unittest.TestCase):
    def setUp(self):
        pygame.init();pygame.display.set_mode((850,700))
        self.w,self.e=create_match(MatchSettings(5000,5,400,True))
        self.co=CoCommander(self.e)
        self.addCleanup(self.co.close)

    def tearDown(self):pygame.quit()

    def enable(self):
        self.co.toggle_council()
        self.co.toggle_operations()
        self.co.toggle_council_budget()

    def infrastructure(self):
        for identifier,cell in [('POWER',(5,5)),('BARRACKS',(7,5))]:
            self.w.add_building(self.e.factory.create(identifier,*cell,'Player'))
        self.e.sync()

    def test_place_exact_staff_owned_job(self):
        self.assertFalse(self.co.toggle_operations())
        self.enable()
        self.co.update(1)
        q=self.e.player.queues['building']
        self.assertEqual(q[0].spec.id,'POWER')
        self.assertIs(self.co.operations.jobs[id(q[0])],q[0])
        self.e.update(3.2)
        self.co.update(5)
        self.assertEqual(self.co.operations.placed,1)
        self.assertTrue(any(b.owner=='Player' and b.build_spec.id=='POWER' for b in self.w.buildings))

    def test_manually_queued_building_and_revoked_job_stay_manual(self):
        self.assertTrue(self.e.enqueue('POWER'))
        self.enable()
        self.e.update(3.2);self.co.update(1)
        self.assertFalse(self.co.operations.placed)
        self.assertIsNotNone(self.e.player.ready_building())
        self.e.cancel('building')
        self.co.update(5)
        self.assertTrue(self.co.operations.jobs)
        self.co.toggle_operations()
        self.e.update(3.2);self.co.update(5)
        self.assertFalse(self.co.operations.placed)
        self.assertIsNotNone(self.e.player.ready_building())

    def test_player_placement_precedes_logistics(self):
        self.enable();self.co.update(1)
        self.e.update(3.2);self.e.placing=True
        self.co.update(5)
        self.assertEqual(self.co.operations.placed,0)
        self.e.placing=False;self.co.update(5)
        self.assertEqual(self.co.operations.placed,1)

    def test_only_staff_produced_combat_units_join_auto(self):
        self.infrastructure();self.enable();self.co.set_role('auto')
        option=next(o for o in self.co._production() if o.id=='queue_infantry')
        self.assertTrue(self.co._council_produce(option))
        self.e.update(2.2);self.co.operations.collect(self.co)
        self.assertEqual(self.co.operations.reinforced,1)
        new=next(iter(self.co.delegated.values()))
        self.assertEqual(new.kind,'RIFLE')
        self.assertTrue(self.e.enqueue('RIFLE'))
        self.e.update(2.2);self.co.operations.collect(self.co)
        self.assertEqual(self.co.operations.reinforced,1)
        self.assertEqual(len(self.co.delegated),1)

    def test_parallel_production_lanes_respect_budget(self):
        self.infrastructure()
        self.enable()
        self.co.update(1)
        self.assertTrue(self.e.player.queues['building'])
        self.assertTrue(self.e.player.queues['infantry'])
        self.assertEqual(len(self.e.player.queues['building']),1)
        self.assertEqual(len(self.e.player.queues['infantry']),1)
        self.assertEqual(self.co.council.spent,700)
        self.assertEqual(self.co.council.budget,300)

    def test_manual_selection_at_completion_not_recruited(self):
        self.infrastructure();self.enable();self.co.set_role('auto')
        option=next(o for o in self.co._production() if o.id=='queue_infantry')
        self.co._council_produce(option);self.e.update(2.2)
        job,unit=self.e.completed_production[0]
        unit.selected=True
        self.co.operations.collect(self.co)
        self.assertFalse(self.co.delegated)
        self.assertEqual(self.co.operations.reinforced,0)

    def test_reset_revoke_and_staff_ui(self):
        p=CoCommanderPanel();p.open=True
        p.perform_action('staff',self.co)
        p.perform_action('council_toggle',self.co)
        p.perform_action('budget_size',self.co)
        p.perform_action('council_budget',self.co)
        self.assertEqual(self.co.council.budget,3000)
        p.perform_action('council_ops',self.co)
        self.assertTrue(self.co.operations.enabled)
        p.perform_action('council_doctrine',self.co)
        surface=pygame.Surface((850,700));p.draw(surface,surface.get_rect(),self.co)
        self.co.reset()
        self.assertFalse(self.co.operations.enabled)
        self.assertFalse(self.co.operations.jobs)
        self.assertEqual(self.co.council.doctrine,'Balanced')
        self.assertEqual(self.co.council.budget_limit,1000)

    def test_actual_four_house_lab(self):
        from tools.rb19_battle_lab import run
        with tempfile.TemporaryDirectory() as out,contextlib.redirect_stdout(io.StringIO()):
            r=run(2,out,1,False,3000)
        self.assertEqual(len(r['final']['houses']),4)
        self.assertEqual(r['grant_size'],3000)
        self.assertGreater(r['final']['staff']['cycles'],0)
        self.assertEqual(r['mock_llm_calls'],0)


if __name__=='__main__':unittest.main()
