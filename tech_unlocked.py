import argparse, json, os, re, shutil, subprocess, tempfile, urllib.request, urllib.error, wave
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent

def run(args):
    subprocess.run([str(x) for x in args], check=True)

def request(path, key, payload=None):
    req = urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/'+path, data=None if payload is None else json.dumps(payload).encode(), headers={'x-goog-api-key':key,'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'Gemini HTTP {exc.code}; check API access or quota.') from None

def generate(topic):
    key = os.getenv('GEMINI_API_KEY','')
    if not key:
        for line in (ROOT/'.env').read_text(encoding='utf-8-sig').splitlines():
            if line.startswith('GEMINI_API_KEY='):
                key = line.split('=',1)[1].strip().strip('"\'')
    if not key or key == 'your_actual_api_key':
        raise RuntimeError('Set your key locally in .env')
    models = request('models?pageSize=100',key)['models']
    names = [m['name'] for m in models if 'generateContent' in m.get('supportedGenerationMethods',[]) and 'flash' in m['name'] and not any(x in m['name'] for x in ('preview','image','audio','tts','live','experimental'))]
    if not names: raise RuntimeError('No compatible Gemini Flash model found.')
    model = next((n for n in names if n.endswith('gemini-2.5-flash')),names[0])
    prompt = ('Create an original English educational YouTube Short for Tech Unlocked. Topic: '+topic+'. Return JSON with title, description, hashtags (array), scenes (array of 4 objects each with heading of at most 5 words and narration of 12-22 words). Avoid unverified claims, prices, invented statistics and promises. Explain a concrete useful technique. Do not claim to have researched the web.')
    result = request(model+':generateContent',key,{'contents':[{'parts':[{'text':prompt}]}],'generationConfig':{'responseMimeType':'application/json'}})
    return json.loads(result['candidates'][0]['content']['parts'][0]['text'])

def speak(text, target):
    if os.name == 'nt':
        env = os.environ.copy(); env['TU_TEXT']=text; env['TU_WAV']=str(target)
        script = 'Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; try {$s.SetOutputToWaveFile($env:TU_WAV); $s.Speak($env:TU_TEXT)} finally {$s.Dispose()}'
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],env=env,check=True)
    else:
        run(['espeak','-w',target,text])

def ass_text(text):
    return str(text).replace('\\','/').replace('{','(').replace('}',')').replace('\n',' ')

def render(data, out, demo=False):
    import textwrap
    scenes = data['scenes']
    if not isinstance(scenes,list) or not 2 <= len(scenes) <= 6: raise ValueError('Invalid scene count')
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp); clips=[]
        for i,scene in enumerate(scenes):
            narration=str(scene['narration']).strip(); heading=str(scene['heading']).strip()
            if not narration or len(narration)>300 or not heading or len(heading)>80: raise ValueError('Invalid scene text')
            wav=work/f'{i}.wav'; speak(narration,wav)
            with wave.open(str(wav)) as w: duration=w.getnframes()/w.getframerate()
            duration+=0.35
            def stamp(t):
                cs=round(t*100); return f'{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}'
            end=stamp(duration)
            header='''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Brand,Arial,46,&H00FFFFFF,&H00FFFFFF,&H00101010,&H00000000,-1,0,0,0,100,100,2,0,1,0,0,8,80,80,150,1
Style: Head,Arial,100,&H00FFFFFF,&H00FFFFFF,&H00101010,&H00000000,-1,0,0,0,100,100,0,0,1,1,0,5,100,100,0,1
Style: Caption,Arial,58,&H00FFFFFF,&H00FFFFFF,&H00101010,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,100,100,330,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
            def line(start,stop,style,txt): return f'Dialogue: 0,{start},{stop},{style},,0,0,0,,{txt}\n'
            ass=header+line('0:00:00.00',end,'Brand',f'TECH UNLOCKED  /  {i+1:02}')+line('0:00:00.00',end,'Head',r'\N'.join(textwrap.wrap(ass_text(heading.upper()),15)))
            words=ass_text(narration).split(); chunks=[' '.join(words[j:j+5]) for j in range(0,len(words),5)]
            for j,chunk in enumerate(chunks): ass+=line(stamp(duration*j/len(chunks)),stamp(duration*(j+1)/len(chunks)),'Caption',chunk)
            (work/'scene.ass').write_text(ass,encoding='utf-8')
            clip=work/f'{i}.mp4'; clips.append(clip)
            vf="drawbox=x=80:y=380:w=920:h=6:color=0x42E8D0:t=fill,drawbox=x=80:y=1400:w=920:h=4:color=0x42E8D0:t=fill,ass=scene.ass"
            cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','color=c=0x101C30:s=1080x1920:r=30','-i',str(wav),'-vf',vf,'-af','apad','-t',str(duration),'-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','1',str(clip)]
            subprocess.run(cmd,cwd=work,check=True)
        (work/'concat.txt').write_text(''.join(f"file '{p.name}'\n" for p in clips),encoding='utf-8')
        run(['ffmpeg','-hide_banner','-loglevel','error','-f','concat','-safe','0','-i',work/'concat.txt','-c','copy','-movflags','+faststart',out/'short.mp4'])
    (out/'metadata.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Review required:',out/'short.mp4')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--topic',default='How to turn your own notes into a practice quiz with AI'); p.add_argument('--demo',action='store_true'); args=p.parse_args()
    if not shutil.which('ffmpeg'): raise RuntimeError('FFmpeg not found on PATH')
    data={'title':'Study smarter with AI','description':'Demo only','hashtags':['AI','StudyTips'],'scenes':[{'heading':'Start with notes','narration':'Use your own notes to create a practice quiz.'},{'heading':'Check the answers','narration':'Compare each answer with your original study material.'}]} if args.demo else generate(args.topic)
    render(data,ROOT/'output'/datetime.now().strftime('%Y%m%d_%H%M%S_%f'),args.demo)

if __name__=='__main__':
    try: main()
    except Exception as exc: raise SystemExit(f'Engine stopped: {exc}')
