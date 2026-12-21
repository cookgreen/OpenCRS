"""Small offline intent recognizer; arbitrary language is handled only by an opt-in model."""
import re

MAX_REQUEST = 240
INTENTS = {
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
    if 'economy' in matches and 'produce' in matches:
        matches.remove('produce')
    return matches[0] if len(matches)==1 else 'unknown'
