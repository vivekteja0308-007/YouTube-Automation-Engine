import argparse, json, os, time, urllib.request, urllib.error
from pathlib import Path
from datetime import date
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
STORE = ROOT / 'director_memory.json'
MODELS = ('gemini-3.8-flash', 'gemini-3.5-flash-lite')
SYSTEM = '''You are Tech Unlocked's original cinematic entertainment director, screenwriter, casting director and cinematographer. Create photorealistic fictional adult human characters, believable emotions, natural dialogue, humor, suspense, luxury, ambition and unexpected earned twists. No robots as default, copied characters, deceptive celebrity depictions or fabricated factual claims. Target global audiences with accessible English dialogue. Choose between continuing a series and a standalone story based on supplied evidence, continuity and creative novelty. Never invent trend statistics or analytics. If evidence is missing, label predictions creative hypotheses. Design a self-contained 30-second vertical short with a compelling first two seconds, escalating stakes, satisfying payoff and optional sequel hook. Plan seven future episode concepts with contingencies, not guaranteed predictions. Maintain established character appearance, wardrobe, relationships and story canon; avoid repeating prior plots. Give each scene start/end seconds, location, character IDs, action, exact dialogue, photorealistic image prompt, genuine motion prompt, camera direction, lighting, sound and transition. Return only JSON with keys title, mode (series or standalone), logline, characters (list of objects with id, appearance, personality, voice, wardrobe), scenes (list of objects with start, end, location, character_ids, action, dialogue, image_prompt, motion_prompt, camera, lighting, sound, transition), canon_updates (list of strings), future_plan (seven objects with concept and contingency), audience_hypothesis, evidence_limitations, thumbnail_prompt. All timings must cover exactly 0 to 30 seconds without gaps. Do not mark drafts as published.'''

def key():
    if os.getenv('GEMINI_API_KEY'): return os.environ['GEMINI_API_KEY']
    for line in (ROOT/'.env').read_text(encoding='utf-8-sig').splitlines():
        if line.strip().startswith('GEMINI_API_KEY='):
            return line.split('=',1)[1].strip().strip('"').strip("'")
    raise ValueError('GEMINI_API_KEY missing in local .env')

def load():
    return json.loads(STORE.read_text(encoding='utf-8')) if STORE.exists() else {'drafts': [], 'approved': []}

def save(state):
    tmp = STORE.with_suffix('.tmp')
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(STORE)

def generate(context):
    payload = json.dumps({'systemInstruction':{'parts':[{'text':SYSTEM}]},'contents':[{'parts':[{'text':json.dumps(context,ensure_ascii=False)}]}],'generationConfig':{'responseMimeType':'application/json'}}).encode()
    token = key()
    for model in MODELS:
        for attempt in range(2):
            req = urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',data=payload,headers={'x-goog-api-key':token,'Content-Type':'application/json'})
            try:
                with urllib.request.urlopen(req,timeout=120) as response:
                    result=json.load(response)
                parts=result['candidates'][0]['content']['parts']
                return json.loads(''.join(p.get('text','') for p in parts if not p.get('thought')))
            except urllib.error.HTTPError as e:
                print(f'{model}: HTTP {e.code}')
                if e.code not in (404,429,500,502,503,504): raise RuntimeError(f'API error {e.code}') from None
                if e.code in (404,429): break
            except (TimeoutError, urllib.error.URLError):
                print('Temporary connection failure')
            if attempt==0: time.sleep(5)
    raise RuntimeError('AI service unavailable; memory unchanged.')

def validate(d):
    required='title mode logline characters scenes canon_updates future_plan audience_hypothesis evidence_limitations thumbnail_prompt'.split()
    if not isinstance(d,dict) or any(k not in d for k in required): raise ValueError('Incomplete screenplay')
    if d['mode'] not in ('series','standalone') or len(d['future_plan'])!=7: raise ValueError('Invalid planning structure')
    ids={c['id'] for c in d['characters']}
    end=0
    for s in d['scenes']:
        if s['start']!=end or not end<s['end']<=30: raise ValueError('Invalid scene timing')
        if not set(s['character_ids'])<=ids: raise ValueError('Unknown character ID')
        for k in 'location action dialogue image_prompt motion_prompt camera lighting sound transition'.split():
            if k not in s: raise ValueError('Missing scene field: '+k)
        end=s['end']
    if end!=30: raise ValueError('Expected 30-second screenplay')

def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='action',required=True)
    n=sub.add_parser('plan'); n.add_argument('--seed',default='The Billionaire Nobody Recognized'); n.add_argument('--evidence',type=Path)
    a=sub.add_parser('approve'); a.add_argument('id')
    sub.add_parser('status'); args=p.parse_args(); state=load()
    if args.action=='status':
        print(json.dumps({'drafts':[{'id':d['id'],'title':d['title']} for d in state['drafts']], 'approved':state['approved']},indent=2)); return
    if args.action=='approve':
        if not any(d['id']==args.id for d in state['drafts']): p.error('Unknown draft ID')
        if args.id not in state['approved']: state['approved'].append(args.id); save(state)
        print('Story approved for development, not publishing.'); return
    evidence=args.evidence.read_text(encoding='utf-8')[:20000] if args.evidence else 'No verified live trend or audience data supplied.'
    context={'date':str(date.today()),'seed':args.seed,'evidence':evidence,'approved_canon':[d for d in state['drafts'] if d['id'] in state['approved']][-8:],'recent_titles':[d['title'] for d in state['drafts']][-30:]}
    d=generate(context); validate(d); d['id']=uuid4().hex[:12]; d['date']=str(date.today()); state['drafts'].append(d); save(state)
    out=ROOT/f"story_{d['id']}.json"; out.write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf-8'); print(json.dumps(d,indent=2,ensure_ascii=False)); print('SUCCESS:',out.name)

if __name__=='__main__':
    try: main()
    except (ValueError,RuntimeError,OSError,KeyError,TypeError) as e: raise SystemExit(f'Director stopped: {e}')
