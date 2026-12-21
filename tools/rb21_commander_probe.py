"""Exercise the portrait HUD and actual allied orders on a user-supplied retail MIX.
Run python -m tools.rb21_commander_probe --assets DIR --output DIR.
No game archives, secrets or internet access required in the repository.
"""
import argparse
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
import pygame
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.retail_checkpoint import snapshot,restore


def run(assets,ref,out):
    engine=EngineCore(map_path=ref,asset_dir=assets,stock_skirmish=True,
                      setup=StockSetup(credits=8000,opponents=2,ally=True))
    try:
        w,co,panel=engine.game_world,engine.co_commander,engine.co_panel
        ally=co.ally
        vp=engine.viewport_rect()
        def click(pos,button=1):
            for t in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP):
                pygame.event.post(pygame.event.Event(t,button=button,pos=pos))
            engine.handle_events()
        def quick(mode): click(panel.hud_layout(vp)[1]['ally_'+mode].center)
        def advance(seconds):
            for _ in range(round(seconds*10)):
                engine.update(.1,vp.center,True)
        def capture(name):
            engine.draw(vp.center)
            pygame.image.save(engine.screen,out/name)
        advance(4)
        engine.center_camera()
        capture('RB21_CoCommander_HUD.png')
        # Find a reachable, visible cell on screen near the player base.
        goal=None
        for c in sorted(w.visibility.visible,key=lambda c:(abs(w.map.grid_to_screen(*c)[0]-vp.centerx)+abs(w.map.grid_to_screen(*c)[1]-vp.centery),c)):
            pos=tuple(round(n) for n in w.map.grid_to_screen(*c))
            if vp.collidepoint(pos) and not panel.contains(pos,vp) and c not in w.blocked_cells() and w.map.screen_to_grid(*pos)==c:
                goal=c;break
        assert goal is not None
        pos=tuple(round(n) for n in w.map.grid_to_screen(*goal))
        quick('guard')
        assert panel.target_mode=='guard'
        capture('RB21_CoCommander_Targeting.png')
        click(pos)
        assert ally.directive=='guard' and ally.directive_cell==goal
        advance(10)
        moving=sum(u.goal is not None for u in w.units if u.owner==ally.house.name)
        distance=min(abs(u.grid_x-goal[0])+abs(u.grid_y-goal[1]) for u in w.units if u.owner==ally.house.name)
        capture('RB21_CoCommander_Guard.png')
        guard={'goal':list(goal),'allied_units_moving':moving,'nearest_ally_distance':round(distance,1)}
        quick('plan');click(pos)
        assert ally.directive=='plan'
        advance(20)
        plan={'launched':ally.directive_launched,'ally_units':co.ally_status()['units']}
        # Preserve the active area order across a checkpoint.
        saved=snapshot(engine)
        assert next(a for a in saved['ai'] if a['owner']==ally.house.name)['directive']=='plan'
        quick('auto');assert ally.directive=='auto'
        quick('aid');assert ally.support_remaining>0
        click(panel.hud_layout(vp)[1]['details'].center)
        capture('RB21_CoCommander_Detail.png')
        click(panel.layout(vp)[1]['staff'].center)
        capture('RB21_CoCommander_Staff.png')
        click(panel.layout(vp)[1]['staff_detail'].center)
        capture('RB21_CoCommander_StaffDetail.png')
        click(panel.hud_layout(vp)[1]['details'].center)
        capture('RB21_CoCommander_Minimized.png')
        ms=[]
        for _ in range(32):
            engine.update(.1,vp.center,True)
            t=perf_counter();engine.draw(vp.center);ms.append((perf_counter()-t)*1000)
        h,_=panel.hud_layout(vp)
        data=dict(real_mixed_resources=True,screen=list(engine.screen.get_size()),viewport=list(vp.size),
                  hud_pixels=h.width*h.height,hud_percent=round(100*h.width*h.height/(vp.width*vp.height),2),
                  guard=guard,plan=plan,autonomous=True,aid=True,details_open_close=True,
                  simulated_seconds=round(engine.match.elapsed,1),render_median_ms=round(median(ms),3),
                  units=len(w.units),buildings=len(w.buildings))
    finally:
        engine.close()
    restored=EngineCore(map_path=ref,asset_dir=assets,stock_skirmish=True,
                        setup=StockSetup(credits=8000,opponents=2,ally=True))
    try:
        restore(restored,saved)
        a=restored.co_commander.ally
        assert a.directive=='plan' and a.directive_cell==goal and a.directive_launched==plan['launched']
        data['checkpoint_plan_restored']=True
    finally:
        restored.close()
    (out/'RB21_CoCommander_Test.json').write_text(json.dumps(data,indent=2),'utf8')
    print('RESULT',json.dumps(data),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True);p.add_argument('--output',required=True)
    p.add_argument('--map',default='mix:multi.mix:CD8E2C5F')
    args=p.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    run(args.assets,args.map,out)
