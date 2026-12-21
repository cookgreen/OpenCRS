"""Real-resource fixed-workload A/B of reference and accelerated lighting.
No game assets are bundled. Compare framebuffer bytes, not an FPS claim.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
import pygame
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from engine.rendering import lighting_cache
from tools.rb19_battle_lab import stats


def _hash(surface):
    return hashlib.sha256(pygame.image.tobytes(surface,'RGBA')).hexdigest()


def case(assets,ref,warmup,frames,reference,output,staff_seconds):
    fast=lighting_cache._brighten_bytes
    with patch.object(lighting_cache,'_brighten_bytes',(lambda *_:False) if reference else fast):
        engine=EngineCore(map_path=ref,asset_dir=assets,stock_skirmish=True,
                         setup=StockSetup(credits=8000,opponents=2,ally=True))
        try:
            for _ in range(warmup):engine.update(.1,(0,0),True)
            engine.draw((0,0))
            rows=[]; hashes=[]
            for _ in range(frames):
                t=perf_counter();engine.update(.1,(0,0),True);update=(perf_counter()-t)*1000
                t=perf_counter();engine.draw((0,0));draw=(perf_counter()-t)*1000
                rows.append(dict(update_ms=update,draw_ms=draw,**engine.draw_phases))
                hashes.append(_hash(engine.screen))
            data=dict(reference=reference,frames=frames,screen=list(engine.screen.get_size()),
                      median_ms={k:round(median(r[k] for r in rows),3) for k in rows[0]},
                      peak_draw_ms=round(max(r['draw_ms'] for r in rows),3),
                      pixels_sha256=hashes,units=len(engine.game_world.units),
                      terrain_cells=len(engine.game_world.map.tiles),elapsed=round(engine.match.elapsed,2))
            print('BENCHMARK',json.dumps({k:v for k,v in data.items() if k!='pixels_sha256'}),flush=True)
            if not reference and staff_seconds:
                w,e,co,panel=engine.game_world,engine.game_state,engine.co_commander,engine.co_panel
                panel.open=True;panel.perform_action('staff',co)
                panel.perform_action('council_toggle',co)
                panel.perform_action('budget_size',co)
                panel.perform_action('budget_size',co)
                panel.perform_action('council_budget',co)
                panel.perform_action('council_ops',co)
                for i in range(4):co.select_squad(i);co.set_role('auto')
                for i,u in enumerate([u for u in w.units if co._combat(u)]):
                    co.select_squad(i%4);u.selected=True;co.delegate_selected()
                for n in range(staff_seconds*10):
                    engine.update(.1,(0,0),True)
                    if engine.result!='playing':break
                engine.draw((0,0))
                pygame.image.save(engine.screen,output/'RB20_Staff_Compact.png')
                panel.staff_detail=True;engine.draw((0,0))
                pygame.image.save(engine.screen,output/'RB20_Staff_Detail.png')
                panel.perform_action('toggle',co);engine.draw((0,0))
                pygame.image.save(engine.screen,output/'RB20_Staff_Minimized.png')
                data['staff_sample']=stats(w,e,engine.match,co,engine.match.elapsed)
                data['staff_extra_seconds']=(n+1)/10
                print('STAFF_SAMPLE',json.dumps(data['staff_sample']),flush=True)
            return data
        finally:engine.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--output',required=True)
    p.add_argument('--map',default='mix:multi.mix:CD8E2C5F')
    p.add_argument('--warmup',type=int,default=200);p.add_argument('--frames',type=int,default=32)
    p.add_argument('--staff-seconds',type=int,default=30)
    a=p.parse_args()
    if not 1<=a.frames<=300 or not 0<=a.warmup<=1000 or not 0<=a.staff_seconds<=120:
        p.error('frames 1..300, warmup 0..1000, staff-seconds 0..120')
    output=Path(a.output);output.mkdir(exist_ok=True,parents=True)
    before=case(a.assets,a.map,a.warmup,a.frames,True,output,0)
    after=case(a.assets,a.map,a.warmup,a.frames,False,output,a.staff_seconds)
    match=sum(a==b for a,b in zip(before['pixels_sha256'],after['pixels_sha256']))
    report=dict(mode='real MIX resource, fixed simulation steps, SDL headless A/B; reference tint vs byte LUT',
                before=before,after=after,pixel_equal_frames=match,frames=a.frames,
                median_draw_speedup=round(before['median_ms']['draw_ms']/max(.001,after['median_ms']['draw_ms']),2))
    (output/'RB20_Render_Benchmark.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('RESULT',json.dumps({'pixel_equal_frames':match,'frames':a.frames,
                              'median_draw_speedup':report['median_draw_speedup']}),flush=True)
    if match!=a.frames:raise SystemExit('Pixel divergence detected')

if __name__=='__main__':main()
