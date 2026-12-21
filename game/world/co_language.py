"""Small offline intent recognizer; arbitrary language is handled only by an opt-in model."""
import re

MAX_REQUEST = 240
INTENTS = {
    'council': ('council', 'staff', '参谋部', '参谋', '指挥部'),
    'ally': ('ally', 'teammate', '盟友', '友军'),
    'strategy': ('strategy', 'strategic', '战略', '全局规划'),
    'report': ('report', 'status', 'briefing', '状况', '战况', '汇报', '简报', '情况'),
    'defend': ('defend', 'protect', 'guard', '防御', '防守', '保护基地', '守家'),
    'attack': ('attack', 'engage', 'assault', '进攻', '攻击', '突击'),
    'hold': ('hold', 'halt', 'stop', '待命', '停止', '停火'),
    'produce': ('produce', 'build', 'reinforce', 'train', '生产', '建造', '招募', '增援'),
    'economy': ('economy', 'power', 'ore', 'credits', 'refinery', 'harvester', '经济', '电力', '矿场', '资金', '采矿'),
    'scout': ('scout', 'recon', 'explore', '侦察', '探索', '侦查'),
}


def clean_request(value):
    if not isinstance(value, str):
        return ''
    return ' '.join(''.join(c for c in value[:MAX_REQUEST] if c.isprintable()).split())


def recognize(value):
    """A deterministic, intentionally limited classifier, not a command interpreter."""
    value = clean_request(value).casefold()
    if not value:
        return 'auto'
    matches = []
    for intent, words in INTENTS.items():
        for word in words:
            if (re.search(r'\b'+re.escape(word)+r'\b',value) if word.isascii() else word in value):
                matches.append(intent)
                break
    # Negation, competing action intents, or unknown wording require clarification.
    if re.search(r"\b(?:not|don't|never|no)\b",value) or any(x in value for x in ('不要','别','不许')):
        return 'unknown'
    if 'council' in matches and 'report' in matches: matches.remove('report')
    if 'ally' in matches and 'defend' in matches: matches.remove('defend')
    if 'ally' in matches and 'report' in matches: matches.remove('ally')
    if 'economy' in matches and 'produce' in matches:
        matches.remove('produce')
    return matches[0] if len(matches)==1 else 'unknown'

# Specific production requests select an offered type; unknown identifiers
# cannot become direct production commands.
PRODUCTION_WORDS={
    'power':('power','power plant','电厂','发电','电力'),
    'refinery':('refinery','矿场','精炼厂'),
    'barracks':('barracks','兵营'),
    'factory':('factory','war factory','战车工厂','工厂'),
    'radar':('radar','雷达'),
    'infantry':('infantry','rifle','步兵'),
    'tank':('tank','tanks','坦克','战车'),
    'harvester':('harvester','harvesters','矿车','采矿车'),
}

def production_mentions(value):
    text=clean_request(value).casefold()
    spans=[]
    for key,words in PRODUCTION_WORDS.items():
        for w in words:
            pattern=r'\b'+re.escape(w)+r'\b' if w.isascii() else re.escape(w)
            spans.extend((m.start(),m.end(),key) for m in re.finditer(pattern,text))
    chosen=[]
    for start,end,key in sorted(spans,key=lambda row:(-(row[1]-row[0]),row[0])):
        if not any(start<a_end and end>a_start for a_start,a_end,_ in chosen):
            chosen.append((start,end,key))
    return tuple(dict.fromkeys(k for _,_,k in sorted(chosen)))

def preferred_production(value):
    found=production_mentions(value)
    return found[0] if len(found)==1 else None
