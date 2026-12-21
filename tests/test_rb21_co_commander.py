"""Persistent portrait HUD, bounded ally directives, and target input."""
import unittest
import pygame
from game.ui.co_commander_panel import CoCommanderPanel
from game.world.co_commander import CoCommander
from tools.rb19_battle_lab import create_lab


class QuickCommands(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((1024,768))
        self.w,self.e,self.ally,*_=create_lab()
        self.co=CoCommander(self.e,ally=self.ally)
        self.p=CoCommanderPanel()
        self.vp=pygame.Rect(0,0,856,768)
        self.fighters=[u for u in self.w.units if u.owner==self.ally.house.name]
        self.players=[u for u in self.w.units if self.w.controllable(u)]
    def tearDown(self):
        self.co.close();pygame.quit()
    def click(self,pos,button=1):
        for t in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP):
            consumed,action=self.p.event(pygame.event.Event(t,pos=pos,button=button),self.vp)
            self.assertTrue(consumed)
            self.p.perform_action(action,self.co)
    def quick(self,mode):
        self.click(self.p.hud_layout(self.vp)[1]['ally_'+mode].center)
    def test_portrait_and_detail_layout(self):
        h,buttons=self.p.hud_layout(self.vp)
        self.assertIsNotNone(self.p.portrait)
        self.assertEqual(h.topleft,(10,10))
        self.assertLess(h.w*h.h, self.vp.w*self.vp.h*.07)
        for r in buttons.values(): self.assertTrue(h.contains(r))
        self.assertFalse(self.p.contains((600,300),self.vp))
        self.p.draw(pygame.display.get_surface(),self.vp,self.co)
        self.click(buttons['details'].center)
        detail,_=self.p.layout(self.vp)
        self.assertTrue(self.p.open)
        self.assertGreater(detail.top,h.bottom)
        self.click(buttons['details'].center)
        self.assertFalse(self.p.open)
    def test_guard_click_move_and_own_units_untouched(self):
        self.quick('guard')
        self.assertEqual(self.p.target_mode,'guard')
        self.w.map.center_on((10,10),self.vp.size)
        pos=tuple(round(v) for v in self.w.map.grid_to_screen(10,10))
        self.click(pos)
        self.assertEqual(self.ally.directive,'guard')
        self.assertEqual(self.ally.directive_cell,(10,10))
        self.assertIsNone(self.p.target_mode)
        self.ally.update(1)
        self.assertTrue(any(u.goal is not None for u in self.fighters))
        self.assertTrue(all(u.goal is None and u.attack_target is None for u in self.players))
        self.quick('auto')
        self.ally.update(1)
        self.assertEqual(self.ally.directive,'auto')
    def test_plan_waits_until_force_ready(self):
        self.ally.attack_size=100
        self.assertTrue(self.ally.request_directive('plan',cell=(10,10)))
        self.ally.update(1)
        self.assertFalse(self.ally.directive_launched)
        self.assertTrue(all(u.goal is None for u in self.fighters))
        self.ally.attack_size=1
        self.ally.update(1)
        self.assertTrue(self.ally.directive_launched)
        self.assertTrue(any(u.goal is not None for u in self.fighters))
    def test_strike_vis_and_lost_contact(self):
        enemy=next(u for u in self.w.units if u.owner not in (self.w.player_owner,self.ally.house.name))
        self.assertFalse(self.ally.request_directive('strike',target=enemy))
        self.assertFalse(self.ally.request_directive('strike',target=self.players[0]))
        x,y=self.fighters[0].movement.cell
        enemy.movement.x,enemy.movement.y=x+2,y
        self.w.intelligence.update(self.w)
        self.assertTrue(self.ally.request_directive('strike',target=enemy))
        self.ally.update(1)
        self.assertTrue(any(u.attack_target is enemy for u in self.fighters))
        enemy.health=0
        self.ally.update(1)
        self.assertEqual(self.ally.directive,'auto')
        self.assertTrue(all(u.attack_target is not enemy for u in self.fighters))
    def test_escape_and_right_click_cancel_without_order(self):
        self.quick('strike')
        self.assertEqual(self.p.event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_ESCAPE),self.vp),(True,None))
        self.assertIsNone(self.p.target_mode)
        self.quick('plan')
        self.click((500,300),button=3)
        self.assertIsNone(self.p.target_mode)
        self.assertEqual(self.ally.directive,'auto')
    def test_no_ally_or_lost_ally_disables_controls(self):
        self.co.ally=None
        self.quick('guard')
        self.assertIsNone(self.p.target_mode)
        self.co.ally=self.ally
        for a in self.w.units+self.w.buildings:
            if a.owner==self.ally.house.name: a.health=0
        self.quick('aid')
        self.assertEqual(self.ally.support_remaining,0)
        self.assertFalse(self.p.enabled('ally_auto',self.co))
    def test_support_switches_out_of_plan(self):
        self.ally.request_directive('plan',cell=(10,10))
        self.quick('aid')
        self.assertEqual(self.ally.directive,'auto')
        self.assertGreater(self.ally.support_remaining,0)
    def test_release_without_matching_press_does_not_issue(self):
        self.quick('guard')
        consumed,action=self.p.event(pygame.event.Event(pygame.MOUSEBUTTONUP,button=1,pos=(500,300)),self.vp)
        self.assertTrue(consumed);self.assertIsNone(action)
        self.assertEqual(self.ally.directive,'auto')


if __name__=='__main__':unittest.main()
