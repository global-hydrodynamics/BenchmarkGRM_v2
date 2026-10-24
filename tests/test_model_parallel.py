"""Focused annual parallel wrapper checks using small synthetic data only."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from netCDF4 import Dataset
import numpy as np
import pytest
from test_model_conversion import make_input, make_wrapper, converter

WRAPPERS = ['s01-convert_grads_to_netcdf.sh', 't02-convert_grads_to_netcdf.sh']


def setting(wrapper, name, value):
    text, count = re.subn(rf'^{name}=.*$', lambda _: f'{name}={value}', wrapper.read_text(), count=1, flags=re.MULTILINE)
    assert count == 1
    wrapper.write_text(text)


@pytest.mark.parametrize('wrapper_name', WRAPPERS)
def test_parallel_annual_outputs_equal_sequential_converter_and_no_overwrite(tmp_path, wrapper_name):
    ctl, _ = make_input(tmp_path, start='00Z31dec1999', steps=3, template=True, names=('var',))
    wrapper, out = make_wrapper(tmp_path, ctl, wrapper_name=wrapper_name)
    setting(wrapper, 'YEARS', '(1999 2000)')
    setting(wrapper, 'MAX_JOBS', '2')
    source = converter.read_ctl(wrapper.parent/'synthetic_bin/experiment/outflw.ctl')
    expected = converter.convert(source, [1999,2000], 'outflw', tmp_path/'reference',
                                 time_convention='ctl', compression=1)
    result = subprocess.run(['/bin/bash', str(wrapper)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    for reference in expected:
        with Dataset(reference) as a, Dataset(out/reference.name) as b:
            assert set(a.variables) == set(b.variables)
            for name in a.variables:
                np.testing.assert_array_equal(a[name][:], b[name][:])
                assert a[name].__dict__ == b[name].__dict__
            assert a.__dict__ == b.__dict__
    before = {p.name:p.read_bytes() for p in out.iterdir()}
    rerun = subprocess.run(['/bin/bash', str(wrapper)], cwd=tmp_path, capture_output=True, text=True)
    assert rerun.returncode != 0 and 'Output exists' in rerun.stderr
    assert {p.name:p.read_bytes() for p in out.iterdir()} == before
    assert not list(out.glob('*.partial'))


def instrumented_wrapper(tmp_path, wrapper_name):
    ctl, _ = make_input(tmp_path, names=('var',))
    wrapper, out = make_wrapper(tmp_path, ctl, wrapper_name=wrapper_name)
    setting(wrapper, 'YEARS', '(2000 2001 2002 2003)')
    setting(wrapper, 'MAX_JOBS', '2')
    proxy = tmp_path/'record workers.py'
    proxy.write_text('''#!'''+sys.executable+'''
import fcntl,json,os,sys,time
if '--inspect' in sys.argv:sys.exit(0)
year=sys.argv[sys.argv.index('--years')+1]
path=os.environ['TEST_STATE']
def record(start):
 with open(path,'a+') as f:
  fcntl.flock(f,fcntl.LOCK_EX);f.seek(0)
  s=json.load(f) if f.read(1) else dict(active=0,peak=0,started=[],finished=[])
  # Reload from the beginning when state exists.
  if s is not None:pass
'''.replace("s=json.load(f) if f.read(1) else dict(active=0,peak=0,started=[],finished=[])",
"text=f.read();s=json.loads(text) if text else dict(active=0,peak=0,started=[],finished=[])")+'''
  s['active']+=1 if start else -1
  s['peak']=max(s['peak'],s['active'])
  s['started' if start else 'finished'].append(year)
  f.seek(0);f.truncate();json.dump(s,f);f.flush()
record(True)
time.sleep(0.25)
record(False)
sys.exit(7 if os.environ.get('TEST_FAIL_YEAR')==year else 0)
''')
    proxy.chmod(0o755)
    setting(wrapper, 'PYTHON', '"'+str(proxy)+'"')
    env = dict(os.environ, TEST_STATE=str(tmp_path/'state.json'))
    return wrapper, env


@pytest.mark.parametrize('wrapper_name', WRAPPERS)
@pytest.mark.parametrize('failure', [False, True])
def test_concurrency_limit_and_waiting_on_worker_failure(tmp_path, wrapper_name, failure):
    wrapper, env = instrumented_wrapper(tmp_path, wrapper_name)
    if failure:
        env['TEST_FAIL_YEAR'] = '2001'
    result = subprocess.run(['/bin/bash',str(wrapper)],cwd=tmp_path,env=env,capture_output=True,text=True)
    state = json.loads(Path(env['TEST_STATE']).read_text())
    assert state['peak'] == 2 and state['active'] == 0
    expected = ['2000','2001'] if failure else ['2000','2001','2002','2003']
    assert sorted(state['started']) == sorted(state['finished']) == expected
    assert (result.returncode != 0) == failure
    if failure:
        assert 'Conversion failed for year 2001' in result.stderr
        assert 'All requested conversions completed.' not in result.stdout


@pytest.mark.parametrize('years,jobs', [('()', '2'), ('(2000 2000)','2'), ('(2000-2001)','2'), ('(2000)','0')])
def test_invalid_year_or_job_settings_fail_before_workers(tmp_path, years, jobs):
    wrapper, env = instrumented_wrapper(tmp_path, WRAPPERS[0])
    setting(wrapper, 'YEARS', years)
    setting(wrapper, 'MAX_JOBS', jobs)
    result = subprocess.run(['/bin/bash',str(wrapper)],cwd=tmp_path,env=env,capture_output=True,text=True)
    assert result.returncode != 0 and 'ERROR:' in result.stderr
    assert not Path(env['TEST_STATE']).exists()
