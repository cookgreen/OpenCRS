import unittest
from threading import Event
import pygame
import test_rb17_co_commander as base
from game.world.co_language import recognize,clean_request,MAX_REQUEST
from game.ui.co_commander_panel import CoCommanderPanel


class LanguageTests(unittest.TestCase):
    setUp=base.CoCommanderTests.setUp
    tearDown=base.CoCommanderTests.tearDown
    finish_request=base.CoCommanderTests.finish_request

    def test_offline_bilingual_intents(self):
        for text,intent in [('defend our base','defend'),('保护基地','defend'),
                            ('汇报战况','report'),('train infantry','produce'),
                            ('发展经济','economy'),('attack then defend','unknown'),
                            ('do not attack','unknown'),('不要进攻','unknown')]:
            self.assertEqual(recognize(text),intent)
        self.assertEqual(len(clean_request('a'*1000)),MAX_REQUEST)

    def test_local_request_filters_and_requires_approval(self):
        self.co.local_plan('hold position')
        self.assertEqual(self.co.proposal.action,'hold')
        self.assertIsNone(self.own.attack_target)
        self.assertTrue(self.co.approve())
        self.co.local_plan('attack and defend')
        self.assertIsNone(self.co.proposal)

    def test_report_is_read_only_and_clears_plan(self):
        self.co.local_plan()
        self.co.local_plan('report')
        self.assertEqual(self.co.source,'BATTLE REPORT')
        self.assertIn('Credits 1500',self.co.reason)
        self.assertIsNone(self.co.proposal)
        self.assertFalse(self.co.approve())

    def test_request_sent_only_to_explicit_online_request(self):
        observed=[]
        done=Event()
        def provider(summary):
            observed.append(summary)
            done.set()
            return {'choice':'hold','reason':'Wait.'}
        self.co.requester=provider
        self.co.local_plan('hold')
        self.assertEqual(observed,[])
        self.co.online_plan('hold please')
        self.assertTrue(done.wait(1))
        self.finish_request()
        self.assertEqual(observed[0]['player_request'],'hold please')
        self.assertEqual(self.co.proposal.id,'hold')

    def test_failed_model_preserves_local_intent(self):
        self.co.requester=lambda _: {'choice':'invalid','reason':'bad'}
        self.co.online_plan('hold')
        self.finish_request()
        self.assertEqual(self.co.proposal.id,'hold')
        self.assertIn('fallback',self.co.source)

    def test_text_focus_and_enter(self):
        panel=CoCommanderPanel()
        panel.open=True
        viewport=pygame.Rect(0,0,850,700)
        pos=panel.request_rect(viewport).center
        self.assertEqual(panel.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos),viewport),(True,None))
        self.assertTrue(panel.focused)
        panel.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_p),viewport)
        panel.event(pygame.event.Event(pygame.TEXTINPUT,text='hold'),viewport)
        consumed,action=panel.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_RETURN),viewport)
        self.assertTrue(consumed)
        self.assertFalse(panel.focused)
        panel.perform_action(action,self.co)
        self.assertEqual(self.co.proposal.id,'hold')


if __name__=='__main__':unittest.main()
