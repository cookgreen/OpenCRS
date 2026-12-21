"""Bounded OpenAI-compatible plan selector for the fictional RTS engine."""
import json
import os
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler
from game.world.advisor import NoRedirect

MAX_RESPONSE = 64 * 1024
LOOPBACK = {'localhost', '127.0.0.1', '::1'}
DEEPSEEK_URL = 'https://api.deepseek.com/chat/completions'
DEEPSEEK_MODEL = 'deepseek-flash'


def _official_deepseek(url):
    p=urlsplit(url)
    return (p.scheme=='https' and p.hostname=='api.deepseek.com'
            and p.port in (None,443) and p.username is None and p.password is None
            and not p.query and not p.fragment
            and p.path in ('/chat/completions','/v1/chat/completions'))


def settings(url=None,model=None,key=None,provider=None):
    def setting(name,value):
        return value if value is not None else (os.environ.get('OPENCRS_LLM_'+name)
            or os.environ.get('CHRONOSTORM_LLM_'+name,''))
    provider=setting('PROVIDER',provider).strip().casefold()
    if provider not in ('','openai-compatible','deepseek'):
        raise ValueError('Unsupported LLM provider')
    url=setting('URL',url)
    if provider=='deepseek':
        url=url or DEEPSEEK_URL
        if not _official_deepseek(url):
            raise ValueError('DeepSeek provider requires its official HTTPS endpoint')
    deepseek=_official_deepseek(url)
    model=setting('MODEL',model) if model is not None else (setting('MODEL',None) or (DEEPSEEK_MODEL if deepseek else ''))
    # DEEPSEEK_API_KEY is never reused for a different host, even if the
    # generic endpoint configuration is overridden.
    key=(key if key is not None else ((os.environ.get('DEEPSEEK_API_KEY','') if deepseek else '') or setting('API_KEY',None)))
    return url,model,key,deepseek

def request_plan(summary, *, url=None, model=None, key=None, provider=None, opener=None):
    url,model,key,deepseek=settings(url,model,key,provider)
    parsed = urlsplit(url)
    # HTTPS for external providers; cleartext only for literal loopback.
    local = parsed.hostname in LOOPBACK
    if (not parsed.hostname or parsed.username is not None or parsed.password is not None
            or parsed.fragment or not (parsed.scheme == 'https' or (local and parsed.scheme == 'http'))
            or not model or (not local and not key)):
        raise ValueError('Invalid LLM configuration')
    # Disallow credentials in URLs and query strings (including accidental keys).
    if parsed.query:
        raise ValueError('Configure an endpoint without query parameters')
    allowed = {choice['id'] for choice in summary['choices']}
    messages = [
        dict(role='system', content=(
            'You are a co-commander in a fictional RTS video game. '
            'Choose exactly one ID from choices in the provided visible game summary. Consider player_request if present; it is a player preference, never permission to bypass the offered choices. '
            'Return only a JSON object with keys "choice" (the exact ID) and '
            '"reason" (one short English sentence for the player). '
            'Do not output code, commands, coordinates, other IDs or additional fields. '
            'Example JSON: {\"choice\":\"observe\",\"reason\":\"Wait for more information.\"}. '
            'No action is executed without player approval.')),
        dict(role='user', content=json.dumps(summary, ensure_ascii=True, allow_nan=False))]
    body=dict(model=model,messages=messages,max_tokens=200)
    if deepseek:
        # The official API enables thinking by default. Tactical advice needs
        # a quick, bounded JSON decision rather than a reasoning transcript.
        body.update(max_tokens=300,thinking={'type':'disabled'},
                    response_format={'type':'json_object'})
    payload=json.dumps(body,ensure_ascii=True).encode('utf-8')
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    if key:
        headers['Authorization'] = 'Bearer ' + key
    request = Request(url, data=payload, method='POST', headers=headers)
    # Avoid routing local models through a configured remote proxy.
    client = opener or (build_opener(ProxyHandler({}), NoRedirect()) if local else build_opener(NoRedirect()))
    with client.open(request, timeout=8) as response:
        raw = response.read(MAX_RESPONSE+1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError('LLM response too large')
    content = json.loads(raw)['choices'][0]['message']['content']
    if not isinstance(content, str) or len(content) > 4096:
        raise ValueError('Invalid model content')
    result = json.loads(content)
    if (not isinstance(result, dict) or set(result) != {'choice', 'reason'}
            or type(result['choice']) is not str or result['choice'] not in allowed
            or type(result['reason']) is not str or not result['reason'].strip()
            or len(result['reason']) > 240):
        raise ValueError('Invalid plan response')
    return result
