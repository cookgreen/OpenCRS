"""RB18 staff integration: real RB17 world, authorized missions and economy."""
import json
import unittest
from dataclasses import replace
from unittest.mock import Mock
import pygame

import test_rb17_co_commander as base
from game.world.co_council import (StaffCouncil, StaffFacts, SquadReport, ProductionQuote,
                                   BUDGET_GRANT, CREDIT_RESERVE, MAX_LOG, COUNCIL_INTERVAL)
from game.ui.co_commander_panel import CoCommanderPanel
from game.world.production import ProductionPolicy


def facts(**changes):
    default=StaffFacts(2500,0,True,10,0,0,True,0,'Recon',0,False,
                       (ProductionQuote('queue_power',300,'building'),
                        ProductionQuote('queue_tank',900,'vehicle'),
                        ProductionQuote('queue_infantry',100,'infantry')),
                       (SquadReport('Alpha','auto',4,4,True,True),
                        SquadReport('Bravo','auto',2,2,True,True),
                        SquadReport('Charlie','auto',3,3,False,False),
                        SquadReport('Delta','reserve',6,6,True,True)))
    return replace(default,**changes)


class StaffPolicyTests(unittest.TestCase):
    def test_four_officers_and_conflict_arbitration(self):
        council=StaffCouncil()
        decision=council.evaluate(facts(threats=2,hostiles=4,powered=False,
                                       phase='Economy',ally_available=True))
        self.assertEqual([r.officer for r in decision.reports],
                         ['Economy','Intelligence','Tactics','Strategy'])
        self.assertEqual(decision.objective,'Protect base')
        self.assertEqual(dict(decision.assignments),{'Alpha':'defense','Bravo':'defense','Charlie':'reserve'})
        self.assertEqual(decision.reports[0].options,('queue_power',))
        self.assertTrue(decision.ally_advice)
        self.assertIsNone(decision.production)
        self.assertIsNone(council.decision) # pure preview

    def test_pressure_recon_and_fixed_roles(self):
        c=StaffCouncil()
        d=c.evaluate(facts(hostiles=2,phase='Pressure'))
        self.assertEqual(dict(d.assignments),{'Alpha':'defense','Bravo':'assault','Charlie':'scout'})
        self.assertNotIn('Delta',dict(d.assignments))
        d=c.evaluate(facts(phase='Economy',powered=False))
        self.assertEqual(set(dict(d.assignments).values()),{'defense'})
        d=c.evaluate(facts(phase='Reinforce',hostiles=2))
        self.assertEqual(set(dict(d.assignments).values()),{'defense'})
        d=c.evaluate(facts(phase='Recon',can_scout=False,hostiles=0))
        self.assertNotIn('assault',dict(d.assignments).values())
        self.assertNotIn('scout',dict(d.assignments).values())

    def test_budget_and_outstanding_commitments(self):
        c=StaffCouncil()
        self.assertFalse(c.toggle_budget())
        self.assertTrue(c.toggle())
        self.assertTrue(c.toggle_budget())
        self.assertEqual(c.budget,BUDGET_GRANT)
        self.assertEqual(c.evaluate(facts(powered=False)).production,'queue_power')
        self.assertIsNone(c.evaluate(facts(powered=False,credits=1000,committed=201)).production)
        self.assertTrue(c.debit(300))
        self.assertFalse(c.debit(701))
        self.assertEqual(c.budget,700)
        c.toggle_budget()
        self.assertEqual(c.budget,0)
        self.assertIsNone(c.evaluate(facts()).production)
        c.toggle();self.assertFalse(c.enabled)

    def test_cadence_journal_and_reset(self):
        c=StaffCouncil();self.assertFalse(c.due(100))
        c.toggle();self.assertFalse(c.due(0));self.assertTrue(c.due(.1))
        self.assertFalse(c.due(COUNCIL_INTERVAL-.2))
        self.assertTrue(c.due(.2))
        self.assertFalse(c.due(float('nan')))
        for _ in range(MAX_LOG+20):c.decide(facts())
        self.assertEqual(len(c.journal),MAX_LOG)
        self.assertEqual(c.cycles,MAX_LOG+20)
        c.reset()
        self.assertEqual(c.summary()['cycles'],0)
        self.assertFalse(c.journal)
        self.assertFalse(c.enabled)


class StaffIntegrationTests(unittest.TestCase):
    setUp=base.CoCommanderTests.setUp
    tearDown=base.CoCommanderTests.tearDown

    def test_auto_idle_until_enabled_then_defends(self):
        self.co.set_role('auto');self.co.delegate_selected()
        self.co.update(1)
        self.assertIsNone(self.own.attack_target)
        self.co.toggle_council()
        self.co.update(1)
        self.assertEqual(self.co.council.role(self.co.squad),'defense')
        self.assertIs(self.own.attack_target,self.enemy)
        self.assertIsNone(self.unselected.attack_target)

    def test_auto_never_overrides_busy_or_selected_and_reserve(self):
        self.co.set_role('auto');self.co.delegate_selected()
        self.own.goal=(6,5)
        self.co.toggle_council();self.co.update(1)
        self.assertEqual(self.own.goal,(6,5))
        self.assertIsNone(self.own.attack_target)
        self.own.goal=None;self.own.selected=True
        self.co.update(5)
        self.assertFalse(self.co.delegated)
        self.assertIsNone(self.own.attack_target)
        self.co.set_role('reserve');self.co.delegate_selected()
        self.co.update(5)
        self.assertEqual(self.co.council.role(self.co.squad),'reserve')
        self.assertIsNone(self.own.attack_target)

    def test_no_model_calls_or_spending_without_budget(self):
        self.co.requester=Mock(side_effect=AssertionError('Unexpected model call'))
        self.co.toggle_council()
        self.co.update(1)
        self.assertEqual(self.co.council.cycles,1)
        self.assertEqual(self.economy.player.credits,1500)
        self.assertFalse(self.economy.player.queues['building'])
        self.assertEqual(len(self.co.council.summary()['officers']),4)
        self.co.update(10)
        self.co.requester.assert_not_called()
        self.assertEqual(self.co.council.cycles,2) # no backlog burst

    def test_roster_changes_do_not_accelerate_purchases(self):
        self.co.toggle_council();self.co.toggle_council_budget()
        self.co.update(1)
        self.economy.cancel('building')
        for _ in range(4):
            self.co.cycle_role()
            self.co.update(.1)
        self.assertFalse(self.economy.player.queues['building'])
        self.assertEqual(self.co.council.cycles,1)
        self.assertEqual(self.co.council.spent,300)

    def test_authorized_queue_gross_budget_and_no_duplicate(self):
        self.co.toggle_council();self.co.toggle_council_budget()
        self.co.update(1)
        self.assertEqual(self.co.council.spent,300)
        self.assertEqual(self.co.council.budget,700)
        self.assertEqual(self.economy.player.credits,1200)
        self.assertEqual(len(self.economy.player.queues['building']),1)
        self.co.update(5)
        self.assertEqual(self.co.council.spent,300)
        self.economy.cancel('building')
        self.assertEqual(self.economy.player.credits,1500)
        self.assertEqual(self.co.council.budget,700) # no refund for authority
        self.co.update(5)
        self.assertEqual(self.co.council.spent,600)
        self.assertEqual(self.co.council.budget,400)

    def test_pending_player_plan_and_placing_precede_autonomy(self):
        self.co.toggle_council();self.co.toggle_council_budget()
        self.co.local_plan('produce power plant')
        self.assertIsNotNone(self.co.proposal)
        self.co.update(1)
        self.assertFalse(self.economy.player.queues['building'])
        self.assertEqual(self.co.council.budget,1000)
        self.co.battle_report()
        self.economy.placing=True
        self.co.update(5)
        self.assertFalse(self.economy.player.queues['building'])
        self.economy.placing=False
        self.co.update(5)
        self.assertTrue(self.economy.player.queues['building'])

    def test_quote_revalidated_and_reserve_enforced(self):
        self.co.toggle_council();self.co.toggle_council_budget()
        option=self.co._production()[0]
        self.economy.player.credits=CREDIT_RESERVE+option.cost-1
        self.assertFalse(self.co._council_produce(option))
        self.economy.player.credits=1500
        self.assertFalse(self.co._council_produce(replace(option,cost=option.cost-1)))
        self.assertEqual(self.co.council.budget,1000)
        self.assertFalse(self.economy.player.queues['building'])

    def test_staged_commitment_reserve(self):
        # Stock production jobs commit the entire quote but pay progressively.
        self.economy.player.production_policy=ProductionPolicy()
        self.co.toggle_council();self.co.toggle_council_budget()
        self.co.update(1)
        job=self.economy.player.queues['building'][0]
        self.assertEqual(job.price,300)
        self.assertEqual(job.paid,0)
        self.assertEqual(self.co._unpaid_commitments(),300)
        self.assertEqual(self.co.council.spent,300)
        self.assertEqual(self.economy.player.credits,1500)

    def test_officer_preview_no_permission_and_hidden_data_excluded(self):
        self.co.local_plan('参谋部汇报')
        self.assertTrue(self.co.source.startswith('STAFF REPORT:'))
        self.assertFalse(self.co.council.enabled)
        self.assertFalse(self.co.proposal)
        self.assertEqual(self.co.council.budget,0)
        self.co.toggle_council();self.co.update(1)
        self.co.local_plan()
        summary=json.dumps(self.co.briefing.summary)
        self.assertNotIn('HIDDEN_DO_NOT_SEND',summary)
        self.assertNotIn('Allied',summary)
        self.assertIn('council',summary)

    def test_revoke_all_reset_restore_never_restore_permission(self):
        self.co.set_role('auto');self.co.delegate_selected()
        self.co.toggle_council();self.co.toggle_council_budget()
        self.co.update(1)
        saved=self.co.memory_snapshot()
        self.co.release_all()
        self.assertFalse(self.co.council.enabled)
        self.assertEqual(self.co.council.budget,0)
        self.assertFalse(self.co.delegated)
        self.co.reset();self.co.restore_memory(saved)
        self.assertEqual(self.co.memory_snapshot(),saved)
        self.assertEqual(self.co.council.summary()['committed'],0)
        self.assertFalse(self.co.council.enabled)

    def test_staff_panel_click_budget_revoke_and_render(self):
        panel=CoCommanderPanel();panel.open=True
        viewport=pygame.Rect(0,0,850,700)
        def click(action):
            _,buttons=panel.layout(viewport)
            pos=buttons[action].center
            consumed,a=panel.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos),viewport)
            self.assertTrue(consumed);self.assertIsNone(a)
            consumed,a=panel.event(pygame.event.Event(pygame.MOUSEBUTTONUP,button=1,pos=pos),viewport)
            self.assertTrue(consumed)
            panel.perform_action(a,self.co)
        click('staff')
        self.assertTrue(panel.staff_view)
        click('council_budget') # disabled before council
        self.assertEqual(self.co.council.budget,0)
        click('council_toggle');click('council_budget')
        self.assertEqual(self.co.council.budget,1000)
        self.co.update(1)
        surface=pygame.Surface(viewport.size);panel.draw(surface,viewport,self.co)
        self.assertEqual(panel.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_F10),viewport),(True,None))
        click('staff_back')
        self.assertFalse(panel.staff_view)
        _,action=panel.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_F12),viewport)
        panel.perform_action(action,self.co)
        self.assertFalse(self.co.council.enabled)
        self.assertEqual(self.co.council.budget,0)


if __name__=='__main__': unittest.main()
