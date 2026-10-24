"""Configuration-only wrapper tests: synthetic empty inputs, no science/output runs."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULES = ('observation', 'map', 'models', 'matchup', 'metrics', 'analysis')
WRAPPERS = sorted(p.relative_to(ROOT) for d in MODULES for p in (ROOT / d).glob('[st]*.sh'))


@pytest.fixture
def sandbox(tmp_path):
    repo = tmp_path / 'repo with spaces'
    for rel in WRAPPERS:
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)
    shutil.copytree(ROOT / 'settings', repo / 'settings')
    stub = tmp_path / 'mock-python'
    stub.write_text(f'''#!{sys.executable}
import json, os, sys
if len(sys.argv)>1 and sys.argv[1].endswith('/settings/record_settings.py'):
    os.execv(sys.executable, [sys.executable]+sys.argv[1:])
with open(os.environ['MOCK_LOG'], 'a') as stream:
    stream.write(json.dumps(sys.argv[1:])+'\\n')
if os.environ.get('MOCK_FAIL') == 'true': sys.exit(7)
''')
    stub.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith('BENCHMARK_')}
    env.update(MOCK_LOG=str(tmp_path / 'calls.jsonl'), BENCHMARK_PYTHON=str(stub),
               BENCHMARK_SETTINGS_MANIFEST_DIR=str(tmp_path / 'manifests'))
    # Shell preconditions only; Python programs are replaced by the stub.
    for product, parent, raw in [('GRDC_dummy','sample_discharge','raw_day'), ('GRDC_2019','discharge','GRDC_Day')]:
        base=repo/'observation'/parent/product
        (base/raw).mkdir(parents=True)
        if product == 'GRDC_dummy':
            (base/'dummy_raw').mkdir()
        for filename in ('stations_selected.csv','Station_List.csv','processed/discharge.nc','processed/stations.csv'):
            p=base/filename;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
    for name in ('params.txt','mapdim.txt','GRDC_alloc.txt','nextxy.bin','nextxy.ctl','uparea.bin','uparea.ctl'):
        for base in ('map/cama-flood/glb_15min', 'map/visualization/cama_glb_15min'):
            p=repo/base/name;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
    for dataset in ('sample_cmf_v430','sample_cmf_v430_bin','test_cmf_v430','test_cmf_v430_bin'):
        for experiment in ('glb_15min_full','glb_15min_kine','glb_15min_nofld'):
            base=repo/'models'/dataset/experiment;base.mkdir(parents=True)
            for filename in ('outflw.ctl','sfcelv.ctl','o_outflw1990.nc'):(base/filename).touch()
    # Samples ignore production settings; replace their visible Python setting only.
    for p in repo.glob('*/s*.sh'):
        p.write_text(p.read_text().replace('PYTHON="python3"',f'PYTHON="{stub}"'))
    return repo, env, stub


def shell(repo, env, code):
    return subprocess.run(['/bin/bash','-eu','-c',code],cwd=repo.parent,env=env,text=True,capture_output=True)


def load(repo, env, local='', body='', stage='metrics-daily'):
    return shell(repo,env,f'source "{repo}/settings/load.sh"; benchmark_load_settings test_cmf-GRDC {stage}; {local}\nbenchmark_finalize_settings\n{body}')


def test_profile_identity_and_defaults(sandbox):
    repo, env, _ = sandbox
    assert (repo/'settings/test_cmf-GRDC.sh').is_file()
    assert not (repo/'settings/GRDC_2019.sh').exists()
    result = load(repo, env, body='echo RESULT="$SETTINGS_PROFILE|$DATASET|$MODEL_FORMAT|$NETCDF_DATASET|$MODEL_OUTPUT_ROOT|$NETCDF_OUTPUT_ROOT|$MATCHUP_ROOT|$METRICS_ROOT|$ANALYSIS_OUTPUT_DIR|$OBS_PRODUCT|$MODEL_MAP|$BASELINE|${COMPARISONS[*]}|$EVAL_START_DATE|$EVAL_END_DATE|$MODEL_RECORD_START_DATE|$MODEL_RECORD_END_DATE"')
    assert result.returncode == 0, result.stderr
    assert (f'RESULT=test_cmf-GRDC|test_cmf_v430|netcdf|test_cmf_v430|{repo}/models/test_cmf_v430|'
            f'{repo}/models/test_cmf_v430|{repo}/matchup/test_cmf_v430|{repo}/metrics/test_cmf_v430|'
            f'{repo}/analysis/test_cmf_v430/GRDC_2019_daily|GRDC_2019|glb_15min|glb_15min_kine|'
            f'glb_15min_full glb_15min_nofld|1990-01-01|2020-12-31|1990-01-01|2020-12-31' in result.stdout)
    result = shell(repo, env, f'source "{repo}/settings/load.sh"; benchmark_load_settings GRDC_2019 metrics-daily')
    assert result.returncode != 0
    assert 'unknown profile GRDC_2019' in result.stderr


def test_precedence_and_paths(sandbox):
    repo,env,_=sandbox
    (repo/'settings/common.sh').write_text((repo/'settings/common.sh').read_text()+'\nDATASET="common"\n')
    result=load(repo,env,body='echo RESULT="$DATASET|$OBS_FILE|$METRICS_ROOT"')
    assert result.returncode==0,result.stderr
    assert 'RESULT=test_cmf_v430_bin|' in result.stdout
    result=load(repo,env,'DATASET="local"; OBS_PRODUCT="local_obs"; MODEL_MAP="other_map"',
        'echo RESULT="$DATASET|$OBS_FILE|$METRICS_ROOT|$MODEL_MAP_PARAMS"')
    assert result.returncode==0,result.stderr
    assert f'RESULT=local|{repo}/observation/discharge/local_obs/processed/discharge.nc|{repo}/metrics/local|{repo}/map/cama-flood/other_map/params.txt' in result.stdout
    env.update(BENCHMARK_DATASET='invocation',BENCHMARK_OBSERVATION_ROOT='/external observations',BENCHMARK_MODEL_MAP='new_map')
    result=load(repo,env,'DATASET="local"','echo RESULT="$DATASET|$OBS_FILE|$METRICS_ROOT|$MODEL_MAP_PARAMS"')
    assert result.returncode==0,result.stderr
    assert f'RESULT=invocation|/external observations/GRDC_2019/processed/discharge.nc|{repo}/metrics/invocation|{repo}/map/cama-flood/new_map/params.txt' in result.stdout


def test_subsets_dates_and_parallel(sandbox):
    repo,env,_=sandbox
    env.update(BENCHMARK_RUN_EXPERIMENTS='glb_15min_full',BENCHMARK_EVAL_START_DATE='2000-01-01',BENCHMARK_EVAL_END_DATE='2010-12-31',BENCHMARK_MAX_PARALLEL_JOBS='6')
    result=load(repo,env,body='echo RESULT="$BASELINE|${COMPARISONS[*]}|${RUN_EXPERIMENTS[*]}|${YEARS[0]}|${YEARS[30]}|$MAX_JOBS|$PDF_WORKERS"')
    assert result.returncode==0,result.stderr
    assert 'RESULT=glb_15min_kine|glb_15min_full glb_15min_nofld|glb_15min_full|1990|2020|6|6' in result.stdout
    result=load(repo,env,'MAX_JOBS=12','echo RESULT="$MAX_JOBS"')
    assert 'RESULT=12' in result.stdout
    env['BENCHMARK_MAX_JOBS']='2'
    result=load(repo,env,'MAX_JOBS=12','echo RESULT="$MAX_JOBS"')
    assert 'RESULT=2' in result.stdout


def test_effective_workers_respect_global_stage_and_task_caps(sandbox):
    repo, env, _ = sandbox
    env['BENCHMARK_MAX_PARALLEL_JOBS'] = '8'
    result = load(repo, env, body='''
        echo LIMITS="$(benchmark_effective_workers 12 31)|$(benchmark_effective_workers 3 31)|$(benchmark_effective_workers 8 3)"
    ''')
    assert result.returncode == 0, result.stderr
    assert 'LIMITS=8|3|3' in result.stdout
    env['BENCHMARK_MAX_PARALLEL_JOBS'] = '1'
    result = load(repo, env, body='echo LIMIT="$(benchmark_effective_workers 8 3)"')
    assert result.returncode == 0, result.stderr
    assert 'LIMIT=1' in result.stdout


def test_production_parallel_stages_are_capped_by_global_setting(sandbox):
    repo, env, _ = sandbox
    env.update(BENCHMARK_MAX_PARALLEL_JOBS='1', BENCHMARK_MAX_JOBS='8',
               BENCHMARK_MAX_EXPERIMENT_JOBS='8', BENCHMARK_PDF_WORKERS='8',
               BENCHMARK_RUN_EXPERIMENTS='glb_15min_kine',
               BENCHMARK_MODEL_RECORD_END_DATE='1993-12-31')
    stage_stdout = {}
    for relative in ('models/t02-convert_grads_to_netcdf.sh',
                     'matchup/t11-GRDC_2019_extract.sh',
                     'metrics/t13-GRDC_2019_hydrograph.sh'):
        result = subprocess.run(['/bin/bash', str(repo / relative)], cwd=repo.parent,
                                env=env, text=True, capture_output=True)
        assert result.returncode == 0, result.stdout + result.stderr
        configured = ('Configured maximum: 1 workers' if relative.startswith('matchup/')
                      else 'Configured maximum workers: 1')
        assert configured in result.stdout
        stage_stdout[relative] = result.stdout
        if relative == 'models/t02-convert_grads_to_netcdf.sh':
            # The Matchup fixtures contain a single NetCDF year; keep the
            # separate four-year conversion cap check above.
            env['BENCHMARK_MODEL_RECORD_END_DATE'] = '1990-12-31'
    outputs = calls(env)
    conversion = [args for args in outputs if any(a.endswith('grads_to_netcdf.py') for a in args)]
    annual_jobs = [args for args in conversion if '--inspect' not in args]
    assert len(annual_jobs) == 4
    model_log = stage_stdout['models/t02-convert_grads_to_netcdf.sh']
    assert 'Available annual jobs: 4' in model_log
    assert 'Effective parallel workers: 1' in model_log
    matchup_log = stage_stdout['matchup/t11-GRDC_2019_extract.sh']
    assert 'Available experiments: 1' in matchup_log
    assert 'Parallel execution: 1 workers' in matchup_log
    matchup = [args for args in outputs if any(a.endswith('extract_discharge.py') for a in args)]
    assert len(matchup) == 1
    hydrograph = [args for args in outputs if any(a.endswith('plot_hydrograph_pdf.py') for a in args)]
    assert len(hydrograph) == 1
    assert hydrograph[0][hydrograph[0].index('--pdf-workers') + 1] == '1'


def test_matchup_worker_count_is_capped_by_available_experiments(sandbox):
    repo, env, _ = sandbox
    env.update(BENCHMARK_MAX_PARALLEL_JOBS='8', BENCHMARK_MAX_EXPERIMENT_JOBS='8',
               BENCHMARK_MODEL_RECORD_END_DATE='1990-12-31')
    result = subprocess.run(['/bin/bash', str(repo / 'matchup/t11-GRDC_2019_extract.sh')],
                            cwd=repo.parent, env=env, text=True, capture_output=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'Configured maximum: 8 workers' in result.stdout
    assert 'Available experiments: 3' in result.stdout
    assert 'Parallel execution: 3 workers' in result.stdout


@pytest.mark.parametrize('relative,stage_name', [
    ('models/t02-convert_grads_to_netcdf.sh', 'MAX_JOBS'),
    ('matchup/t11-GRDC_2019_extract.sh', 'MAX_EXPERIMENT_JOBS'),
    ('metrics/t13-GRDC_2019_hydrograph.sh', 'PDF_WORKERS'),
])
@pytest.mark.parametrize('global_limit,stage_limit,local_limit,expected', [
    ('8', None, None, 8),
    ('8', '2', None, 2),
    ('8', '4', None, 4),
    ('8', None, '2', 2),
    ('1', '12', None, 1),
])
def test_parallel_wrappers_inherit_finalized_limit(sandbox, relative, stage_name,
                                                 global_limit, stage_limit, local_limit, expected):
    repo, env, _ = sandbox
    env.update(BENCHMARK_MAX_PARALLEL_JOBS=global_limit,
               BENCHMARK_MODEL_RECORD_END_DATE='1990-12-31')
    if stage_limit is not None:
        env['BENCHMARK_' + stage_name] = stage_limit
    wrapper = repo / relative
    if local_limit is not None:
        original = wrapper.read_text()
        changed, count = re.subn(rf'^{stage_name}=.*$', f'{stage_name}={local_limit}',
                                 original, count=1, flags=re.MULTILINE)
        assert count == 1
        wrapper.write_text(changed)
    if relative.startswith('models/'):
        # Ten synthetic annual tasks exercise a raised shared limit of eight.
        env.update(BENCHMARK_RUN_EXPERIMENTS='glb_15min_kine',
                   BENCHMARK_MODEL_RECORD_END_DATE='1999-12-31')
    result = subprocess.run(['/bin/bash', str(wrapper)], cwd=repo.parent,
                            env=env, text=True, capture_output=True)
    assert result.returncode == 0, result.stdout + result.stderr
    if relative.startswith('models/'):
        assert f'Effective parallel workers: {expected}' in result.stdout
        assert 'Available annual jobs: 10' in result.stdout
    elif relative.startswith('matchup/'):
        assert f'Parallel execution: {min(expected, 3)} workers' in result.stdout
        assert 'Available experiments: 3' in result.stdout
    else:
        hydrograph, = [args for args in calls(env)
                      if any(a.endswith('plot_hydrograph_pdf.py') for a in args)]
        assert hydrograph[hydrograph.index('--pdf-workers') + 1] == str(expected)


@pytest.mark.parametrize('key,value',[
 ('RUN_EXPERIMENTS','glb_15min_full glb_15min_full'),('RUN_EXPERIMENTS','unknown'),
 ('RUN_EXPERIMENTS',''),('RUN_EXPERIMENTS','../unsafe'),('COMPARISONS','glb_15min_kine'),
 ('COMPARISONS','full full'),('BASELINE','$(touch /tmp/invalid-settings-command)'),
 ('EVAL_START_DATE','2000-02-30'),('EVAL_START_DATE','2021-01-01'),
 ('MODEL_RECORD_END_DATE','1989-12-31'),('MAX_PARALLEL_JOBS','0'),('OVERWRITE','yes'),
 ('UNKNOWN','ignored'),('MODEL_FORMAT','guess'),('TIME_CONVENTION','shift')])
def test_invalid_override_rejected(sandbox,key,value):
    repo,env,_=sandbox;env['BENCHMARK_'+key]=value
    result=load(repo,env)
    assert result.returncode!=0,(key,value,result.stdout)


def calls(env):
    p=Path(env['MOCK_LOG'])
    return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []


@pytest.mark.parametrize('rel',WRAPPERS,ids=str)
def test_all_wrappers_launch_from_other_directory(sandbox,rel):
    repo,env,_=sandbox
    # One raw-label year keeps bounded annual dispatch tiny; eval dates unchanged.
    env.update(BENCHMARK_MODEL_RECORD_END_DATE='1990-12-31')
    result=subprocess.run(['/bin/bash',str(repo/rel)],cwd=repo.parent,env=env,text=True,capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    argv=calls(env)
    assert argv,rel
    assert not any('/settings/' in str(a) for a in argv)
    if rel.name.startswith('t'):
        manifests=list(Path(env['BENCHMARK_SETTINGS_MANIFEST_DIR']).glob('*.json'))
        assert len(manifests)==1
        saved=json.loads(manifests[0].read_text())
        assert saved['schema_version']=='benchmark-settings-v1'
        assert saved['settings']['profile']=='test_cmf-GRDC'
        assert 'settings/test_cmf-GRDC.sh' in saved['configuration_sha256']
        expected_dataset = 'test_cmf_v430_bin' if rel in (Path('models/t01-generate_ctl.sh'), Path('models/t02-convert_grads_to_netcdf.sh')) else 'test_cmf_v430'
        expected_format = 'grads' if rel in (Path('models/t01-generate_ctl.sh'), Path('models/t02-convert_grads_to_netcdf.sh')) else 'netcdf'
        assert saved['settings']['DATASET']==expected_dataset
        assert saved['settings']['MODEL_FORMAT']==expected_format
        assert saved['settings']['canonical_experiments']==['glb_15min_kine','glb_15min_full','glb_15min_nofld']
        assert saved['configuration_sha256'][str(rel)]
    else:
        assert not Path(env['BENCHMARK_SETTINGS_MANIFEST_DIR']).exists()


@pytest.mark.parametrize('relative',[Path('matchup/t11-GRDC_2019_extract.sh'),Path('metrics/t11-GRDC_2019_daily.sh'),Path('metrics/t12-GRDC_2019_improvement.sh'),Path('metrics/t13-GRDC_2019_hydrograph.sh'),Path('analysis/t12-GRDC_2019_weighted.sh')])
def test_production_subset_keeps_baseline(sandbox,relative):
    repo,env,_=sandbox
    env.update(BENCHMARK_RUN_EXPERIMENTS='glb_15min_full',BENCHMARK_MODEL_RECORD_END_DATE='1990-12-31')
    result=subprocess.run(['/bin/bash',str(repo/relative)],cwd=repo,env=env,text=True,capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    argv=calls(env)
    assert len(argv)==1
    assert not any('glb_15min_nofld' in arg for arg in argv[0])
    if relative.parent.name not in ('matchup',) and 'daily' not in relative.name:
        assert argv[0][argv[0].index('--baseline')+1]=='glb_15min_kine'
    manifest=json.loads(next(Path(env['BENCHMARK_SETTINGS_MANIFEST_DIR']).glob('*.json')).read_text())
    assert manifest['settings']['COMPARISONS']==['glb_15min_full','glb_15min_nofld']
    assert manifest['settings']['RUN_EXPERIMENTS']==['glb_15min_full']


def test_analysis_output_override_updates_saved_mask(sandbox):
    repo,env,_=sandbox
    env['BENCHMARK_OUTPUT_DIR']='rerun/analysis'
    result=load(repo,env,body='echo RESULT="$STATION_SELECTION_FILE"',stage='analysis-weighted')
    assert result.returncode==0,result.stderr
    assert f'RESULT={repo}/rerun/analysis/station_selection.csv' in result.stdout


def test_failure_has_no_success_manifest(sandbox):
    repo,env,_=sandbox;env['MOCK_FAIL']='true'
    result=subprocess.run(['/bin/bash',str(repo/'metrics/t11-GRDC_2019_daily.sh')],cwd=repo,env=env,text=True,capture_output=True)
    assert result.returncode!=0
    assert not Path(env['BENCHMARK_SETTINGS_MANIFEST_DIR']).exists()


def test_samples_have_no_hidden_dataset_literals():
    for rel in WRAPPERS:
        if not rel.name.startswith('s'):continue
        source=(ROOT/rel).read_text()
        assert 'settings/load.sh' not in source
        body=source.split('# 2. DIRECTORY SETTINGS',1)[1]
        executable='\n'.join(line for line in body.splitlines() if not line.lstrip().startswith('#'))
        assert not re.search(r'GRDC_dummy|sample_discharge|sample_cmf_v430|glb_15min_(full|kine|nofld)',executable),rel


@pytest.mark.parametrize('rel',[p for p in WRAPPERS if p.name.startswith('s') and p.parent.name!='map'],ids=str)
def test_sample_settings_change_all_dependent_paths(sandbox,rel):
    repo,env,_=sandbox
    observation_root=repo.parent/'custom observations'
    base=observation_root/'custom_obs'
    (base/'raw_day').mkdir(parents=True)
    (base/'dummy_raw').mkdir()
    for name in ('stations_selected.csv','Station_List.csv','processed/discharge.nc','processed/stations.csv'):
        p=base/name;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
    shutil.copytree(repo/'models/sample_cmf_v430',repo/'models/custom_model')
    shutil.copytree(repo/'models/sample_cmf_v430_bin',repo/'models/custom_input')
    p=repo/rel;s=p.read_text()
    for name,value in [('DATASET','custom_model'),('INPUT_DATASET','custom_input'),('OUTPUT_DATASET','custom_output'),('OBS_PRODUCT','custom_obs'),('OBSERVATION_ROOT',str(observation_root))]:
        s=re.sub(r'^'+name+r'=.*$',name+'="'+value+'"',s,flags=re.M)
    p.write_text(s)
    result=subprocess.run(['/bin/bash',str(p)],cwd=repo.parent,env=env,text=True,capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    argv=calls(env)
    assert argv
    all_args=json.dumps(argv)
    assert not re.search(r'/GRDC_dummy/|/sample_cmf_v430(?:_bin)?/',all_args)
    if 'OBSERVATION_ROOT=' in s:
        assert str(observation_root) in all_args


def test_raw_date_cli_remains_independent(sandbox):
    repo,env,_=sandbox
    env.update(BENCHMARK_EVAL_START_DATE='2000-01-01',BENCHMARK_EVAL_END_DATE='2010-12-31',BENCHMARK_MODEL_RECORD_END_DATE='1990-12-31')
    for name,start,end in [('models/t01-generate_ctl.sh','1990-01-01','1990-12-31'),('metrics/t11-GRDC_2019_daily.sh','2000-01-01','2010-12-31')]:
        Path(env['MOCK_LOG']).unlink(missing_ok=True)
        result=subprocess.run(['/bin/bash',str(repo/name)],cwd=repo.parent,env=env,text=True,capture_output=True)
        assert result.returncode==0,result.stdout+result.stderr
        for argv in calls(env):
            assert argv[argv.index('--start-date')+1]==start
            assert argv[argv.index('--end-date')+1]==end


def test_dataset_override_updates_netcdf_destination(sandbox):
    repo,env,_=sandbox
    env.update(BENCHMARK_DATASET='other_model_bin',BENCHMARK_MODEL_FORMAT='grads')
    result=load(repo,env,body='echo RESULT="$MODEL_OUTPUT_ROOT|$NETCDF_OUTPUT_ROOT"')
    assert result.returncode==0,result.stderr
    assert f'RESULT={repo}/models/other_model_bin|{repo}/models/other_model' in result.stdout
    env['BENCHMARK_NETCDF_OUTPUT_ROOT']='/external netcdf'
    result=load(repo,env,body='echo RESULT="$NETCDF_OUTPUT_ROOT"')
    assert 'RESULT=/external netcdf' in result.stdout


def test_netcdf_default_paths_need_no_conversion_destination_suffix(sandbox):
    repo,env,_=sandbox
    result=load(repo,env,body='echo RESULT="$MODEL_FORMAT|$NETCDF_DATASET|$MODEL_OUTPUT_ROOT|$NETCDF_OUTPUT_ROOT"')
    assert result.returncode==0,result.stderr
    assert f'RESULT=netcdf|test_cmf_v430|{repo}/models/test_cmf_v430|{repo}/models/test_cmf_v430' in result.stdout


def test_production_matchup_reads_netcdf_without_ctl(sandbox):
    repo,env,_=sandbox
    model_root=repo/'models/test_cmf_v430'
    for ctl in model_root.glob('*/outflw.ctl'):
        ctl.unlink()
    env['BENCHMARK_MODEL_RECORD_END_DATE']='1990-12-31'
    result=subprocess.run(['/bin/bash',str(repo/'matchup/t11-GRDC_2019_extract.sh')],cwd=repo.parent,env=env,text=True,capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    invocations=calls(env)
    assert len(invocations)==3
    for args in invocations:
        assert args[args.index('--model-format')+1]=='netcdf'
        assert '--ctl' not in args
        start=args.index('--model-files')+1
        end=next((i for i in range(start,len(args)) if args[i].startswith('--')),len(args))
        files=args[start:end]
        assert files==[str(model_root/f'{exp}/o_outflw1990.nc') for exp in ('glb_15min_kine','glb_15min_full','glb_15min_nofld')]
        assert args[args.index('--dataset')+1]=='test_cmf_v430'
        assert args[args.index('--output-dir')+1].startswith(str(repo/'matchup/test_cmf_v430/'))


def test_optional_production_converter_uses_binary_source_and_netcdf_destination(sandbox):
    repo,env,_=sandbox
    env['BENCHMARK_MODEL_RECORD_END_DATE']='1990-12-31'
    result=subprocess.run(['/bin/bash',str(repo/'models/t02-convert_grads_to_netcdf.sh')],cwd=repo.parent,env=env,text=True,capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    invocation=calls(env)[0]
    assert invocation[invocation.index('--ctl')+1].startswith(str(repo/'models/test_cmf_v430_bin/'))
    assert invocation[invocation.index('--output-dir')+1].startswith(str(repo/'models/test_cmf_v430/'))


@pytest.mark.parametrize('name',['analysis/s11-GRDC_dummy_unweighted.sh','metrics/s14-GRDC_dummy_map.sh'])
def test_sample_external_map_override(sandbox,name):
    repo,env,_=sandbox
    p=repo/name;s=p.read_text().replace('VIS_MAP_DIR=""','VIS_MAP_DIR="/external maps/custom"');p.write_text(s)
    result=subprocess.run(['/bin/bash',str(p)],cwd=repo.parent,env=env,text=True,capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    argv=calls(env)[0]
    assert argv[argv.index('--vis-map-dir')+1]=='/external maps/custom'
