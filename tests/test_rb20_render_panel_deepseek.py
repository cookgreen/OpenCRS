"""RB20 regressions for exact tint acceleration, compact staff, provider isolation."""
import json
import os
import random
import unittest
from unittest.mock import MagicMock,patch
import pygame
from engine.rendering.lighting_cache import LightingCache,_brighten_bytes,_brighten_reference
from game.ui.co_commander_panel import CoCommanderPanel
from game.world.llm_commander import request_plan,settings,DEEPSEEK_MODEL,DEEPSEEK_URL
from tools.rb19_battle_lab import create_lab
from game.world.co_commander import CoCommander


class TintTests(unittest.TestCase):
    def test_exact_rgba_hidden_rgb_rounding_and_alpha(self):
        rng=random.Random(17)
        base=pygame.Surface((41,29),pygame.SRCALPHA)
        for y in range(base.get_height()):
            for x in range(base.get_width()):
                base.set_at((x,y),tuple(rng.randrange(256) for _ in range(3))+
                            (0 if (x+y)%3==0 else rng.randrange(1,256),))
        for factors in ((512,257,128),(321,290,258),(257,0,1024),(256,256,400)):
            with self.subTest(factors=factors):
                original=pygame.image.tobytes(base,'RGBA')
                ref=base.copy();_brighten_reference(ref,factors)
                cache=LightingCache(100000);result=cache.tint(base,factors)
                self.assertEqual(pygame.image.tobytes(result,'RGBA'),pygame.image.tobytes(ref,'RGBA'))
                self.assertEqual(pygame.image.tobytes(base,'RGBA'),original)
                self.assertEqual(result.get_masks(),base.get_masks())
                self.assertFalse(result.get_locked())
                self.assertIs(cache.tint(base,factors),result)
    def test_byte_layout_and_24bit_fallback(self):
        for bits in (24,32):
            im=pygame.Surface((7,5),0,bits);im.fill((19,98,191))
            ref=im.copy();_brighten_reference(ref,(300,500,128))
            lit=LightingCache().tint(im,(300,500,128))
            self.assertEqual(pygame.image.tobytes(ref,'RGBA'),pygame.image.tobytes(lit,'RGBA'))
            self.assertEqual(_brighten_bytes(im.copy(),(300,500,128)),bits==32)
    def test_alpha_zero_all(self):
        base=pygame.Surface((4,4),pygame.SRCALPHA);base.fill((9,99,199,0))
        lit=LightingCache().tint(base,(500,300,200))
        self.assertEqual(pygame.image.tobytes(lit,'RGBA'),pygame.image.tobytes(base,'RGBA'))


class PanelTests(unittest.TestCase):
    def setUp(self):
        pygame.init()
        self.world,self.economy,ally,*_=create_lab()
        self.co=CoCommander(self.economy,ally=ally)
        self.panel=CoCommanderPanel();self.panel.open=True
        self.panel.perform_action('staff',self.co)
    def tearDown(self):
        self.co.close();pygame.quit()
    def test_compact_docked_detail_and_close(self):
        vp=pygame.Rect(0,0,856,768)
        r,buttons=self.panel.layout(vp)
        self.assertLessEqual(r.w*r.h,0.5*440*460)
        self.assertEqual(r.right,vp.right-10)
        self.assertFalse(self.panel.contains((10,100),vp))
        for a,b in buttons.items():
            self.assertTrue(r.contains(b),a)
            for k,v in buttons.items():
                if k!=a:self.assertFalse(b.colliderect(v),(a,k))
        self.panel.perform_action('council_toggle',self.co)
        self.panel.perform_action('staff_detail',self.co)
        detailed,_=self.panel.layout(vp);self.assertGreater(detailed.height,r.height)
        self.panel.draw(pygame.Surface(vp.size),vp,self.co)
        self.panel.perform_action('toggle',self.co)
        self.assertFalse(self.panel.open)
        self.assertTrue(self.co.council.enabled) # minimize is not a revoke
    def test_click_detail_only_on_matching_release(self):
        vp=pygame.Rect(0,0,856,768);_,buttons=self.panel.layout(vp)
        pos=buttons['staff_detail'].center
        down=pygame.event.Event(pygame.MOUSEBUTTONDOWN,pos=pos,button=1)
        up=pygame.event.Event(pygame.MOUSEBUTTONUP,pos=pos,button=1)
        self.assertEqual(self.panel.event(up,vp),(True,None))
        self.assertEqual(self.panel.event(down,vp),(True,None))
        self.assertEqual(self.panel.event(up,vp),(True,'staff_detail'))


class DeepSeekTests(unittest.TestCase):
    def setUp(self):
        self.summary={'choices':[{'id':'observe'}]}
        self.client=MagicMock()
        self.client.open.return_value.__enter__.return_value.read.return_value=json.dumps(
            {'choices':[{'message':{'content':'{"choice":"observe","reason":"Wait."}'}}]}).encode()
    def test_official_provider_json_non_thinking(self):
        with patch.dict(os.environ,{'DEEPSEEK_API_KEY':'unit-test-only'},clear=True):
            result=request_plan(self.summary,provider='deepseek',opener=self.client)
        req=self.client.open.call_args.args[0]
        self.assertEqual(req.full_url,DEEPSEEK_URL)
        body=json.loads(req.data)
        self.assertEqual(body['model'],DEEPSEEK_MODEL)
        self.assertEqual(body['thinking'],{'type':'disabled'})
        self.assertEqual(body['response_format'],{'type':'json_object'})
        self.assertEqual(req.headers['Authorization'],'Bearer unit-test-only')
        self.assertEqual(result['choice'],'observe')
    def test_provider_key_not_sent_to_other_hosts(self):
        with patch.dict(os.environ,{'DEEPSEEK_API_KEY':'unit-test-only'},clear=True):
            with self.assertRaises(ValueError):
                request_plan(self.summary,provider='deepseek',url='https://other.invalid/chat/completions',opener=self.client)
            with self.assertRaises(ValueError):
                request_plan(self.summary,url='https://other.invalid/chat/completions',model='generic',opener=self.client)
        self.client.open.assert_not_called()
    def test_legacy_generic_no_deepseek_fields(self):
        with patch.dict(os.environ,{},clear=True):
            request_plan(self.summary,url='http://127.0.0.1/v1/chat/completions',
                         model='local',key='',opener=self.client)
        body=json.loads(self.client.open.call_args.args[0].data)
        self.assertNotIn('thinking',body)
        self.assertNotIn('response_format',body)
    def test_reject_invalid_response(self):
        self.client.open.return_value.__enter__.return_value.read.return_value=json.dumps(
            {'choices':[{'message':{'content':'{"choice":"not-offered","reason":"Wait."}'}}]}).encode()
        with patch.dict(os.environ,{'DEEPSEEK_API_KEY':'unit-test-only'},clear=True):
            with self.assertRaises(ValueError):
                request_plan(self.summary,provider='deepseek',opener=self.client)


if __name__=='__main__':unittest.main()
