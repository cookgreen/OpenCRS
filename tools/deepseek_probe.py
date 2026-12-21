"""Explicit, one-request DeepSeek smoke test. Never writes or prints credentials.

Run: python -m tools.deepseek_probe --live
Set DEEPSEEK_API_KEY in the process environment or enter it at the hidden prompt.
This sends only the synthetic fictional RTS scenario below, not local game data.
"""
import argparse
import getpass
import json
import os
import sys
from time import perf_counter
from urllib.error import HTTPError, URLError

from game.world.llm_commander import DEEPSEEK_MODEL, DEEPSEEK_URL, request_plan


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live',action='store_true',help='Explicitly authorize one potentially billed request')
    p.add_argument('--model',default=DEEPSEEK_MODEL)
    a=p.parse_args()
    if not a.live:
        p.error('No request sent; supply --live to run one real provider call.')
    key=os.environ.get('DEEPSEEK_API_KEY') or os.environ.get('OPENCRS_LLM_API_KEY')
    if not key:
        if not sys.stdin.isatty():
            p.error('Set DEEPSEEK_API_KEY in the process environment, or use a trusted interactive terminal.')
        key=getpass.getpass('DeepSeek API key (hidden): ').strip()
    if not key:
        p.error('No key supplied.')
    summary={'game':'OpenCRS fictional RTS smoke test','player_request':'Give an economy and scouting recommendation.',
             'own_units':4,'credits':3500,'power_ok':True,
             'choices':[{'id':'observe','label':'Review visible information'},
                        {'id':'scout','label':'Explore unknown map cells'},
                        {'id':'queue_refinery','label':'Request a refinery'}]}
    start=perf_counter()
    try:
        result=request_plan(summary,url=DEEPSEEK_URL,model=a.model,key=key,provider='deepseek')
    except HTTPError as exc:
        print(json.dumps({'status':'http_error','http_status':exc.code,'model':a.model}))
        return 1
    except (URLError,TimeoutError):
        print(json.dumps({'status':'connection_failed','model':a.model}))
        return 1
    except (ValueError,KeyError,TypeError):
        print(json.dumps({'status':'invalid_configuration_or_response','model':a.model}))
        return 1
    finally:
        del key
    print(json.dumps({'status':'validated_live_response','model':a.model,
                      'elapsed_ms':round((perf_counter()-start)*1000),
                      'proposal':result,'executed':False},ensure_ascii=False))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
