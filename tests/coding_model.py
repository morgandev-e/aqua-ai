"""One no-network synthesis probe. A rejected draft is a failed quality trial."""
from unittest.mock import patch
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from runtime import LocalModel, Runtime, Store

rt = Runtime(Store(':memory:'), LocalModel(sys.argv[1]))
with patch('coding.formula',return_value=None):
    key = rt.start('Write Python to triple a number. Tests: scale(4) == 12, scale(-1) == -3')
while key in rt.active:
    time.sleep(.01)
run = rt.snapshot(key)
print('Synthesis:', run['state'], run['ms'], 'ms, calls', run['model_calls'])
print('Steps:', list(run['tasks']))
print('Verified result:', '2 supplied examples passed' in run.get('result', ''))
assert run['model_calls']<=2
if run['state']=='complete':
    assert '2 supplied examples passed' in run['result']
else:
    assert 'result' not in run
