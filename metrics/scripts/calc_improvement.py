#!/usr/bin/env python3
"""Compare saved daily station metrics; no time-series or station filtering."""
import argparse
from contextlib import contextmanager
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import warnings

import numpy as np
from netCDF4 import Dataset

if __package__:
    from .improvement_functions import REGISTRY, VERSION, REFERENCE, DENOMINATOR_ATOL, improvement, registry_metadata
    from .metric_functions import METRIC_DEFINITIONS, DEFINITION_VERSION
    from .align_timeseries import evaluation_dates, METADATA_NAMES
    from .output_writers import validate_product, variable_units
else:
    from improvement_functions import REGISTRY, VERSION, REFERENCE, DENOMINATOR_ATOL, improvement, registry_metadata
    from metric_functions import METRIC_DEFINITIONS, DEFINITION_VERSION
    from align_timeseries import evaluation_dates, METADATA_NAMES
    from output_writers import validate_product, variable_units


def read_rows(path, required=('station_id',)):
    """Read named CSV fields, including standard/legacy Station Lists with extras."""
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream); fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not set(required) <= set(fields):
            raise ValueError(f'CSV needs unique columns including {required}: {path}')
        rows = {}
        for row in reader:
            if None in row or any(v is None for v in row.values()): raise ValueError(f'Malformed CSV: {path}')
            ident = row['station_id']
            if not ident or ident != ident.strip() or ident in rows: raise ValueError(f'Duplicate/invalid station_id: {ident!r}')
            rows[ident] = row
    if not rows: raise ValueError(f'Empty station CSV: {path}')
    return rows


def numeric(value):
    if value is None or value == '': return float('nan')
    value = float(value)
    return value if np.isfinite(value) else float('nan')


def validate_experiments(baseline, compare):
    validate_product(baseline)
    if not compare: raise ValueError('COMPARE must contain at least one experiment')
    for name in compare: validate_product(name)
    if len(set(compare)) != len(compare): raise ValueError('Duplicate comparison experiments')
    if baseline in compare: raise ValueError('Baseline must not appear in comparison experiments')


def source_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_metrics(path, experiment, obs_product, metadata_file=None):
    path = Path(path)
    required = ('station_id', 'start_date', 'end_date', 'n_expected', 'n_valid_pairs', 'status', *REGISTRY)
    rows = read_rows(path, required)
    companion = Path(metadata_file) if metadata_file else path.with_suffix('.nc')
    if not companion.is_file():
        raise FileNotFoundError(f'Metrics metadata NetCDF required to verify units/definitions: {companion}')
    with Dataset(companion) as ds:
        attrs = {name: ds.getncattr(name) for name in ds.ncattrs()}
        expected = dict(schema_version='daily-discharge-metrics-0.1', model_experiment=experiment,
                        observation_product=obs_product, variable='discharge', metric_definition_version=DEFINITION_VERSION)
        for name, value in expected.items():
            if attrs.get(name) != value: raise ValueError(f'Incompatible Metrics {name}: {companion}')
        for name, definition in METRIC_DEFINITIONS.items():
            if name not in ds.variables or getattr(ds[name], 'units', None) != variable_units(name) or getattr(ds[name], 'definition', None) != definition:
                raise ValueError(f'Incompatible metric units/definition for {name}: {companion}')
    dates = evaluation_dates(attrs['start_date'], attrs['end_date'])
    for row in rows.values():
        if (row['start_date'],row['end_date']) != (attrs['start_date'],attrs['end_date']) or numeric(row['n_expected']) != len(dates):
            raise ValueError(f'Metrics evaluation period mismatch in {path}')
        count=numeric(row['n_valid_pairs'])
        if not np.isfinite(count) or count < 0 or count > len(dates) or count != int(count):
            raise ValueError(f'Invalid valid-pair count in {path}')
        for name in REGISTRY: numeric(row[name])
    return rows, attrs


def compare_rows(baseline_rows, compare_rows, *, baseline, compare, obs_product):
    result=[]
    for ident, b in baseline_rows.items():
        c=compare_rows.get(ident, {})
        nb,nc=numeric(b['n_valid_pairs']),numeric(c.get('n_valid_pairs'))
        diagnostic=('comparison_station_missing;sample_dates_unverified' if not c else
                    'pair_counts_differ;sample_dates_unverified' if nb != nc else
                    'pair_counts_equal;sample_dates_unverified')
        row=dict(station_id=ident, **{name:b.get(name,'') for name in METADATA_NAMES})
        row.update(baseline_experiment=baseline,comparison_experiment=compare,observation_product=obs_product,
                   start_date=b['start_date'],end_date=b['end_date'],n_valid_pairs_baseline=nb,n_valid_pairs_compare=nc,
                   status_baseline=b['status'],status_compare=c.get('status','missing_comparison_station'),
                   comparison_validity=diagnostic)
        for name in REGISTRY:
            row.update({name+'_'+key:value for key,value in improvement(name,numeric(b[name]),numeric(c.get(name))).items()})
        result.append(row)
    return result


@contextmanager
def staged_pair(directory, stem, overwrite):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    targets=[directory/(stem+suffix) for suffix in ('.csv','.nc')]
    def check():
        for path in targets:
            if path.is_symlink() or (path.exists() and not path.is_file()): raise ValueError(f'Unsafe comparison target: {path}')
            if path.exists() and not overwrite: raise FileExistsError(f'Comparison exists; overwrite disabled: {path}')
    check();lock=directory/f'.metrics-improvement-{stem}.lock';lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.metrics-improvement-',dir=directory) as temp:
            work=Path(temp);yield work
            check();backup=Path(tempfile.mkdtemp(prefix='.metrics-improvement-backup-',dir=directory))
            saved=[];published=[]
            try:
                for target in targets:
                    if target.exists(): target.rename(backup/target.name);saved.append(target)
                for target in targets:
                    os.link(work/target.name,target);published.append(target)
            except BaseException:
                for target in published:
                    if target.exists() and os.path.samestat((work/target.name).stat(),target.stat(follow_symlinks=False)): target.unlink()
                try:
                    for target in saved:
                        if target.exists() or target.is_symlink(): raise FileExistsError('Recovery destination appeared')
                        (backup/target.name).rename(target)
                except OSError as exc:
                    raise RuntimeError(f'Inspect retained recovery originals: {backup}') from exc
                shutil.rmtree(backup);raise
            else: shutil.rmtree(backup)
    finally: lock.rmdir()


def write_outputs(directory, stem, rows, provenance, overwrite):
    text={'station_id','station_name','river_name','country','baseline_experiment','comparison_experiment',
          'observation_product','start_date','end_date','status_baseline','status_compare','comparison_validity'}
    text.update(name+'_imi_status' for name in REGISTRY)
    with staged_pair(directory,stem,overwrite) as work:
        with (work/(stem+'.csv')).open('w',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
        with Dataset(work/(stem+'.nc'),'w',format='NETCDF4') as ds:
            ds.createDimension('station',len(rows));ds.Conventions='CF-1.10';ds.schema_version='station-improvement-0.1'
            for key,value in provenance.items():ds.setncattr(key,value)
            for name in rows[0]:
                v=ds.createVariable(name,str if name in text else 'f8',('station',),**({} if name in text else dict(fill_value=np.nan)))
                v[:]=np.asarray([row[name] if name in text else numeric(row[name]) for row in rows],dtype=object if name in text else float)
                if name not in text:
                    original=next((m for m in REGISTRY if name in (m+'_baseline',m+'_compare')),None)
                    v.units=variable_units(original or name)
    return Path(directory)/(stem+'.csv'),Path(directory)/(stem+'.nc')


def run(*, baseline_file, compare_files, baseline, compare, obs_product, output_dir,
        metric_profile='daily', station_list=None, overwrite=False, baseline_metadata=None, compare_metadata=None):
    validate_product(obs_product);validate_experiments(baseline,compare)
    if metric_profile!='daily':raise ValueError('Only the existing daily metric profile is implemented')
    if len(compare_files)!=len(compare):raise ValueError('One explicit Metrics CSV per comparison is required')
    if compare_metadata is not None and len(compare_metadata)!=len(compare):raise ValueError('One metadata NetCDF per comparison is required')
    b,ba=read_metrics(baseline_file,baseline,obs_product,baseline_metadata)
    if station_list and set(read_rows(station_list))!=set(b):raise ValueError('Selection manifest station IDs differ from baseline Metrics')
    prepared=[]
    for i,(name,path) in enumerate(zip(compare,compare_files)):
        c,ca=read_metrics(path,name,obs_product,compare_metadata[i] if compare_metadata else None)
        for field in ('start_date','end_date','observation_product','variable','metric_definition_version','time_alignment_policy_version','missing_value_policy'):
            if field not in ba or field not in ca or ba[field]!=ca[field]:raise ValueError(f'Incompatible comparison {field}: {name}')
        stem=f'{name}_vs_{baseline}'
        all_sources=[Path(baseline_file),*(Path(p) for p in compare_files),Path(baseline_metadata) if baseline_metadata else Path(baseline_file).with_suffix('.nc'),*(Path(p) for p in compare_metadata or [Path(p).with_suffix('.nc') for p in compare_files]),*([Path(station_list)] if station_list else [])]
        if any((Path(output_dir)/(stem+suffix)).resolve()==source.resolve() for suffix in ('.csv','.nc') for source in all_sources):
            raise ValueError('Comparison outputs overlap input files')
        rows=compare_rows(b,c,baseline=baseline,compare=name,obs_product=obs_product)
        provenance=dict(imi_equation='(score_compare - score_baseline)/(optimal_score - score_baseline)',
            imi_reference=REFERENCE,imi_definition_version=VERSION,imi_transformations=json.dumps(registry_metadata()),
            denominator_absolute_tolerance=DENOMINATOR_ATOL,baseline_experiment=baseline,comparison_experiment=name,
            observation_product=obs_product,variable=ba['variable'],start_date=ba['start_date'],end_date=ba['end_date'],
            metric_definition_version=ba['metric_definition_version'],baseline_csv_sha256=source_digest(baseline_file),
            comparison_csv_sha256=source_digest(path),sample_dates_verified='false',
            interpretation='positive: improvement; zero: unchanged; negative: deterioration; one: optimal; no clipping',
            baseline_dataset=ba.get('model_dataset',''),comparison_dataset=ca.get('model_dataset',''),
            baseline_metrics_metadata=json.dumps(ba,default=str),comparison_metrics_metadata=json.dumps(ca,default=str))
        prepared.append((stem,rows,provenance))
    outputs=[]
    for stem,rows,provenance in prepared:
        differing=sum('pair_counts_differ' in row['comparison_validity'] for row in rows)
        if differing:warnings.warn(f'{stem}: {differing} stations have different valid-pair counts; day sets are unverified',stacklevel=2)
        paths=write_outputs(output_dir,stem,rows,provenance,overwrite);outputs.append(paths)
        print(f'{stem}: stations={len(rows)}; different pair counts={differing}; sample dates unverified\nCSV: {paths[0]}\nNetCDF: {paths[1]}',flush=True)
    return outputs


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('baseline-file','output-dir'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--compare-files',nargs='+',type=Path,required=True)
    p.add_argument('--baseline',required=True);p.add_argument('--compare',nargs='+',required=True)
    p.add_argument('--obs-product',required=True);p.add_argument('--metric-profile',default='daily')
    p.add_argument('--station-list',type=Path);p.add_argument('--baseline-metadata',type=Path)
    p.add_argument('--compare-metadata',type=Path,nargs='+');p.add_argument('--overwrite',choices=('true','false'),default='false')
    args=vars(p.parse_args(argv));args['overwrite']=args['overwrite']=='true'
    try:run(**args)
    except (ValueError,OSError,KeyError,RuntimeError,TypeError) as exc:print(f'ERROR: {exc}',file=sys.stderr);return 1
    return 0

if __name__=='__main__':sys.exit(main())
