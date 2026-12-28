"""Run only the locally staged command selected by the user."""
import json,os,runpy,sys,site,wave
from pathlib import Path
root=Path(sys.argv[1]).resolve()
cfg=json.loads((root/'tools.json').read_text('utf8'))
action=sys.argv[2]
def staged(path):
    p=Path(path).resolve()
    if not p.is_relative_to(root):raise ValueError('Invalid package directory')
    return str(p)
if action=='hermes':
    src,packages=map(staged,cfg['hermes'])
    endpoint=json.loads((root/'bridge.json').read_text('utf8'))
    os.environ.update(HERMES_HOME=str(root/'hermes'),OPENAI_BASE_URL=endpoint['endpoint'],OPENAI_API_KEY=endpoint['token'],HF_HUB_OFFLINE='1',NO_PROXY='127.0.0.1,localhost',DO_NOT_TRACK='1')
    os.chdir(root);sys.path.append(packages);sys.path.insert(0,src)
    sys.argv=['hermes','chat','--toolsets','todo,clarify',*sys.argv[3:]]
    runpy.run_module('hermes_cli.main',run_name='__main__')
elif action in ('voice','voice-test'):
    sys.path.append(staged(cfg['voice'][1]))
    from pywhispercpp.model import Model
    import numpy as np
    if action=='voice':
        with wave.open(sys.argv[3],'rb') as w:arr=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').astype(np.float32)/32768.
        weights=Path(cfg['weights']['whisper'][0])
        if not weights.is_file():raise ValueError('Missing voice model')
        m=Model(str(weights),language='auto',print_progress=False,print_realtime=False)
        Path(sys.argv[4]).write_text(' '.join(s.text for s in m.transcribe(arr)),encoding='utf8')
else:raise SystemExit(2)
