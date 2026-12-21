"""RB19 reproducible, asset-free stock-logic battle lab; no proprietary assets.

Run from repository root: python -m tools.rb19_battle_lab --seconds 180 --output DIR
Reuses original prototype sprites, actual World, StockAI, BaseController,
Transport, MatchSession, CoCommander and Pygame panel. Scripted player choices
are recorded separately. The optional model request uses an explicit mock.
"""
import argparse
import json
import os
from dataclasses import replace
from pathlib import Path
from time import perf_counter, sleep

os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT','1')
import pygame
from game.skirmish_demo import create_match, PlaceholderFactory
from game.world.skirmish_state import MatchSettings
from game.world.stock_scenario import PROFILES, StockAI, seed_side
from game.world.stock_setup import StockSetup, assign_starts, ally_owner
from game.world.world import World
from game.world.base_controller import BaseController
from game.world.production import ProductionPolicy
from game.world.transport import Transport
from game.world.visibility import Intelligence
from game.world.match_session import MatchSession
from game.world.co_commander import CoCommander
from game.ui.co_commander_panel import CoCommanderPanel

COLORS={'Soviet':(82,188,255),'Soviet:7':(106,222,144),'Allied':(255,112,96),'Allied:2':(238,175,79)}
NAMES={'Soviet':'PLAYER / STAFF','Soviet:7':'AI ALLY','Allied':'OPPONENT A','Allied:2':'OPPONENT B'}
DEMO_IDS=dict(yard='YARD',power='POWER',refinery='REFINERY',barracks='BARRACKS',
              factory='FACTORY',radar='RADAR',infantry='RIFLE',tank='TANK',harvester='HARVESTER')


def create_lab():
    # Full stock AI logic with a deliberately synthetic ruleset / flat arena.
    _,demo=create_match(MatchSettings(8000,5,800,True))
    specs={}; aliases={}
    for faction,profile in PROFILES.items():
        conversion={DEMO_IDS[k]:profile[k] for k in DEMO_IDS}
        for key,demotype in DEMO_IDS.items():
            source=demo.specs[demotype.casefold()]
            identifier=profile[key]
            specs[identifier.casefold()]=replace(source,id=identifier,
                prerequisites=tuple(conversion[p] for p in source.prerequisites),
                owners=(profile['country'],))
            aliases[identifier.casefold()]=demotype
    class Factory(PlaceholderFactory):
        def create(self,identifier,x,y,owner):
            b=super().create(identifier,x,y,owner)
            if aliases[identifier.casefold()]=='YARD': b.health=b.max_health=500
            return b
    def unit(identifier,x,y):
        return demo.create_unit(aliases[identifier.casefold()],x,y)
    w=World(28,28,None,offset_x=840,offset_y=72)
    w.player_owner='Soviet'
    setup=StockSetup(credits=8000,opponents=2,ally=True)
    roster=assign_starts({0:(2,2),1:(2,22),2:(22,22),3:(22,2)},setup)
    e=BaseController(w,specs,Factory(specs),unit,'Russians',setup.credits)
    e.stock_options=True
    for owner,near in roster:
        h=e.house(owner,PROFILES[owner.split(':')[0]]['country'],setup.credits)
        h.production_policy=ProductionPolicy()
        seed_side(w,e.factory,unit,specs,owner,near)
    # Finite ore fields intentionally arranged near the four starts.
    e.ore={(x,y):800 for x in (5,6,7,20,21,22) for y in (7,8,19,20)
           if (x,y) not in w.building_cells() and (x,y) not in e.occupied()}
    e.transport=Transport(e)
    w.allies={('soviet','soviet:7'),('allied','allied:2')}
    w.shared_vision=True
    w.intelligence=Intelligence()
    w.intelligence.update(w)
    w.visibility=w.intelligence.for_owner(w.player_owner)
    ally=StockAI(e,ally_owner(setup),attack_size=5,support_owner=w.player_owner)
    enemies=[StockAI(e,o,attack_size=5) for o,_ in roster if o not in (w.player_owner,ally_owner(setup))]
    m=MatchSession(w.player_owner,tuple(ai.house.name for ai in enemies),allied_houses=(ally.house.name,))
    e.sync()
    return w,e,ally,enemies,m


def stats(w,e,m,co,seconds):
    e.sync()
    return dict(t=round(seconds,1),result=m.result,
                houses=[dict(owner=o,units=u,buildings=b,credits=int(c)) for o,u,b,c in m.scoreboard(w,e)],
                explored=len(w.visibility.explored),visible=len(w.visibility.visible),
                contacts=len(co._contacts()),remembered=len(co.memory.contacts),
                casualties=w.casualties,destroyed_buildings=w.destroyed_buildings,
                staff=co.council.summary(),operations=co.operations.summary(),
                squads=[dict(name=s.name,role=co.council.role(s),count=len(s.members)) for s in co.squads],
                allied_support=round(co.ally.support_remaining,1))


def render(surface,w,e,m,co,panel,row,actions,observer=True):
    surface.fill((16,24,22))
    pygame.draw.rect(surface,(21,34,29),(0,0,1680,1010))
    old=surface.get_clip();surface.set_clip(pygame.Rect(0,50,1680,950))
    visibility=w.visibility
    try:
        if observer: w.visibility=None
        w.draw(surface)
    finally:
        w.visibility=visibility
    font=pygame.font.Font(None,22); tiny=pygame.font.Font(None,17)
    for cell in sorted(e.ore):
        if observer or cell in w.visibility.visible:
            x,y=w.map.grid_to_screen(*cell)
            pygame.draw.circle(surface,(210,179,71),(round(x),round(y)),4)
    for b in w.buildings:
        if observer or b.owner==w.player_owner or w.visibility.sees(b):
            x,y=w.map.grid_to_screen(b.grid_x,b.grid_y)
            color=COLORS.get(b.owner,(210,210,210))
            txt=tiny.render(b.build_spec.id,True,color)
            surface.blit(txt,(int(x-txt.get_width()/2),int(y-24)))
    for u in w.units:
        if observer or u.owner==w.player_owner or w.visibility.sees(u):
            x,y=w.map.grid_to_screen(u.grid_x,u.grid_y)
            pygame.draw.line(surface,COLORS.get(u.owner,(220,220,220)),(x-6,y+3),(x+6,y+3),3)
    surface.set_clip(old)
    def txt(t,x,y,size=23,color=(221,235,230)):
        surface.blit(pygame.font.Font(None,size).render(str(t),True,color),(x,y))
    pygame.draw.rect(surface,(13,25,31),(0,0,2160,52))
    txt('OPENCRS / RB19 BATTLE LAB',22,10,32,(152,226,224))
    txt(f"SIM {row['t']:06.1f}s   |   {row['result'].upper()}   |   "+("OBSERVER VIEW" if observer else "PLAYER FOG")+" / PROTOTYPE ART",680,15,25)
    pygame.draw.rect(surface,(17,29,38),(1680,52,480,1028))
    txt('OBSERVER SCOREBOARD',1699,70,25,(152,226,224))
    for i,h in enumerate(row['houses']):
        y=107+i*42
        txt(NAMES[h['owner']],1700,y,22,COLORS[h['owner']])
        txt(f"{h['units']} U  /  {h['buildings']} B  /  {h['credits']} CR",1871,y,22)
    panel.draw(surface,pygame.Rect(1682,281,478,480),co)
    txt('SQUAD STATUS',1701,774,26,(152,226,224))
    for i,s in enumerate(row['squads']):
        txt(f"{s['name']}  {s['role'].upper()}  {s['count']} units",1701,805+i*27,23)
    txt(f"Explored {row['explored']}/{w.map.rows*w.map.cols} cells",1701,929,23)
    txt(f"Units lost {row['casualties']}  |  Buildings lost {row['destroyed_buildings']}",1701,957,22)
    txt(f"Ally support {row['allied_support']:.0f}s  |  Memory {row['remembered']} contacts",1701,984,23)
    # These are explicitly observer metrics, not extra information fed to agents.
    pygame.draw.rect(surface,(13,25,31),(0,1010,1680,70))
    txt('SCRIPTED PLAYER:',18,1022,24,(152,226,224))
    txt(actions[-1] if actions else 'No scripted action',210,1022,23)
    txt('Blue: player    Green: ally    Red / amber: opponents    Gold: ore    Black: unexplored',18,1050,22)
    return surface


def run(seconds,output,frame_every=2,render_frames=True,budget=1000):
    if (type(seconds) is not int or not 1<=seconds<=600 or type(frame_every) is not int
            or not 1<=frame_every<=30 or budget not in (1000,3000,5000)):
        raise ValueError('Invalid Battle Lab settings')
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    if any(output.iterdir()):
        raise ValueError('Use an empty Battle Lab output directory')
    frames=output/'frames'
    if render_frames: frames.mkdir(exist_ok=True)
    pygame.init();pygame.display.set_mode((64,64))
    w,e,ally,enemies,m=create_lab()
    now=[0.0]
    calls=[]
    def mock(summary):
        calls.append(True)
        offered={c['id'] for c in summary['choices']}
        return {'choice':'ally_support' if 'ally_support' in offered else 'observe',
                'reason':'Battle Lab mock: request allied defensive support.'}
    co=CoCommander(e,ally=ally,requester=mock,clock=lambda:now[0])
    panel=CoCommanderPanel();panel.open=True;panel.staff_view=True
    actions=[];rows=[];frame=0
    def note(message): actions.append(f"{now[0]:.1f}s — {message}")
    co.toggle_council();co.toggle_operations()
    while co.council.budget_limit!=budget:co.cycle_budget_limit()
    co.toggle_council_budget()
    for i,s in enumerate(co.squads):
        co.select_squad(i);co.set_role('auto')
    own=[u for u in w.units if w.controllable(u) and u.weapons]
    for i,u in enumerate(own):
        co.select_squad(i%4);u.selected=True;co.delegate_selected()
    note(f'Enabled staff/logistics; granted {budget} CR; delegated initial combat units to AUTO.')
    co.update(.1)
    panel.staff_preview=co.staff_preview()
    surface=pygame.Surface((2160,1080)) if render_frames else None
    started=perf_counter()
    peak=len(w.units)
    def capture():
        nonlocal frame
        row=stats(w,e,m,co,now[0]);rows.append(row)
        if render_frames:
            render(surface,w,e,m,co,panel,row,actions)
            pygame.image.save(surface,str(frames/f'{frame:05d}.png'))
            if round(now[0])==60:
                render(surface,w,e,m,co,panel,row,actions,False)
                pygame.image.save(surface,str(output/'player_view_60s.png'))
                render(surface,w,e,m,co,panel,row,actions)
            frame+=1
    capture()
    try:
        for tick in range(1,seconds*10+1):
            now[0]=tick/10
            # Simulated user grants explicitly; no hidden AI replenishment.
            if tick%150==0 and co.council.budget<700 and e.player.credits>1800:
                if co.council.budget: co.toggle_council_budget()
                co.toggle_council_budget();note(f'Renewed explicit {budget} CR budget.')
            if tick==300:
                co.cycle_doctrine();co.cycle_doctrine()
                note('Changed doctrine from Balanced to Advance.')
            if tick in (100,600) and ally.can_support():
                co.online_plan('ally support')
                deadline=perf_counter()+1
                while co.pending and perf_counter()<deadline:
                    co.poll();sleep(.001)
                if co.proposal and co.approve():note('Approved mock LLM allied support proposal.')
                else:note('Mock LLM request did not yield an approved proposal.')
            w.update((0,0),True,.1);e.update(.1)
            ally.update(.1)
            for ai in enemies:ai.update(.1)
            co.update(.1);m.advance(w,.1)
            peak=max(peak,len(w.units))
            if tick%(frame_every*10)==0 or m.result!='playing' or tick==seconds*10:
                capture()
            if m.result!='playing':break
        report=dict(version='RB19',mode='synthetic stock-logic arena; real engine classes; prototype art',
                    dt=.1,grant_size=budget,simulated_seconds=now[0],wall_seconds=round(perf_counter()-started,3),
                    result=m.result,peak_units=peak,mock_llm_calls=len(calls),scripted_actions=actions,
                    final=rows[-1],samples=rows)
        (output/'battle_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        if render_frames:pygame.image.save(surface,str(output/'final_frame.png'))
        print(json.dumps({k:report[k] for k in ('simulated_seconds','wall_seconds','result','peak_units','mock_llm_calls','final')},indent=2))
        return report
    finally:
        co.close();pygame.quit()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seconds',type=int,default=180)
    p.add_argument('--output',required=True)
    p.add_argument('--frame-every',type=int,default=2)
    p.add_argument('--no-frames',action='store_true')
    p.add_argument('--budget',type=int,choices=(1000,3000,5000),default=1000)
    a=p.parse_args()
    if not 1<=a.seconds<=600 or not 1<=a.frame_every<=30:p.error('seconds 1..600, frame-every 1..30')
    run(a.seconds,a.output,a.frame_every,not a.no_frames,a.budget)


if __name__=='__main__':main()
