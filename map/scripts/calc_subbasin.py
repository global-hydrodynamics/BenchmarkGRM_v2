#!/usr/bin/env python3
"""CaMa-Flood sub-basin IDs following get_subbasin.F90 (no merge stage).

Main sub-basins: for each upstream cell i with area[i] > split_threshold,
cut downstream link if area[downstream(i)] > area[i] + split_threshold.
Preserve pre-existing river-mouth outlets (-9/-10) if >= split threshold.
Then assign IDs to otherwise unclassified independent river basins whose
terminal upstream area is >= independent threshold. All contributing upstream
cells (including sub-threshold cells) inherit the downstream outlet ID.
"""
import argparse
from pathlib import Path
import numpy as np


# Adapted from the owner-supplied CaMa_simple_subbasin_10000_2000.zip.
# Positive-cell arithmetic follows the archived single-precision Fortran.
import hashlib
import json
import os
import shutil
import tempfile
import sys

INPUT_NAMES = ('params.txt','nextxy.bin','nextxy.ctl','uparea.bin','uparea.ctl')


def params(path):
    values=[line.split('!!',1)[0].strip() for line in Path(path).read_text().splitlines()]
    values=[float(line.split()[0]) for line in values if line]
    if len(values)!=8 or not np.isfinite(values).all():raise ValueError('Expected eight finite params.txt values')
    nx,ny,layers=values[:3]
    if any(value<1 or value!=int(value) for value in (nx,ny,layers)):raise ValueError('Map dimensions/layers must be positive integers')
    step,west,east,south,north=values[3:]
    if step<=0 or west>=east or south>=north or south < -90 or north>90:raise ValueError('Invalid map extent/resolution')
    if not np.allclose([east-west,north-south],[nx*step,ny*step],rtol=0,atol=1e-6):raise ValueError('params.txt grid extents mismatch')
    return int(nx),int(ny),step,west,east,south,north


def verify_ctl(path, grid, integer=False):
    """Verify only the native static map layout; never guess byte order/row flips."""
    nx,ny,step,west,east,south,north=grid
    definitions={};variables=[];in_vars=False
    for line in Path(path).read_text().splitlines():
        f=line.strip().split()
        if not f or f[0].startswith('*'):continue
        key=f[0].lower()
        if in_vars:
            if key=='endvars':in_vars=False
            else:variables.append(f)
        else:
            if key in definitions:raise ValueError(f'Duplicate CTL directive {key}: {path}')
            definitions[key]=f[1:]
            if key=='vars':in_vars=True
    if in_vars:raise ValueError(f'Unterminated CTL VARS: {path}')
    if set(definitions)-{'dset','undef','title','options','xdef','ydef','zdef','tdef','vars'}:
        raise ValueError(f'Unsupported CTL directive: {path}')
    if set(definitions.get('options',[]))!={'yrev','little_endian'}:raise ValueError(f'Native map CTL requires yrev little_endian: {path}')
    if definitions.get('dset')!=['^'+Path(path).with_suffix('.bin').name]:raise ValueError(f'CTL DSET mismatch: {path}')
    for name,count,start in [('xdef',nx,west+step/2),('ydef',ny,south+step/2)]:
        axis=definitions.get(name,[])
        if len(axis)!=4 or axis[1].lower()!='linear' or int(axis[0])!=count or not np.allclose([float(axis[2]),float(axis[3])],[start,step],rtol=0,atol=1e-7):
            raise ValueError(f'CTL {name} disagrees with params.txt: {path}')
    if definitions.get('vars')!=[str(2 if integer else 1)] or len(variables)!=(2 if integer else 1):raise ValueError(f'CTL VARS count mismatch: {path}')
    for var in variables:
        if len(var)<3 or var[1]!='1' or var[2]!=('-1,40,4,-1' if integer else '99'):
            raise ValueError(f'CTL must describe native int32/float32 planes: {path}')
    if definitions.get('zdef')!=['1','linear','1','1']:raise ValueError(f'Unsupported map ZDEF: {path}')
    time=definitions.get('tdef',[])
    if len(time)!=4 or time[0]!='1' or time[1]!='linear':raise ValueError(f'Only static one-record maps supported: {path}')
    if len(definitions.get('undef',[]))!=1 or float(definitions['undef'][0])!=-9999:raise ValueError(f'Expected native -9999 map UNDEF: {path}')


def read_grids(map_dir,nx,ny):
    map_dir=Path(map_dir);grid=params(map_dir/'params.txt')
    if grid[:2]!=(nx,ny):raise ValueError('Requested dimensions differ from params.txt')
    verify_ctl(map_dir/'nextxy.ctl',grid,integer=True);verify_ctl(map_dir/'uparea.ctl',grid)
    n=nx*ny
    if (map_dir/'nextxy.bin').stat().st_size!=8*n or (map_dir/'uparea.bin').stat().st_size!=4*n:raise ValueError('Unexpected nextxy.bin/uparea.bin file size')
    xy=np.fromfile(map_dir/'nextxy.bin','<i4').reshape(2,ny,nx)
    area=np.fromfile(map_dir/'uparea.bin','<f4').reshape(ny,nx)
    # Fortran REAL: convert positive m² values by float32 multiplication, not a
    # float64 division that can move strict threshold decisions by one ULP.
    area=area.copy();positive=area>0;area[positive]*=np.float32(1e-6)
    return xy[0],xy[1],area


def propagate(downstream, outlets, n, ordered_outlets=None):
    """Assign nearest downstream outlet using pointer jumping, with cycle detection."""
    parent = downstream.copy()
    parent[outlets] = -1
    ids = np.zeros(n, dtype=np.int32)
    pts = np.flatnonzero(outlets) if ordered_outlets is None else np.asarray(ordered_outlets, dtype=np.int32)
    ids[pts] = np.arange(1, len(pts)+1, dtype=np.int32)
    root = parent.copy()
    for _ in range(max(1, int(n).bit_length()+1)):
        moving = np.flatnonzero(root >= 0)
        if len(moving) == 0: break
        dest = root[moving]
        fill = (ids[moving] == 0) & (ids[dest] > 0)
        ids[moving[fill]] = ids[dest[fill]]
        root[moving] = root[dest]
    else:
        raise RuntimeError('Downstream paths did not terminate (cycle or bad indices)')
    return ids, pts


def calculate(nextx, nexty, area, split_threshold=10000., independent_threshold=2000.):
    if not np.isfinite([split_threshold,independent_threshold]).all() or not 0 < independent_threshold <= split_threshold:
        raise ValueError('Require finite 0 < independent_threshold <= split_threshold')
    split_threshold=np.float32(split_threshold);independent_threshold=np.float32(independent_threshold)
    if not np.isfinite([split_threshold,independent_threshold]).all() or independent_threshold<=0:
        raise ValueError('Thresholds must be representable as positive Fortran REAL values')
    nextx,nexty,area=np.asarray(nextx),np.asarray(nexty),np.asarray(area,dtype='f4')
    if nextx.shape!=nexty.shape or area.shape!=nextx.shape or area.ndim!=2 or not area.size:
        raise ValueError('Nonempty 2D grid shapes must match')
    if nextx.dtype.kind not in 'iu' or nexty.dtype.kind not in 'iu':raise ValueError('nextxy indices must be integers')
    ny,nx=area.shape;n=nx*ny
    if n>np.iinfo('i4').max:raise ValueError('Grid exceeds int32 node/ID range')
    x=nextx.ravel();y=nexty.ravel();a=area.ravel()
    land=np.isfinite(a)&(a>0)
    links=(x>=1)&(x<=nx)&(y>=1)&(y<=ny)
    terminal=np.isin(x,[-9,-10])&(x==y)
    if np.any(land&~(links|terminal)):raise ValueError('Invalid downstream indices or unsupported terminal on land')
    if np.any(links&~land):raise ValueError('Downstream link originates on no-data/ocean')
    src=np.flatnonzero(links&land)
    dest=((y[src].astype('i8')-1)*nx+x[src].astype('i8')-1).astype('i4')
    if np.any(dest==src):raise ValueError('Found self-referential nextxy cell')
    if np.any(~land[dest]):raise ValueError('Downstream link points to no-data/ocean')
    downstream=np.full(n,-1,dtype='i4');downstream[src]=dest
    # Check the original network, before cuts could accidentally hide a cycle.
    propagate(downstream,np.zeros(n,dtype=bool),n)
    original_terminal = np.isin(x,[-9,-10]) & land
    # Match the supplied Fortran exactly: both comparisons are STRICT >.
    cut = np.zeros(n,dtype=bool)
    cut[src] = (a[src] > split_threshold) & (a[dest] > a[src] + split_threshold)
    main_outlet = cut | (original_terminal & (a >= split_threshold))
    # Step 1: reproduce the original Fortran mask for requested main threshold.
    stage1, main_pts = propagate(downstream, main_outlet, n)
    # Step 2: only independent, previously unclassified terminal river systems.
    independent_outlet = original_terminal & (a >= independent_threshold) & (a < split_threshold) & (stage1==0)
    all_outlets = main_outlet | independent_outlet
    final, outlets = propagate(downstream, all_outlets, n,
                               np.concatenate([main_pts, np.flatnonzero(independent_outlet)]))
    if not np.array_equal(final[stage1>0], stage1[stage1>0]):
        raise AssertionError('Adding independent basins changed existing main-basin IDs')
    if np.any((final>0)&~land): raise AssertionError('Sea cell was assigned a basin')
    if np.any((stage1==0)&(final>0)&~independent_outlet&~land):
        raise AssertionError('Invalid independent basin assignment')
    return dict(stage1=stage1.reshape(ny,nx), ids=final.reshape(ny,nx),
                outlets=outlets, main_count=len(main_pts), independent_count=int(independent_outlet.sum()),
                cut=cut, original_terminal=original_terminal, area=area, land=land.reshape(ny,nx))


def write_ctl(path,name,var,nx,ny,gsize,west,south,undef=-9999,integer=False):
    code='-1,40,4,-1' if integer else '99'
    path.write_text(f'dset ^{name}\nundef {undef}\ntitle CaMa-Flood subbasin\noptions yrev little_endian\n'
        f'xdef {nx} linear {west+gsize/2:.10f} {gsize:.10f}\n'
        f'ydef {ny} linear {south+gsize/2:.10f} {gsize:.10f}\n'
        'tdef 1 linear 00Z01jan2000 1yr\nzdef 1 linear 1 1\n'
        f'vars 1\n{var} 1 {code} Sub-basin data\nENDVARS\n')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def visualization_directory(directory):
    """Reject writes/background use in the repository's model-map namespace."""
    directory = Path(directory).resolve()
    model_root = (Path(__file__).resolve().parents[1] / 'cama-flood').resolve()
    if directory == model_root or model_root in directory.parents:
        raise ValueError('Model map directory cannot be used for visualization preparation; configure VIS_MAP_DIR')
    return directory


def output_paths(map_dir, subbasin_file=None, figure_dir=None):
    """Keep the mask and its sidecars directly in the selected map directory."""
    map_dir=visualization_directory(map_dir)
    mask=Path(subbasin_file) if subbasin_file is not None else Path('subbasin.bin')
    if not mask.is_absolute():mask=map_dir/mask
    if mask.parent.resolve()!=map_dir or mask.suffix!='.bin':
        raise ValueError('Sub-basin filename must be a .bin file directly under the map directory')
    targets=[mask,mask.with_suffix('.ctl'),mask.with_suffix('.json')]
    inputs={ (map_dir/name).resolve() for name in INPUT_NAMES }
    if any(p.resolve() in inputs for p in targets):raise ValueError('Sub-basin output overlaps map inputs')
    figures=Path(figure_dir) if figure_dir is not None else map_dir/'figure'
    if not figures.is_absolute():figures=map_dir/figures
    if figures.is_symlink() or figures.resolve()!=map_dir/'figure':
        raise ValueError('Figure directory must be figure/ inside the map directory')
    return mask,figures


def check_targets(targets,overwrite):
    for target in targets:
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f'Unsafe output target: {target}')
        if target.exists() and not overwrite:
            raise FileExistsError(f'Output exists; overwrite disabled: {target}')


def publish_files(pairs,overwrite):
    """Replace only owned files; keep backups if ordinary rollback also fails."""
    check_targets([target for source,target in pairs],overwrite)
    backup=Path(tempfile.mkdtemp(prefix='.subbasin-backup-',dir=pairs[0][1].parent))
    originals={};installed=[];retain_backup=False
    try:
        for i,(source,target) in enumerate(pairs):
            if target.exists():
                saved=backup/str(i);shutil.copy2(target,saved);originals[target]=saved
        try:
            for source,target in pairs:
                target.parent.mkdir(parents=True,exist_ok=True)
                if overwrite:os.replace(source,target)
                else:os.link(source,target)
                installed.append(target)
        except BaseException:
            try:
                for target in reversed(installed):
                    if target in originals:os.replace(originals[target],target)
                    else:target.unlink()
            except BaseException as exc:
                retain_backup=True
                raise RuntimeError(f'Rollback failed; originals retained at {backup}') from exc
            raise
    finally:
        if not retain_backup:shutil.rmtree(backup)


def write_calculation(mask,grid,r,split_threshold,independent_threshold,input_hashes):
    nx,ny,step,west,east,south,north=grid
    ids=r['ids'];pts=r['outlets'];a=r['area'].ravel()
    ids.astype('<i4').tofile(mask)
    write_ctl(mask.with_suffix('.ctl'),mask.name,'subid',nx,ny,step,west,south,undef=0,integer=True)
    selected=ids>0
    summary=dict(algorithm='CaMa get_subbasin primary + unassigned independent terminal basins; no merging',
        split_threshold_km2=float(np.float32(split_threshold)),independent_min_uparea_km2=float(np.float32(independent_threshold)),
        nx=nx,ny=ny,resolution=step,extent=[west,east,south,north],input_sha256=input_hashes,
        input_uparea_units='m2',area_arithmetic='float32 positive-area multiplication by float32(1e-6), like Fortran REAL',
        storage='little-endian int32 IDs; north-first; CTL yrev',
        subbasin_file=mask.name,subbasin_sha256=digest(mask),
        outlet_uparea_km2=[None]+[float(value) for value in a[pts]],
        id_unassigned=0,outlet_area_undef=-9999,primary_count=r['main_count'],small_independent_count=r['independent_count'],
        total_subbasins=len(pts),land_cells=int(r['land'].sum()),assigned_cells=int(selected.sum()),
        unassigned_land_cells=int((r['land']&~selected).sum()),
        area_meaning='Upstream area at downstream outlet; not the incremental area of this sub-basin',
        reference='legacy/cama/get_subbasin.F90; adapted owner-supplied simple Python ZIP',
        safety='Negative terminal indices guarded; invalid links and original-network cycles rejected; nonpositive primary labels normalized to 0')
    mask.with_suffix('.json').write_text(json.dumps(summary,indent=2)+'\n')
    return summary


def run(map_dir,subbasin_file=None,split_threshold=10000.,independent_threshold=2000.,overwrite=True,make_plots=False,figure_dir=None):
    map_dir=visualization_directory(map_dir)
    mask,figures=output_paths(map_dir,subbasin_file,figure_dir)
    targets=[mask,mask.with_suffix('.ctl'),mask.with_suffix('.json')]
    if make_plots:targets += [figures/name for name in ('subbasin_outlet_area.png','subbasin_ids.png')]
    check_targets(targets,overwrite)
    grid=params(map_dir/'params.txt')
    x,y,area=read_grids(map_dir,*grid[:2]);r=calculate(x,y,area,split_threshold,independent_threshold)
    hashes={name:digest(map_dir/name) for name in INPUT_NAMES}
    # Shared lock: all mask names use the same final figure names.
    lock=map_dir/'.subbasin-workflow.lock';lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.subbasin-stage-',dir=map_dir) as temporary:
            work=Path(temporary);staged_mask=work/mask.name
            summary=write_calculation(staged_mask,grid,r,split_threshold,independent_threshold,hashes)
            pairs=[(work/target.name,target) for target in targets[:3]]
            if make_plots:
                if __package__:from .plot_subbasin import render
                else:from plot_subbasin import render
                render(map_dir,staged_mask,work/'figure',overwrite=False)
                pairs += [(work/'figure'/target.name,target) for target in targets[3:]]
            publish_files(pairs,overwrite)
    finally:lock.rmdir()
    print(f'Primary sub-basins: {r["main_count"]:,}; small independent: {r["independent_count"]:,}; total: {len(r["outlets"]):,}',flush=True)
    print(f'Assigned cells: {summary["assigned_cells"]:,}; unassigned land: {summary["unassigned_land_cells"]:,}\nMask: {mask}',flush=True)
    if make_plots:print(f'Figures: {figures}',flush=True)
    return r


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--vis-map-dir','--map-dir',dest='map_dir',required=True,type=Path);p.add_argument('--subbasin-file',type=Path)
    p.add_argument('--figure-dir',type=Path)
    p.add_argument('--split-threshold-km2',default=10000.,type=float)
    p.add_argument('--independent-min-uparea-km2',default=2000.,type=float)
    p.add_argument('--overwrite',default='true',choices=['true','false']);p.add_argument('--plot',action='store_true')
    v=p.parse_args(argv)
    try:run(v.map_dir,v.subbasin_file,v.split_threshold_km2,v.independent_min_uparea_km2,v.overwrite=='true',v.plot,v.figure_dir)
    except (ValueError,OSError,RuntimeError,AssertionError) as exc:print(f'ERROR: {exc}',file=sys.stderr);return 1
    return 0

if __name__=='__main__':sys.exit(main())
