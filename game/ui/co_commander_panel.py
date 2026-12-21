"""Original, non-modal tactical co-commander overlay with keyboard and mouse controls."""
from pathlib import Path
import sys
import pygame
from engine.font_manager import get_font, match_font, load_optional_font
from game.world.co_language import MAX_REQUEST, clean_request
from game.world.co_council import BUDGET_GRANT, CREDIT_RESERVE

KEYS = {
    pygame.K_F7: 'toggle', pygame.K_F8: 'local', pygame.K_F9: 'online',
    pygame.K_F10: 'approve', pygame.K_F11: 'delegate', pygame.K_F12: 'release',
}
QUICK = (('ally_auto','AUTO'),('ally_guard','HOLD'),('ally_plan','PLAN'),
         ('ally_strike','STRIKE'),('ally_aid','AID'))
PROMPTS = {'guard':'Click a position to hold | Esc / RMB cancel',
           'plan':'Click an attack area | Esc / RMB cancel',
           'strike':'Click a visible enemy | Esc / RMB cancel'}

BUTTONS = (
    ('local', 'F8  LOCAL PLAN'), ('online', 'F9  LLM PLAN'),
    ('approve', 'F10  APPROVE'), ('delegate', 'F11  DELEGATE'),
    ('release_squad', 'RELEASE SQUAD'), ('release', 'F12  RELEASE ALL'),
    ('role', 'CYCLE ROLE'), ('toggle', 'F7  CLOSE'),
)


class CoCommanderPanel:
    def __init__(self):
        self.open = False
        self.staff_view=False
        self.staff_detail=False
        self.staff_preview=None
        self.pressed = None
        self.target_mode=None
        self.target_down=None
        self.target_pos=None
        self.feedback=''
        self.portrait=None
        try:
            root=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[2]
            path=root/'data'/'co_commander_portrait.jpg'
            self.portrait=pygame.transform.smoothscale(pygame.image.load(str(path)),(52,52))
        except (OSError,pygame.error):
            pass
        self.focused = False
        self.request = ''
        self.composition = ''
        self.replace_request=False
        self.font = get_font('arial', 14)
        self.heading = get_font('arial', 18, bold=True)
        path = match_font('microsoftyahei') or match_font('notosanscjksc')
        self.request_font = load_optional_font(path,14) or self.font

    def cancel_pointer(self):
        self.pressed = None
        self.target_down=None

    def cancel_target(self):
        self.target_mode=None
        self.target_down=None
        self.target_pos=None
        self.feedback=''

    def hud_layout(self,viewport):
        width=min(350,max(1,viewport.width-20))
        rect=pygame.Rect(viewport.x+10,viewport.y+10,width,116)
        buttons={'details':pygame.Rect(rect.right-96,rect.y+7,88,23)}
        bw=max(1,(width-32)//5)
        for i,(action,_) in enumerate(QUICK):
            buttons[action]=pygame.Rect(rect.x+8+i*(bw+4),rect.y+65,bw,26)
        return rect,buttons

    def blur(self):
        if self.focused:
            self.focused=False
            self.composition=''
            self.replace_request=False
            pygame.key.stop_text_input()

    def focus(self):
        self.focused=True
        pygame.key.start_text_input()

    def request_rect(self, viewport):
        rect,_=self.layout(viewport)
        return pygame.Rect(rect.x+10,rect.y+179,max(1,rect.w-20),27)

    def layout(self, viewport):
        width = min(350, max(1, viewport.width-20))
        target_height = (418 if self.staff_detail else 250) if self.staff_view else 380
        hud,_=self.hud_layout(viewport)
        height = target_height
        # Expand below the persistent portrait, leaving the central battlefield open.
        rect = pygame.Rect(hud.x,hud.bottom+5,width,height)
        buttons = {}
        if self.staff_view:
            buttons['toggle']=pygame.Rect(rect.right-32,rect.y+7,24,23)
            buttons['staff_detail']=pygame.Rect(rect.right-97,rect.y+7,60,23)
            buttons['budget_size']=pygame.Rect(rect.right-116,rect.y+34,106,22)
            button_w=max(1,(width-26)//2)
            for i,action in enumerate(('council_toggle','council_budget','council_doctrine','council_ops','staff_refresh','staff_back')):
                buttons[action]=pygame.Rect(rect.x+8+(i%2)*(button_w+10),
                    rect.bottom-91+(i//2)*28,button_w,24)
            return rect,buttons
        buttons['staff']=pygame.Rect(rect.right-113,rect.y+7,103,25)
        button_h=26
        button_w=max(1,(width-30)//2)
        rows=(len(BUTTONS)+1)//2
        for i,(action,_) in enumerate(BUTTONS):
            buttons[action]=pygame.Rect(rect.x+10+(i%2)*(button_w+10),
                rect.bottom-10-rows*(button_h+4)+(i//2)*(button_h+4),button_w,button_h)
        tab_width=max(1,(width-26)//4)
        for i in range(4):
            buttons[f'squad_{i}']=pygame.Rect(rect.x+10+i*(tab_width+2),rect.y+145,tab_width,27)
        return rect,buttons

    def hint_rect(self, viewport):
        return self.hud_layout(viewport)[1]['details']

    def contains(self, pos, viewport):
        return (self.hud_layout(viewport)[0].collidepoint(pos) or
                self.open and self.layout(viewport)[0].collidepoint(pos))

    def event(self, event, viewport):
        """Return (consumed, action); buttons commit only on matching release."""
        if event.type == pygame.KEYDOWN and event.key==pygame.K_ESCAPE and self.target_mode:
            self.cancel_target()
            return True,None
        if event.type == pygame.KEYDOWN and event.key in KEYS:
            action = KEYS[event.key]
            if action == 'toggle' or self.open:
                if self.staff_view and self.open and action not in ('toggle','release'):
                    return True,None
                self.cancel_pointer()
                self.blur()
                return True, action
        if self.open and self.focused:
            if event.type == pygame.TEXTINPUT:
                self.request=(('' if self.replace_request else self.request)+event.text)[:MAX_REQUEST]
                self.replace_request=False
                self.composition=''
                return True,None
            if event.type == pygame.TEXTEDITING:
                self.composition=event.text[:MAX_REQUEST]
                return True,None
            if event.type == pygame.KEYDOWN:
                if event.key==pygame.K_a and getattr(event,'mod',0)&pygame.KMOD_CTRL:
                    self.replace_request=True
                elif event.key in (pygame.K_BACKSPACE,pygame.K_DELETE):
                    self.request='' if self.replace_request else self.request[:-1]
                    self.replace_request=False
                elif event.key == pygame.K_RETURN:
                    self.blur()
                    return True,'local'
                elif event.key == pygame.K_ESCAPE:
                    self.blur()
                return True,None
        if event.type not in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            return False, None
        hud, buttons = self.hud_layout(viewport)
        if self.open:
            buttons.update(self.layout(viewport)[1])
        inside = self.contains(event.pos,viewport)
        if self.target_mode:
            if event.type==pygame.MOUSEBUTTONDOWN and event.button==3:
                self.cancel_target()
                # Consume the paired release, even after leaving target mode.
                self.pressed='cancel_target'
                return True,None
            if not inside and viewport.collidepoint(event.pos):
                if event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                    self.target_down=event.pos
                    return True,None
                if event.type==pygame.MOUSEBUTTONUP and event.button==1:
                    start=self.target_down
                    self.target_down=None
                    if start is not None and sum((a-b)**2 for a,b in zip(start,event.pos))<=36:
                        self.target_pos=event.pos
                        return True,'ally_target'
                    return True,None
                if event.type==pygame.MOUSEMOTION:
                    return True,None
        if event.type==pygame.MOUSEBUTTONUP and event.button==3 and self.pressed=='cancel_target':
            self.cancel_pointer()
            return True,None
        if self.open and event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
            if not self.staff_view and self.request_rect(viewport).collidepoint(event.pos):
                self.focus()
                self.cancel_pointer()
                return True,None
            self.blur()
        if event.type == pygame.MOUSEMOTION:
            return inside or self.pressed is not None, None
        if event.button != 1:
            return inside, None
        action = next((key for key, r in buttons.items() if r.collidepoint(event.pos)), None)
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.pressed = action
            return inside, None
        pressed = self.pressed
        self.cancel_pointer()
        return inside or pressed is not None, action if action and pressed == action else None

    def perform_action(self, action, controller):
        if action=='details':
            action='toggle'
        if action=='ally_target':
            if self.target_mode and controller.command_ally(self.target_mode,self.target_pos):
                self.cancel_target()
                self.feedback='Order acknowledged'
            else:
                self.feedback='Invalid target; choose another'
            return
        if not action or not self.enabled(action, controller):
            return
        if action.startswith('ally_'):
            mode=action[5:]
            self.blur()
            self.cancel_target()
            if mode in PROMPTS:
                self.target_mode=mode
            else:
                self.feedback='Order acknowledged' if controller.command_ally(mode) else 'Ally unavailable'
            return
        if action in ('staff','staff_back'):
            self.blur()
            self.staff_view=action=='staff'
            if self.staff_view:
                self.staff_detail=False
                self.staff_preview=controller.staff_preview()
            return
        if action=='staff_detail':
            self.staff_detail=not self.staff_detail
            return
        if action=='staff_refresh':
            self.staff_preview=controller.staff_preview()
            return
        if action=='council_toggle':
            controller.toggle_council()
            self.staff_preview=controller.staff_preview()
            return
        if action=='council_budget':
            controller.toggle_council_budget()
            return
        if action=='budget_size':
            controller.cycle_budget_limit()
            return
        if action=='council_doctrine':
            controller.cycle_doctrine()
            self.staff_preview=controller.staff_preview()
            return
        if action=='council_ops':
            controller.toggle_operations()
            return
        if action=='release':
            controller.release_all()
            if self.staff_view: self.staff_preview=controller.staff_preview()
            return
        if action == 'role':
            controller.cycle_role()
            return
        if action.startswith('squad_'):
            controller.select_squad(int(action[-1]))
            return
        if action == 'toggle':
            self.cancel_target()
            self.open = not self.open
            self.staff_view=False
            self.staff_detail=False
            self.blur()
            return
        if action in ('local','online'):
            self.blur()
            getattr(controller,'local_plan' if action=='local' else 'online_plan')(clean_request(self.request))
            return
        getattr(controller, {'local':'local_plan', 'online':'online_plan',
                             'approve':'approve', 'delegate':'delegate_selected',
                             'release':'release_all', 'release_squad':'release_squad'}[action])()

    def enabled(self, action, controller):
        if action.startswith('ally_'):
            return controller.ally is not None and controller.ally.can_support()
        if action=='budget_size':
            return controller.council.budget==0
        if action in ('council_budget','council_ops'):
            return controller.council.enabled
        if action=='staff_refresh':
            return not controller.council.enabled
        if action == 'approve':
            return controller.proposal is not None
        if action == 'online':
            return not controller.pending
        if action == 'release_squad':
            return bool(controller.squad.members)
        if action == 'release':
            return bool(controller.delegated) or controller.council.enabled
        return True

    def _text(self, surface, value, x, y, width, color, lines=1, font=None):
        font = font or self.font
        words = str(value).split()
        rows = []
        row = ''
        for word in words:
            # Untrusted response text may include one very long token.
            while word and font.size(word)[0] > width:
                word = word[:-1]
            candidate = (row + ' ' + word).strip()
            if row and font.size(candidate)[0] > width:
                rows.append(row)
                row = word
            else:
                row = candidate
        if row:
            rows.append(row)
        for i, line in enumerate(rows[:lines]):
            if i == lines-1 and len(rows) > lines:
                while line and font.size(line+'...')[0] > width:
                    line = line[:-1]
                line += '...'
            surface.blit(font.render(line, True, color), (x, y+i*font.get_linesize()))

    def _button(self,surface,r,label,enabled=True):
        color=(31,60,74) if enabled else (25,36,43)
        if enabled and r.collidepoint(pygame.mouse.get_pos()): color=(55,107,118)
        pygame.draw.rect(surface,color,r,border_radius=3)
        self._text(surface,label,r.x+6,r.y+max(0,(r.h-self.font.get_height())//2),
                   max(1,r.w-12),(233,242,245) if enabled else (112,133,143))

    def _draw_staff(self,surface,rect,buttons,controller):
        staff=controller.council.summary()
        report=staff if staff['enabled'] and staff['officers'] else self.staff_preview or staff
        x,y,w=rect.x+9,rect.y+8,max(1,rect.w-18)
        self._text(surface,'COMMAND STAFF',x,y,max(1,w-90),(170,234,236),font=self.heading)
        self._text(surface,('ACTIVE' if staff['enabled'] else 'OFF / PREVIEW')+
                   f" | Cycle {staff['cycles']}",x,y+28,max(1,w-112),(95,210,193))
        self._text(surface,f"Budget {staff['budget']} | Used {staff['committed']} | Reserve {CREDIT_RESERVE}",
                   x,y+52,w,(190,210,218))
        self._text(surface,report['objective'],x,y+70,w,(170,234,236))
        ops=controller.operations.summary()
        assigned=', '.join(f'{k[0]}:{v}' for k,v in report['assignments'].items()) or 'No AUTO squads'
        if self.staff_detail:
            for i,r in enumerate(report['officers']):
                top=y+92+i*41
                self._text(surface,r['officer'].upper()+' / '+r['priority'],x,top,w,(170,234,236))
                self._text(surface,r['message'],x,top+16,w,(190,210,218),lines=1)
            self._text(surface,assigned,x,y+258,w,(162,204,197),lines=1)
            self._text(surface,staff['latest'],x,y+278,w,(162,185,196),lines=1)
        else:
            self._text(surface,assigned,x,y+91,w,(162,204,197),lines=1)
            self._text(surface,staff['latest'],x,y+111,w,(162,185,196),lines=1)
        self._text(surface,f"Logistics {'ON' if ops['enabled'] else 'OFF'} | Built {ops['placed']} | Joined {ops['reinforced']}",
                   x,rect.bottom-111,w,(170,234,236))
        labels={'council_toggle':'DISABLE STAFF' if staff['enabled'] else 'ENABLE STAFF',
                'council_budget':'REVOKE BUDGET' if staff['budget'] else f"GRANT {staff['budget_limit']} CR",
                'council_doctrine':staff['doctrine'].upper(),
                'council_ops':'STOP LOGISTICS' if ops['enabled'] else 'ALLOW LOGISTICS',
                'staff_refresh':'AUTO / 5S' if staff['enabled'] else 'REFRESH REPORT','staff_back':'COMMAND',
                'staff_detail':'LESS' if self.staff_detail else 'DETAIL',
                'toggle':'X','budget_size':f"LIMIT {staff['budget_limit']}"}
        for action,label in labels.items():
            self._button(surface,buttons[action],label,self.enabled(action,controller))

    def _draw_hud(self,surface,viewport,controller):
        rect,buttons=self.hud_layout(viewport)
        pygame.draw.rect(surface,(12,26,35),rect,border_radius=4)
        pygame.draw.rect(surface,(64,119,124),rect,1,border_radius=4)
        portrait=pygame.Rect(rect.x+7,rect.y+7,52,52)
        pygame.draw.rect(surface,(35,66,75),portrait)
        if self.portrait is not None:
            surface.blit(self.portrait,portrait)
        pygame.draw.rect(surface,(103,181,184),portrait,1)
        x,y=rect.x+66,rect.y+7
        self._text(surface,'CO-COMMANDER',x,y,max(1,rect.w-150),(176,235,232),font=self.heading)
        ally=controller.ally_status()
        if ally and ally['available']:
            directive=ally['directive']
            state=({'auto':'AUTONOMOUS','guard':'HOLDING AREA','plan':'ATTACKING AREA' if ally['launched'] else 'ASSEMBLING FORCE','strike':'STRIKE TARGET'}[directive])
            if ally['support_seconds']>0: state=f"AID  {int(ally['support_seconds'])}s"
            self._text(surface,f"AI ALLY  /  {state}",x,y+21,rect.right-x-6,(111,217,184))
            self._text(surface,f"{ally['units']} units  |  {ally['buildings']} structures",x,y+38,rect.right-x-6,(162,185,196))
        else:
            self._text(surface,'STAFF LINK / NO AI ALLY',x,y+21,rect.right-x-6,(162,185,196))
            self._text(surface,f"{len(controller.delegated)} delegated  |  Staff {'ON' if controller.council.enabled else 'OFF'}",x,y+38,rect.right-x-6,(162,185,196))
        self._button(surface,buttons['details'],'LESS F7' if self.open else 'DETAIL F7')
        for action,label in QUICK:
            self._button(surface,buttons[action],label,bool(ally and ally['available']))
            if self.target_mode==action[5:] or (ally and ally['available'] and ally['directive']==action[5:] and not self.target_mode and not ally['support_seconds']):
                pygame.draw.rect(surface,(111,217,184),buttons[action],1,border_radius=3)
        prompt=(self.feedback+' | Esc / RMB cancel' if self.feedback and self.target_mode else
                PROMPTS[self.target_mode] if self.target_mode else self.feedback or 'HOLD / PLAN / STRIKE: select on battlefield')
        self._text(surface,prompt,rect.x+8,rect.y+96,rect.w-16,(238,200,125) if self.target_mode else (162,185,196))

    def _draw_target(self,surface,viewport,controller):
        ally=controller.ally
        if ally is not None and ally.directive in ('guard','plan') and ally.directive_cell:
            pos=tuple(round(v) for v in controller.world.map.grid_to_screen(*ally.directive_cell))
            if viewport.collidepoint(pos) and not self.contains(pos,viewport):
                pygame.draw.circle(surface,(111,217,184),pos,14,2)
                pygame.draw.circle(surface,(111,217,184),pos,3)
        if self.target_mode:
            pos=pygame.mouse.get_pos()
            if viewport.collidepoint(pos) and not self.contains(pos,viewport):
                x,y=pos
                pygame.draw.circle(surface,(238,200,125),pos,10,1)
                pygame.draw.line(surface,(238,200,125),(x-14,y),(x-4,y),2)
                pygame.draw.line(surface,(238,200,125),(x+4,y),(x+14,y),2)
                pygame.draw.line(surface,(238,200,125),(x,y-14),(x,y-4),2)
                pygame.draw.line(surface,(238,200,125),(x,y+4),(x,y+14),2)

    def draw(self, surface, viewport, controller):
        previous = surface.get_clip()
        surface.set_clip(previous.clip(viewport))
        try:
            self._draw_target(surface,viewport,controller)
            self._draw_hud(surface,viewport,controller)
            if not self.open:
                return
            rect, buttons = self.layout(viewport)
            pygame.draw.rect(surface, (15, 29, 40), rect, border_radius=5)
            pygame.draw.rect(surface, (68, 134, 148), rect, 1, border_radius=5)
            if self.staff_view:
                self._draw_staff(surface,rect,buttons,controller)
                return
            x, y, width = rect.x+10, rect.y+8, max(1, rect.w-20)
            self._text(surface, 'CO-COMMANDER', x, y, max(1,width-115), (170, 234, 236), font=self.heading)
            self._button(surface,buttons['staff'],'STAFF ON' if controller.council.enabled else 'STAFF')
            role=controller.squad.role.upper()
            if controller.squad.role=='auto': role+=' / '+controller.council.role(controller.squad).upper()
            self._text(surface, f'{len(controller.delegated)} delegated | {controller.squad.name}: {role}',
                       x, y+26, width, (162, 185, 196))
            self._text(surface, controller.source or ('STRATEGY: '+controller.outlook['phase'].upper() if controller.outlook else 'LOCAL / OPTIONAL LLM'), x, y+44,
                       width, (95, 210, 193))
            self._text(surface, controller.proposal.label if controller.proposal else controller.status,
                       x, y+62, width, (240, 244, 246), lines=2)
            if controller.proposal:
                self._text(surface, controller.reason, x, y+96, width, (190, 210, 218), lines=2)
            else:
                self._text(surface, controller.reason or 'Type a request, or use F8/F9 for a general plan.',
                           x, y+96, width, (162, 185, 196), lines=2)
            for i,squad in enumerate(controller.squads):
                r=buttons[f'squad_{i}']
                color=(47,103,105) if i==controller.active_squad else (31,60,74)
                pygame.draw.rect(surface,color,r,border_radius=3)
                self._text(surface,f'{squad.name} {len(squad.members)}',r.x+6,r.y+6,max(1,r.w-12),(233,242,245))
            r=self.request_rect(viewport)
            pygame.draw.rect(surface,(8,20,29),r,border_radius=3)
            pygame.draw.rect(surface,(95,210,193) if self.focused else (68,100,116),r,1,border_radius=3)
            value=self.request+self.composition if self.request or self.composition else 'Request: defend / produce / strategy / report'
            # Show the most recent typed portion, not stale clipped text.
            while len(value)>1 and self.request_font.size(value)[0]>r.w-14:
                value=value[1:]
            if self.replace_request:
                pygame.draw.rect(surface,(47,103,105),r.inflate(-4,-4))
            surface.blit(self.request_font.render(value,True,(235,244,246) if self.request else (130,157,169)),(r.x+6,r.y+6))
            ally=controller.ally_status()
            if ally is not None:
                info=(f"AI ALLY  |  {ally['units']} units / {ally['buildings']} buildings"
                      + (f"  |  Support {int(ally['support_seconds'])}s" if ally['support_seconds']>0 else "  |  Ready" if ally['available'] else "  |  Lost"))
                self._text(surface,info,x,y+203,width,(162,204,197))
            else:
                self._text(surface,'Reselect units to reclaim manual control.',x,y+203,width,(162,185,196))

            mouse = pygame.mouse.get_pos()
            for action, label in BUTTONS:
                r = buttons[action]
                enabled = self.enabled(action, controller)
                color = ((47, 103, 105) if action == 'approve' else (31, 60, 74)) if enabled else (25, 36, 43)
                if enabled and r.collidepoint(mouse):
                    color = (55, 107, 118) if self.pressed != action else (24, 77, 82)
                pygame.draw.rect(surface, color, r, border_radius=3)
                self._text(surface, label, r.x+6, r.y+max(0, (r.h-self.font.get_height())//2),
                           max(1, r.w-12), (233, 242, 245) if enabled else (112, 133, 143))
        finally:
            surface.set_clip(previous)
