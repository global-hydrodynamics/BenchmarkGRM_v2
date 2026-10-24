"""Phase 1 progress, exclusive profiling, sparse reader lifetime and wrapper jobs."""
from collections import Counter
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

from test_matchup_grads import fixture
from test_matchup_extraction import extractor, output_snapshot

REPO = Path(__file__).resolve().parents[1]


class Clock:
    now = 0.
    def __call__(self):
        return self.now


def test_progress_rate_limit_eta_forced_year_completion_and_flush(monkeypatch):
    clock = Clock()
    class Output(io.StringIO):
        flushes = 0
        def flush(self):
            self.flushes += 1
    stream = Output()
    monkeypatch.setattr(sys, 'stdout', stream)
    reporter = extractor.ProgressReporter('experiment', 'Gauge', 'grads', {1999:64,2000:64},
                                           6000, 5900, 10., 0., clock=clock)
    clock.now = .2; reporter.advance(1999,16)
    clock.now = 2.; reporter.advance(1999,16)
    assert 'Overall:' not in stream.getvalue()
    clock.now = 11.; reporter.advance(1999,16)
    clock.now = 12.; reporter.advance(1999,16)  # forced completion despite interval
    clock.now = 12.2; reporter.advance(2000,32)
    clock.now = 13.; reporter.advance(2000,32)
    lines = [line for line in stream.getvalue().splitlines() if 'Overall:' in line]
    assert len(lines) == 3
    assert '[1999] 48/64 days (75.0%)' in lines[0] and 'ETA: 18.3 s' in lines[0]
    assert '64/128 (50.0%)' in lines[1]
    assert '[2000] 64/64 days (100.0%)' in lines[2] and '128/128 (100.0%)' in lines[2]
    assert lines[2].endswith('ETA: 0.0 s')
    assert all('[Gauge/experiment]' in line for line in lines)
    assert '5900 allocated / 6000 requested' in stream.getvalue()
    assert stream.flushes >= 4


def test_eta_warmup_avoids_early_estimate(capsys):
    clock=Clock()
    reporter=extractor.ProgressReporter('e','p','grads',{1990:100},1,1,.01,0.,clock=clock)
    clock.now=.02; reporter.advance(1990,1)
    assert 'ETA: warming up' in capsys.readouterr().out


@pytest.mark.parametrize('interval',[0,-1,float('nan'),float('inf')])
def test_invalid_progress_interval_fails_before_publication(tmp_path,interval):
    ctl,_,options=fixture(tmp_path)
    with pytest.raises(ValueError,match='progress-interval'):
        extractor.extract(**dict(options,model_format='grads',ctl=ctl.path,years=[1999,2000],
                                 time_convention='ctl',progress_interval=interval))
    assert not options['output_dir'].exists()


@pytest.mark.parametrize('template',[False,True])
def test_reader_lifetime_across_label_years_and_progress_timings(tmp_path,monkeypatch,capsys,template):
    ctl,_,options=fixture(tmp_path,template=template)
    instances=[]
    original=extractor.BinaryCellReader
    class Reader(original):
        def __init__(self):
            super().__init__();instances.append(self)
    monkeypatch.setattr(extractor,'BinaryCellReader',Reader)
    with pytest.warns(UserWarning,match='999'):
        extractor.extract(**dict(options,model_format='grads',ctl=ctl.path,years=[2000,1999],
                                 time_convention='cama-end',progress_interval=10000))
    reader,=instances
    assert reader.opens==reader.maps==(2 if template else 1)
    assert reader.stream is None and reader.mapping is None
    assert reader.max_window_bytes<=max(extractor.MAX_MAP_BYTES,ctl.nx*ctl.ny*4+4096)
    text=capsys.readouterr().out
    assert '[1999] 2/2 days (100.0%)' in text and '[2000] 62/62 days (100.0%)' in text
    assert text.count('Overall:')==2
    assert 'Total records: 64' in text and 'Completed 64 records in' in text
    stages={name:float(value) for name,value in re.findall(r'\] (\w+)\s+: ([0-9.]+)',text)}
    names=['preparation','extraction','netcdf','text','summary','other_publication']
    assert all(stages[name]>=0 for name in names)
    assert sum(stages[name] for name in names)==pytest.approx(stages['Total'],abs=4e-6)
    detail=re.search(r'source_read=([0-9.]+), station_mapping=([0-9.]+)',text)
    assert sum(map(float,detail.groups()))<=stages['extraction']+2e-6


def test_window_remaps_but_handle_is_reused_and_failure_closes_everything(tmp_path,monkeypatch):
    ctl,_,options=fixture(tmp_path,template=False)
    monkeypatch.setattr(extractor,'MAX_MAP_BYTES',128)
    instances=[]
    original=extractor.BinaryCellReader
    class Reader(original):
        def __init__(self):
            super().__init__();instances.append(self)
    monkeypatch.setattr(extractor,'BinaryCellReader',Reader)
    with pytest.warns(UserWarning):
        extractor.extract(**dict(options,model_format='grads',ctl=ctl.path,years=[1999,2000],time_convention='ctl'))
    reader=instances[-1]
    assert reader.opens==1 and reader.maps>1
    assert reader.max_window_bytes<=128+4096
    previous=output_snapshot(options['output_dir'])
    def fail(*args):
        raise OSError('synthetic sparse read failure')
    monkeypatch.setattr(Reader,'read',fail)
    with pytest.warns(UserWarning),pytest.raises(OSError,match='sparse read failure'):
        extractor.extract(**dict(options,model_format='grads',ctl=ctl.path,years=[1999,2000],
                                 time_convention='ctl',overwrite=True))
    assert output_snapshot(options['output_dir'])==previous
    assert all(r.stream is None and r.mapping is None for r in instances)
    assert not list(options['output_dir'].glob('.extract-*'))


def edit(wrapper,name,value):
    text,count=re.subn(rf'^{name}=.*$',lambda _:f'{name}={value}',wrapper.read_text(),count=1,flags=re.MULTILINE)
    assert count==1,name
    wrapper.write_text(text)


@pytest.mark.parametrize('wrapper_name',['s11-GRDC_dummy_extract.sh','t11-GRDC_2019_extract.sh'])
@pytest.mark.parametrize('jobs',[1,2])
@pytest.mark.parametrize('failure',[False,True])
def test_experiment_parallel_limit_and_failure_waiting(tmp_path,wrapper_name,jobs,failure):
    ctl,_,options=fixture(tmp_path/'synthetic input')
    repo=tmp_path/'project with spaces';(repo/'matchup').mkdir(parents=True)
    wrapper=repo/'matchup'/wrapper_name
    shutil.copyfile(REPO/'matchup'/wrapper_name,wrapper)
    proxy=tmp_path/'worker proxy.py'
    proxy.write_text('#!'+sys.executable+'''
import fcntl,json,sys,time
from pathlib import Path
args=sys.argv
experiment=args[args.index('--experiment')+1]
state=Path(__file__).with_name('state.json')
def record(start):
 with state.open('a+') as f:
  fcntl.flock(f,fcntl.LOCK_EX);f.seek(0);text=f.read()
  s=json.loads(text) if text else dict(active=0,peak=0,started=[],finished=[])
  s['active']+=1 if start else -1;s['peak']=max(s['peak'],s['active'])
  s['started' if start else 'finished'].append(experiment)
  f.seek(0);f.truncate();json.dump(s,f);f.flush()
record(True);time.sleep(.2);record(False)
sys.exit(7 if experiment=='bad' else 0)
''')
    proxy.chmod(0o755)
    experiments='good bad later' if failure else 'first second third'
    model_root=tmp_path/'models'
    for experiment in experiments.split():
        folder=model_root/experiment;folder.mkdir(parents=True)
        (folder/'outflw.ctl').write_text('synthetic proxy; no parsing')
    for name,value in dict(PYTHON=str(proxy),EXPERIMENT=experiments,MODEL_FORMAT='grads',
        MODEL_OUTPUT_ROOT=str(model_root),MATCHUP_OUTPUT_ROOT=str(tmp_path/'output'),
        STATION_LIST=str(options['station_list']),ALLOCATION_TABLE=str(options['allocation_table']),
        MODEL_MAP_PARAMS=str(options['map_params']),CTL_FILE='outflw.ctl').items():
        edit(wrapper,name,json.dumps(value))
    edit(wrapper,'MAX_EXPERIMENT_JOBS',str(jobs));edit(wrapper,'YEARS','(1999 2000)')
    result=subprocess.run(['/bin/bash',str(wrapper)],cwd=tmp_path,capture_output=True,text=True)
    state=json.loads((tmp_path/'state.json').read_text())
    assert state['active']==0 and state['peak']==jobs
    expected=['good','bad'] if failure else experiments.split()
    assert sorted(state['started'])==sorted(state['finished'])==sorted(expected)
    assert (result.returncode!=0)==failure
    if failure:
        assert 'Extraction failed: bad' in result.stderr
        assert 'All requested' not in result.stdout


def test_eta_excludes_preparation_time(capsys):
    clock=Clock();clock.now=100.
    reporter=extractor.ProgressReporter('e','p','grads',{1990:64},1,1,.01,0.,clock=clock)
    clock.now=101.;reporter.advance(1990,32)
    text=capsys.readouterr().out
    assert 'Elapsed: 1m 41s' in text and 'ETA: 1.0 s' in text


@pytest.mark.parametrize('wrapper_name',['s11-GRDC_dummy_extract.sh','t11-GRDC_2019_extract.sh'])
def test_parallel_experiments_equal_independent_serial_outputs(tmp_path,wrapper_name):
    from test_matchup_grads import compare_outputs
    ctl,_,options=fixture(tmp_path/'input',steps=3)
    repo=tmp_path/'copied project'
    for name in ['matchup/scripts/extract_discharge.py','models/scripts/grads_to_netcdf.py']:
        p=repo/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(REPO/name,p)
    wrapper=repo/'matchup'/wrapper_name;shutil.copyfile(REPO/'matchup'/wrapper_name,wrapper)
    output_root=tmp_path/'parallel outputs'
    for name,value in dict(PYTHON=sys.executable,EXPERIMENT='one two three',MODEL_FORMAT='grads',
        MODEL_OUTPUT_ROOT=str(tmp_path/'unused model root'),MATCHUP_OUTPUT_ROOT=str(output_root),
        DATASET='synthetic',OBS_PRODUCT='TestGauge',MODEL_MAP='global_test',TIME_CONVENTION='ctl',
        STATION_LIST=str(options['station_list']),ALLOCATION_TABLE=str(options['allocation_table']),
        MODEL_MAP_PARAMS=str(options['map_params']),CTL_FILE=str(ctl.path)).items():
        edit(wrapper,name,json.dumps(value))
    edit(wrapper,'MAX_EXPERIMENT_JOBS','2');edit(wrapper,'YEARS','(1999 2000)')
    edit(wrapper,'WRITE_STATION_TEXT','true')
    subprocess.run(['/bin/bash',str(wrapper)],cwd=tmp_path,check=True,capture_output=True,text=True)
    for experiment in ['one','two','three']:
        with pytest.warns(UserWarning,match='999'):
            serial=extractor.extract(**dict(options,experiment=experiment,output_dir=tmp_path/'serial'/experiment,
                model_format='grads',ctl=ctl.path,years=[1999,2000],time_convention='ctl'))
        compare_outputs(serial,output_root/experiment/'TestGauge_discharge.nc')
