"""Offline RB17 regression: real world/economy, fake provider and UI input."""
import json
import os
import unittest
from dataclasses import replace
from threading import Event, Thread
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

from game.skirmish_demo import create_match
from game.world.base_controller import BaseController
from game.world.co_commander import CoCommander, MAX_SQUAD, ONLINE_TIMEOUT, PLAN_TTL
from game.world.llm_commander import request_plan, MAX_RESPONSE
from game.world.visibility import Intelligence
from game.world.match_session import MatchSession
from game.ui.co_commander_panel import CoCommanderPanel


class CoCommanderTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        pygame.display.set_mode((1024,768))
        self.world, original = create_match()
        self.world.player_owner = 'Soviet'
        for entity in self.world.units + self.world.buildings:
            entity.owner = 'Soviet' if entity.owner == 'Player' else 'Allied'
        self.own = self.world.units[0]
        self.unselected = self.world.units[1]
        self.enemy = self.world.units[3]
        self.hidden = self.world.units[4]
        self.own.selected = True
        self.enemy.movement.cell = (7,4)
        self.enemy.movement.x, self.enemy.movement.y = (7,4)
        self.hidden.kind = 'HIDDEN_DO_NOT_SEND'
        self.world.intelligence = Intelligence()
        self.world.intelligence.update(self.world)
        self.world.visibility = self.world.intelligence.for_owner('Soviet')
        self.assertTrue(self.world.visibility.sees(self.enemy))
        self.assertFalse(self.world.visibility.sees(self.hidden))
        yard = replace(original.specs['yard'], id='NACNST')
        power = replace(original.specs['power'], id='NAPOWR')
        self.world.buildings[0].build_spec = yard
        self.economy = BaseController(self.world, {'nacnst':yard, 'napowr':power},
                                      original.factory, original.create_unit, 'Russians', 1500)
        self.now = 0
        self.co = CoCommander(self.economy, clock=lambda: self.now)
        self.addCleanup(self.co.close)

    def tearDown(self):
        pygame.quit()

    def finish_request(self):
        end = monotonic()+2
        while self.co._job is not None and monotonic()<end:
            self.co.poll()
            sleep(.001)
        self.assertIsNone(self.co._job)

    def test_local_plan_requires_approval_and_only_selected_units(self):
        self.co.local_plan()
        self.assertEqual(self.co.proposal.action, 'engage')
        self.assertIsNone(self.own.attack_target)
        self.assertTrue(self.co.approve())
        self.assertIs(self.own.attack_target, self.enemy)
        self.assertIsNone(self.unselected.attack_target)
        self.assertIsNone(self.enemy.attack_target)
        self.assertFalse(self.co.approve())

    def test_visible_data_only(self):
        self.co.local_plan()
        summary = self.co.briefing.summary
        self.assertEqual(summary['visible_hostiles'], 1)
        self.assertNotIn('HIDDEN_DO_NOT_SEND', json.dumps(summary))
        self.assertNotIn('Allied', json.dumps(summary))
        self.assertNotIn('13, 13', json.dumps(summary))
        self.assertTrue(all(o.target is not self.hidden for o in self.co.briefing.options))

    def test_cloaked_contact_excluded(self):
        self.enemy.cloaked = True
        self.co.local_plan()
        self.assertEqual(self.co.briefing.summary['visible_hostiles'], 0)
        self.assertNotEqual(self.co.proposal.action, 'engage')

    def test_reject_stale_selection_and_target(self):
        self.co.local_plan()
        self.unselected.selected = True
        self.assertFalse(self.co.approve())
        self.assertIsNone(self.own.attack_target)
        self.unselected.selected = False
        self.co.local_plan()
        self.enemy.health = 0
        self.assertFalse(self.co.approve())
        self.assertIsNone(self.own.attack_target)

    def test_target_hidden_or_allied_at_approval(self):
        self.co.local_plan()
        self.world.visibility.visible.clear()
        self.assertFalse(self.co.approve())
        self.world.visibility.visible.add((7,4))
        self.co.local_plan()
        self.world.allies.add(('soviet', 'allied'))
        self.assertFalse(self.co.approve())

    def test_player_order_cannot_be_overridden(self):
        self.co.local_plan()
        self.own.goal = (6,5)
        self.assertFalse(self.co.approve())
        self.assertEqual(self.own.goal, (6,5))

    def test_expired_plan(self):
        self.co.local_plan()
        self.now = PLAN_TTL+1
        self.assertFalse(self.co.approve())
        self.assertIsNone(self.own.attack_target)

    def test_production_uses_existing_queue_and_price(self):
        self.own.selected = False
        self.co.local_plan()
        self.assertEqual(self.co.proposal.id, 'queue_power')
        self.assertTrue(self.co.approve())
        self.assertEqual(self.economy.player.queues['building'][0].spec.id, 'NAPOWR')
        self.assertEqual(self.economy.player.credits, 1200)
        self.assertFalse(self.co.approve())

    def test_production_stale_funds_and_queue(self):
        self.own.selected = False
        self.co.local_plan()
        self.economy.player.credits = 1
        self.assertFalse(self.co.approve())
        self.assertFalse(self.economy.player.queues['building'])
        self.economy.player.credits = 1500
        self.co.local_plan()
        self.assertTrue(self.economy.enqueue('NAPOWR'))
        self.assertFalse(self.co.approve())
        self.assertEqual(len(self.economy.player.queues['building']), 1)

    def test_delegation_respects_idle_only_reclaim_and_scope(self):
        self.assertTrue(self.co.delegate_selected())
        self.assertFalse(self.own.selected)
        self.own.goal = (6,5)
        self.co.update(1)
        self.assertIsNone(self.own.attack_target)
        self.own.goal = None
        self.co.update(1)
        self.assertIs(self.own.attack_target, self.enemy)
        self.assertIsNone(self.unselected.attack_target)
        self.own.selected = True
        self.co.reclaim_selected()
        self.own.attack_target = None
        self.co.update(1)
        self.assertFalse(self.co.delegated)
        self.assertIsNone(self.own.attack_target)

    def test_harvester_engineer_and_enemy_never_delegated(self):
        self.own.kind = 'HARVESTER'
        self.unselected.selected = True
        self.unselected.engineer = True
        self.enemy.selected = True
        self.assertFalse(self.co.delegate_selected())
        self.assertFalse(self.co.delegated)

    def test_squad_limit_and_unshrouded_mode(self):
        for _ in range(MAX_SQUAD):
            unit=self.economy.create_unit('RIFLE',4,4)
            unit.owner='Soviet'
            unit.selected=True
            self.world.add_unit(unit)
        self.assertFalse(self.co.delegate_selected())
        self.co.local_plan()
        self.assertNotEqual(self.co.proposal.action,'engage')
        self.world.visibility=None
        self.assertEqual(self.co._contacts(),[])
        self.co.unshrouded=True
        self.assertIn(self.hidden,self.co._contacts())

    def test_release_and_checkpoint_reset(self):
        self.assertTrue(self.co.delegate_selected())
        self.co.release_all()
        self.assertFalse(self.co.delegated)
        self.own.selected = True
        self.co.local_plan()
        self.co.delegate_selected()
        self.co.reset()
        self.assertIsNone(self.co.proposal)
        self.assertFalse(self.co.delegated)

    def test_online_async_and_manual_confirmation(self):
        started, release = Event(), Event()
        self.addCleanup(release.set)
        def provider(summary):
            started.set()
            release.wait(2)
            return dict(choice='engage_0', reason='Visible base threat.')
        self.co.requester = provider
        self.co.online_plan()
        self.assertTrue(started.wait(1))
        self.assertTrue(self.co.pending)
        self.co.update(1)
        self.assertIsNone(self.own.attack_target)
        release.set()
        self.finish_request()
        self.assertEqual(self.co.source, 'LLM')
        self.assertIsNone(self.own.attack_target)
        self.assertTrue(self.co.approve())

    def test_invalid_llm_choice_and_exception_fall_back(self):
        for provider in (lambda _:dict(choice='RUN_CODE',reason='no'),
                         Mock(side_effect=RuntimeError('SECRET-KEY'))):
            self.co.requester = provider
            self.co.online_plan()
            self.finish_request()
            self.assertIn('Local fallback', self.co.source)
            self.assertNotIn('SECRET-KEY', self.co.status + self.co.source + self.co.reason)
            self.assertIsNone(self.own.attack_target)

    def test_timeout_then_late_response_does_not_replace_fallback(self):
        release = Event()
        self.addCleanup(release.set)
        def slow(_):
            release.wait(2)
            return dict(choice='observe', reason='late')
        self.co.requester = slow
        self.co.online_plan()
        self.now = ONLINE_TIMEOUT + 1
        self.co.poll()
        self.assertIn('timeout', self.co.source)
        plan = self.co.proposal
        self.co.online_plan()
        self.assertIs(self.co.proposal, plan)
        release.set()
        self.finish_request()
        self.assertIs(self.co.proposal, plan)

    def test_reset_discards_late_reply(self):
        self.co.requester = lambda _: dict(choice='engage_0', reason='old match')
        self.co.online_plan()
        self.co.reset()
        self.finish_request()
        self.assertIsNone(self.co.proposal)

    def test_panel_release_only_and_draw(self):
        panel = CoCommanderPanel()
        panel.open = True
        viewport = pygame.Rect(0, 0, 850, 700)
        self.co.local_plan()
        surface = pygame.Surface(viewport.size)
        panel.draw(surface, viewport, self.co)
        _, buttons = panel.layout(viewport)
        pos = buttons['approve'].center
        down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
        up = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=pos)
        self.assertEqual(panel.event(up, viewport), (True, None))
        self.assertEqual(panel.event(down, viewport), (True, None))
        self.assertEqual(panel.event(up, viewport), (True, 'approve'))
        self.assertIsNone(self.own.attack_target)

    def test_closed_hint_is_clickable(self):
        panel=CoCommanderPanel()
        viewport=pygame.Rect(0,0,850,700)
        pos=panel.hint_rect(viewport).center
        down=pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=pos)
        up=pygame.event.Event(pygame.MOUSEBUTTONUP,button=1,pos=pos)
        self.assertEqual(panel.event(down,viewport),(True,None))
        consumed, action=panel.event(up,viewport)
        self.assertTrue(consumed)
        panel.perform_action(action,self.co)
        self.assertTrue(panel.open)

    def test_builtin_prototype_keyboard_plan_and_approval(self):
        from game.skirmish_demo import run
        world,economy=create_match()
        keys=[pygame.event.Event(pygame.KEYDOWN,key=k,mod=0)
              for k in (pygame.K_F7,pygame.K_F8,pygame.K_F10)]
        with patch('game.skirmish_demo.create_match',return_value=(world,economy)), \
             patch('pygame.event.get',side_effect=[keys,[pygame.event.Event(pygame.QUIT)]]):
            run()
        self.assertEqual(economy.player.queues['building'][0].spec.id,'POWER')
        self.assertEqual(economy.player.credits,2200)

    def test_engine_event_approval_and_pause(self):
        from engine.core import EngineCore
        engine = EngineCore.__new__(EngineCore)
        engine.game_world, engine.game_state = self.world, self.economy
        engine.co_commander, engine.co_panel = self.co, CoCommanderPanel()
        engine.match = MatchSession('Soviet', ('Allied',))
        engine.match_overlay = Mock()
        engine.sidebar_ui, engine.debug_ui = Mock(), Mock()
        engine.sidebar_ui.root_widgets=[]
        engine.sidebar_ui.contains_point.return_value = False
        engine.debug_ui.contains_point.return_value = False
        engine.drag_start = engine.right_drag_start = None
        engine.right_dragging = False
        engine.camera = Mock()
        engine.result = 'playing'
        engine.radar_rect = None
        engine.screen = pygame.Surface((1024,768))
        engine.exit_action = None
        engine.running = True
        def key(value):
            return pygame.event.Event(pygame.KEYDOWN, key=value, mod=0)
        for value in (pygame.K_F7,pygame.K_F8,pygame.K_p,pygame.K_F10):
            pygame.event.post(key(value))
        engine.handle_events()
        self.assertTrue(engine.match.paused)
        self.assertIsNone(self.own.attack_target)
        # Resume directly, then approve using the real engine input route.
        engine.match.toggle_pause()
        pygame.event.post(key(pygame.K_F10))
        engine.handle_events()
        self.assertIs(self.own.attack_target, self.enemy)


class _Response:
    def __init__(self, raw):
        self.raw = raw
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def read(self, limit):
        return self.raw[:limit]


class LLMTransportTests(unittest.TestCase):
    def setUp(self):
        self.summary = {'choices':[{'id':'observe','label':'Wait','purpose':'No order'}]}
        self.opener = Mock()

    def response(self, content):
        self.opener.open.return_value = _Response(json.dumps({'choices':[{'message':{'content':content}}]}).encode())

    def test_valid_protocol_and_no_network_credentials_in_payload(self):
        self.response('{"choice":"observe","reason":"Wait for information."}')
        answer = request_plan(self.summary, url='https://example.invalid/v1/chat/completions',
                              key='test-secret',model='test',opener=self.opener)
        self.assertEqual(answer['choice'], 'observe')
        req = self.opener.open.call_args.args[0]
        self.assertEqual(req.headers['Authorization'], 'Bearer test-secret')
        self.assertNotIn(b'test-secret',req.data)
        self.assertEqual(self.opener.open.call_args.kwargs['timeout'],8)

    def test_local_endpoint_key_optional(self):
        self.response('{"choice":"observe","reason":"Wait."}')
        request_plan(self.summary,url='http://127.0.0.1:11434/v1/chat/completions',
                     model='local',key='',opener=self.opener)
        self.assertNotIn('Authorization', self.opener.open.call_args.args[0].headers)

    def test_reject_remote_http_credentials_query_and_missing_key(self):
        for url,key in [('http://example.invalid/v1','secret'),('https://user:pw@example.invalid/v1','secret'),
                        ('https://example.invalid/v1?key=secret','secret'),('https://example.invalid/v1','')]:
            with self.subTest(url=url),self.assertRaises(ValueError):
                request_plan(self.summary,url=url,model='test',key=key,opener=self.opener)
        self.opener.open.assert_not_called()

    def test_real_loopback_http_transport(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        seen=[]
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                body=json.dumps({'choices':[{'message':{'content':'{"choice":"observe","reason":"Wait."}'}}]}).encode()
                self.send_response(200)
                self.send_header('Content-Length',str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self,*args):
                pass
        server=HTTPServer(('127.0.0.1',0),Handler)
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            answer=request_plan(self.summary,url=f'http://127.0.0.1:{server.server_port}/v1/chat/completions',
                                model='fake',key='')
            self.assertEqual(answer['choice'],'observe')
            self.assertEqual(seen[0]['model'],'fake')
        finally:
            server.shutdown()
            server.server_close()
            thread.join(1)

    def test_reject_unoffered_choice_and_extra_fields_and_oversize(self):
        for content in ('{"choice":"attack_all","reason":"bad"}',
                        '{"choice":"observe","reason":"ok","code":"bad"}',
                        'not JSON', '{"choice":"observe","reason":true}'):
            self.response(content)
            with self.assertRaises(ValueError):
                request_plan(self.summary,url='http://localhost:11434/v1',model='test',key='',opener=self.opener)
        self.opener.open.return_value = _Response(b'x'*(MAX_RESPONSE+1))
        with self.assertRaises(ValueError):
            request_plan(self.summary,url='http://localhost:11434/v1',model='test',key='',opener=self.opener)


if __name__ == '__main__':
    unittest.main()
