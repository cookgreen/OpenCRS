"""Original, non-modal tactical co-commander overlay with keyboard and mouse controls."""
import pygame
from engine.font_manager import get_font, match_font, load_optional_font
from game.world.co_language import MAX_REQUEST, clean_request
from game.world.co_council import BUDGET_GRANT, CREDIT_RESERVE

KEYS = {
    pygame.K_F7: 'toggle', pygame.K_F8: 'local', pygame.K_F9: 'online',
    pygame.K_F10: 'approve', pygame.K_F11: 'delegate', pygame.K_F12: 'release',
}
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
        self.staff_preview=None
        self.pressed = None
        self.focused = False
        self.request = ''
        self.composition = ''
        self.replace_request=False
        self.font = get_font('arial', 14)
        self.heading = get_font('arial', 19, bold=True)
        path = match_font('microsoftyahei') or match_font('notosanscjksc')
        self.request_font = load_optional_font(path,14) or self.font

    def cancel_pointer(self):
        self.pressed = None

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
        return pygame.Rect(rect.x+10,rect.y+204,max(1,rect.w-20),28)


    def layout(self, viewport):
        width = min(440, max(1, viewport.width - 20))
        height = min(460 if self.staff_view else 400, max(1, viewport.height - 20))
        rect = pygame.Rect(viewport.x + 10, viewport.y + 10, width, height)
        buttons = {}
        if self.staff_view:
            buttons['budget_size']=pygame.Rect(rect.right-134,rect.y+7,124,25)
            button_w=max(1,(width-30)//2)
            for i,action in enumerate(('council_toggle','council_budget','council_doctrine','council_ops','staff_refresh','staff_back')):
                buttons[action]=pygame.Rect(rect.x+10+(i%2)*(button_w+10),
                    rect.bottom-106+(i//2)*32,button_w,28)
            return rect,buttons
        buttons['staff']=pygame.Rect(rect.right-119,rect.y+7,109,25)
        # Two columns; retain room for status, squad tabs and request input above.
        button_h = min(27, max(1, (height-10)//5))
        button_w = max(1, (width-30)//2)
        rows=(len(BUTTONS)+1)//2
        for i, (action, _) in enumerate(BUTTONS):
            buttons[action] = pygame.Rect(rect.x + 10 + (i%2)*(button_w+10),
                rect.bottom - 10 - rows*(button_h+4) + (i//2)*(button_h+4),
                button_w, button_h)
        tab_width=max(1,(width-26)//4)
        for i in range(4):
            buttons[f'squad_{i}']=pygame.Rect(rect.x+10+i*(tab_width+2),rect.y+169,tab_width,29)
        return rect, buttons

    def hint_rect(self, viewport):
        width=min(254,max(1,viewport.width-20))
        return pygame.Rect(viewport.right-width-8,viewport.y+6,width,24)

    def contains(self, pos, viewport):
        return (self.layout(viewport)[0] if self.open else self.hint_rect(viewport)).collidepoint(pos)

    def event(self, event, viewport):
        """Return (consumed, action); buttons commit only on matching release."""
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
        if self.open:
            rect, buttons = self.layout(viewport)
        else:
            rect = self.hint_rect(viewport)
            buttons = {'toggle':rect}
        inside = rect.collidepoint(event.pos)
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
        if not action or not self.enabled(action, controller):
            return
        if action in ('staff','staff_back'):
            self.blur()
            self.staff_view=action=='staff'
            if self.staff_view:
                self.staff_preview=controller.staff_preview()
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
            self.open = not self.open
            self.staff_view=False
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
        x,y,w=rect.x+10,rect.y+8,max(1,rect.w-20)
        self._text(surface,'COMMAND STAFF',x,y,max(1,w-130),(170,234,236),font=self.heading)
        self._text(surface,('ACTIVE' if staff['enabled'] else 'OFF / ADVISORY PREVIEW')+
                   '  |  '+report['objective']+f"  |  Cycle {staff['cycles']}",x,y+27,w,(95,210,193))
        self._text(surface,f"Budget {staff['budget']} CR  |  Committed {staff['committed']} CR  |  Reserve {CREDIT_RESERVE}",
                   x,y+48,w,(190,210,218))
        for i,r in enumerate(report['officers']):
            top=y+77+i*43
            self._text(surface,r['officer'].upper()+'  /  '+r['priority'],x,top,w,(170,234,236))
            self._text(surface,r['message'],x,top+17,w,(190,210,218),lines=1)
        assigned=', '.join(f'{k}: {v}' for k,v in report['assignments'].items()) or 'No AUTO squads'
        self._text(surface,assigned,x,y+253,w,(162,204,197),lines=2)
        detail=staff['latest'] if staff['enabled'] else 'AUTO role rests until council is enabled.'
        self._text(surface,detail,x,y+289,w,(162,185,196),lines=1)
        ops=controller.operations.summary()
        self._text(surface,f"Logistics: {'ON' if ops['enabled'] else 'OFF'} | Placed {ops['placed']} | Joined {ops['reinforced']}",
                   x,y+311,w,(170,234,236))
        labels={'council_toggle':'DISABLE COUNCIL' if staff['enabled'] else 'ENABLE COUNCIL',
                'council_budget':'REVOKE BUDGET' if staff['budget'] else f"GRANT {staff['budget_limit']} CR",
                'council_doctrine':'DOCTRINE: '+staff['doctrine'].upper(),
                'council_ops':'STOP LOGISTICS' if ops['enabled'] else 'ALLOW LOGISTICS',
                'staff_refresh':'AUTO UPDATE / 5S' if staff['enabled'] else 'REFRESH REPORT','staff_back':'BACK TO COMMAND'}
        labels['budget_size']=f"LIMIT {staff['budget_limit']} CR"
        for action,label in labels.items():
            self._button(surface,buttons[action],label,self.enabled(action,controller))

    def draw(self, surface, viewport, controller):
        previous = surface.get_clip()
        surface.set_clip(previous.clip(viewport))
        try:
            if not self.open:
                label = 'F7  CO-COMMANDER'
                if controller.delegated:
                    label += f'  |  {len(controller.delegated)} delegated'
                r = self.hint_rect(viewport)
                pygame.draw.rect(surface, (15, 29, 40), r, border_radius=3)
                pygame.draw.rect(surface, (68, 134, 148), r, 1, border_radius=3)
                self._text(surface,label,r.x+6,r.y+4,max(1,r.w-12),(180,225,232))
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
            self._text(surface, controller.source or ('STRATEGY: '+controller.outlook['phase'].upper() if controller.outlook else 'LOCAL / OPTIONAL LLM'), x, y+48,
                       width, (95, 210, 193))
            self._text(surface, controller.proposal.label if controller.proposal else controller.status,
                       x, y+68, width, (240, 244, 246), lines=2)
            if controller.proposal:
                self._text(surface, controller.reason, x, y+104, width, (190, 210, 218), lines=2)
                self._text(surface, controller.status, x, y+139, width, (131, 186, 197), lines=1)
            else:
                self._text(surface, controller.reason or 'Type a request, or use F8/F9 for a general plan.',
                           x, y+104, width, (162, 185, 196), lines=3)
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
                self._text(surface,info,x,y+238,width,(162,204,197))
            else:
                self._text(surface,'Reselect units to reclaim manual control.',x,y+238,width,(162,185,196))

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
