"""Validate continuing a capture order and AI contacts with local retail resources."""
import argparse
import json
import os
from pathlib import Path
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
from engine.core import EngineCore
from game.world.stock_setup import StockSetup
from game.world.stock_scenario import free_origins
from game.world.retail_checkpoint import snapshot,restore

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',required=True)
    p.add_argument('--output',required=True)
    args=p.parse_args()
    def start():
        return EngineCore(map_path='mix:multi.mix:97D325A0',asset_dir=args.assets,
                          stock_skirmish=True,setup=StockSetup(credits=10000))
    e=start()
    try:
        w=e.game_world
        state=e.game_state
        base=state.player.buildings[0]
        near=(base.grid_x,base.grid_y)
        spec=state.specs['caoild']
        loc=next(free_origins(w,spec.foundation,near,12,state.ore))
        b=state.factory.create(spec.id,*loc,'Neutral')
        w.add_building(b)
        identifier=next(t.id for t in e.type_registry.types.values()
                        if t.category=='infantry' and e.type_registry.rules.get_bool(t.id,'Engineer',False))
        # Place engineer at a path-accessible cell near the capture target.
        u=None
        for c in free_origins(w,(1,1),loc,10,state.ore):
            if abs(c[0]-loc[0])+abs(c[1]-loc[1])<4:continue
            u=state.create_unit(identifier,*c);u.owner=w.player_owner
            w.add_unit(u);u.selected=True
            if w.capture_selected(b):break
            w.units.remove(u);u=None
        assert u is not None and u.capture_target is b and u.movement.path
        # Keep AI memory bounded, and represent an actually explored anchor.
        ai=e.ai[0];view=w.intelligence.for_owner(ai.house.name)
        observed=(base.grid_x,base.grid_y)
        view.explored.add(observed)
        ai.contacts.add(observed)
        data=json.loads(json.dumps(snapshot(e)))
        assert any(row['capture'] is not None for row in data['units'])
    finally:e.close()
    fresh=start()
    try:
        restore(fresh,data)
        w=fresh.game_world
        u=next(u for u in w.units if u.capture_target is not None)
        target=u.capture_target
        assert fresh.ai[0].contacts=={observed}
        assert u.movement.path
        for i in range(300):
            fresh.update(.1,(0,0),True)
            if target.owner==w.player_owner:break
        assert target.owner==w.player_owner and u.health==0,'Capture intent not completed'
        capture_steps=i+1
        fresh.update(.1,(0,0),True)
        cash_timer=target.cash_elapsed
        assert 0<cash_timer<target.cash_delay
        captured=json.loads(json.dumps(snapshot(fresh)))
    finally:fresh.close()
    fresh=start()
    try:
        restore(fresh,captured)
        target=next(b for b in fresh.game_world.buildings if (b.grid_x,b.grid_y)==loc)
        assert target.cash_elapsed==cash_timer
    finally:fresh.close()
    legacy=json.loads(json.dumps(data));legacy['version']=2
    for row in legacy['units']:row.pop('capture')
    for row in legacy['ai']:row.pop('contacts')
    for row in legacy['buildings']:row.pop('cash_elapsed')
    fresh=start()
    try:
        restore(fresh,legacy)
        assert not any(u.capture_target for u in fresh.game_world.units)
        assert not any(a.contacts for a in fresh.ai)
    finally:fresh.close()
    report=dict(version=3,legacy_v2_load=True,engineer_order_restored=True,
                capture_completed=True,passive_income_timer_restored=True,capture_steps=capture_steps,ai_memory_restored=True)
    Path(args.output).write_text(json.dumps(report,indent=2))
    print('RB16_CAPTURE',json.dumps(report))

if __name__=='__main__':main()
