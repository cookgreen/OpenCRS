import json
import unittest
import test_rb17_co_commander as base
from game.world.co_strategy import StrategyMemory, MAX_HISTORY, MAX_REMEMBERED, CONTACT_TTL


def statistics(credits=2000,units=8,threats=0,hostiles=0):
    return dict(credits=credits,power_output=100,power_drain=50,own_units=units,
                own_buildings=3,visible_hostiles=hostiles,visible_base_threats=threats)


class MemoryTests(unittest.TestCase):
    def test_bounded_history_and_observed_contacts(self):
        m=StrategyMemory()
        for i in range(MAX_HISTORY+10):
            m.advance(5)
            m.record(statistics(credits=i),set(),{(n,0) for n in range(MAX_REMEMBERED+10)})
        self.assertEqual(len(m.samples),MAX_HISTORY)
        self.assertEqual(len(m.contacts),MAX_REMEMBERED)
        m.advance(CONTACT_TTL+1)
        m.record(statistics(),set(),set())
        self.assertFalse(m.contacts)

    def test_clear_only_seen_empty_and_roundtrip(self):
        m=StrategyMemory()
        m.record(statistics(),set(),{(1,1),(2,2)})
        m.advance(5);m.record(statistics(),{(1,1)},set())
        self.assertEqual(set(m.contacts),{(2,2)})
        restored=StrategyMemory.restore(json.loads(json.dumps(m.snapshot())),lambda c: c[0]<10)
        self.assertEqual(restored.snapshot(),m.snapshot())

    def test_corrupt_and_overlarge_rejected(self):
        m=StrategyMemory();m.record(statistics(),set(),{(2,2)})
        data=m.snapshot()
        for key,bad in [('version',True),('elapsed',float('nan')),
                        ('contacts',[[999,2,0]]),('samples',data['samples']*(MAX_HISTORY+1))]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                StrategyMemory.restore(dict(data,**{key:bad}),lambda c: c[0]<10)

    def test_strategy_priority_and_trends(self):
        m=StrategyMemory()
        m.record(statistics(credits=2000,units=10),set(),set())
        current=statistics(credits=300,units=4,threats=1)
        self.assertEqual(m.outlook(current)['phase'],'Defend')
        current['visible_base_threats']=0
        outlook=m.outlook(current)
        self.assertEqual(outlook['phase'],'Economy')
        self.assertEqual(outlook['credits_change'],-1700)
        self.assertEqual(outlook['unit_change'],-6)


class StrategyIntegration(unittest.TestCase):
    setUp=base.CoCommanderTests.setUp
    tearDown=base.CoCommanderTests.tearDown

    def test_strategy_plan_and_report_do_not_auto_execute(self):
        self.co.update(5)
        self.co.local_plan('strategy')
        self.assertEqual(self.co.proposal.action,'engage')
        self.assertEqual(self.co.source,'Strategy: Defend')
        self.assertIsNone(self.own.attack_target)

    def test_memory_in_briefing_and_reauthorization_after_restore(self):
        self.co.update(1)
        self.co.update(5)
        self.co.local_plan()
        strategy=self.co.briefing.summary['strategy']
        self.assertEqual(strategy['history_samples'],2)
        self.assertNotIn('contacts',strategy)
        self.co.delegate_selected()
        saved=self.co.memory_snapshot()
        self.co.reset()
        self.co.restore_memory(saved)
        self.assertFalse(self.co.delegated)
        self.assertIsNone(self.co.proposal)
        self.assertEqual(self.co.memory_snapshot(),saved)


if __name__=='__main__':unittest.main()
