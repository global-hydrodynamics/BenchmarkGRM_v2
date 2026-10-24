"""Small river graphs, native metadata, safe reruns and guarded Fortran comparison."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys

import numpy as np
import pytest
from map.scripts import calc_subbasin as calc
from map.scripts import plot_subbasin as plot

REPO=Path(__file__).resolve().parents[1]


def network():
    # Primary basin includes tiny headwaters; two independent small systems.
    x=np.array([[2,3,-9,5,-10,7,-9]],dtype='i4')
    y=np.array([[1,1,-9,1,-10,1,-9]],dtype='i4')
    a=np.array([[100,11000,30000,100,2500,100,1999]],dtype='f4')
    return x,y,a


def write_map(directory,x,y,area):
    directory.mkdir(parents=True,exist_ok=True);ny,nx=x.shape
    step=.25;west=10.;north=50.;south=north-ny*step;east=west+nx*step
    (directory/'params.txt').write_text(f'{nx}\n{ny}\n10\n{step}\n{west}\n{east}\n{south}\n{north}\n')
    np.stack([x,y]).astype('<i4').tofile(directory/'nextxy.bin')
    np.where(area>0,area*np.float32(1e6),area).astype('<f4').tofile(directory/'uparea.bin')
    calc.write_ctl(directory/'uparea.ctl','uparea.bin','area',nx,ny,step,west,south)
    text=(directory/'uparea.ctl').read_text().replace('^uparea.bin','^nextxy.bin').replace('vars 1\narea 1 99 Sub-basin data','vars 2\nvarx 1 -1,40,4,-1 X\nvary 1 -1,40,4,-1 Y')
    (directory/'nextxy.ctl').write_text(text)
    return directory


def hashes(directory):
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir() if p.is_file()}


def test_primary_headwaters_and_small_independent_basins():
    x,y,a=network();r=calc.calculate(x,y,a)
    assert r['main_count']==2 and r['independent_count']==1
    assert r['ids'].tolist()==[[1,1,2,3,3,0,0]]
    assert r['stage1'].tolist()==[[1,1,2,0,0,0,0]]
    assert np.array_equal(r['ids'][r['stage1']>0],r['stage1'][r['stage1']>0])
    assert np.array_equal(r['ids'],calc.calculate(x,y,a)['ids'])
    assert np.all(r['ids'].ravel()[r['outlets']]==np.arange(1,4))


@pytest.mark.parametrize('area,expected',[
    ([10000,20001,40000],[1,1,2]),  # current area equal threshold never cuts
    ([10001,20001,30001],[1,1,1]),  # exact downstream area increase never cuts
    ([10001,20002,30003],[1,2,3]),  # both comparisons strictly greater
])
def test_strict_fortran_comparisons(area,expected):
    r=calc.calculate(np.array([[2,3,-9]],'i4'),np.array([[1,1,-9]],'i4'),np.array([area],'f4'))
    assert r['stage1'].ravel().tolist()==expected


def test_exact_terminal_thresholds():
    x=np.array([[-9,-10,-9,-10]],'i4');a=np.array([[10000,2000,1999,1]],'f4')
    r=calc.calculate(x,x,a)
    assert r['stage1'].tolist()==[[1,0,0,0]]
    assert r['ids'].tolist()==[[1,2,0,0]]


def test_confluences_without_area_jump_are_not_generic_splits():
    x=np.array([[3,3,-9]],'i4');y=np.array([[1,1,-9]],'i4');a=np.array([[11000,11000,20000]],'f4')
    assert calc.calculate(x,y,a)['ids'].tolist()==[[1,1,1]]


@pytest.mark.parametrize('problem',['cycle','self','outside','bad_sentinel','ocean_target','noninteger'])
def test_invalid_connectivity_fails_safely(problem):
    x=np.array([[2,-9]],'i4');y=np.array([[1,-9]],'i4');a=np.array([[100,15000]],'f4')
    if problem=='cycle':x[0,1]=1;y[0,1]=1
    elif problem=='self':x[0,0]=1
    elif problem=='outside':x[0,0]=3
    elif problem=='bad_sentinel':y[0,1]=-10
    elif problem=='ocean_target':a[0,1]=-9999
    else:x=x.astype(float)
    with pytest.raises((ValueError,RuntimeError)):calc.calculate(x,y,a)


@pytest.mark.parametrize('split,independent',[(0,1),(10,20),(np.inf,2),(10,np.nan),(-1,-2)])
def test_invalid_thresholds(split,independent):
    with pytest.raises(ValueError):calc.calculate(*network(),split,independent)


def test_native_io_schemas_orientation_rerun_and_source_preservation(tmp_path):
    x=np.array([[2,-9],[-9,-9999]],'i4');y=np.array([[1,-9],[-9,-9999]],'i4')
    a=np.array([[100,20000],[3000,-9999]],'f4')
    map_dir=write_map(tmp_path/'map',x,y,a);before=hashes(map_dir)
    calc.run(map_dir,make_plots=True)
    summary=json.loads((map_dir/'subbasin.json').read_text())
    assert summary['primary_count']==1 and summary['small_independent_count']==1
    assert summary['assigned_cells']==3 and summary['unassigned_land_cells']==0
    assert summary['outlet_uparea_km2']==[None,20000.,3000.]
    assert '-1,40,4,-1' in (map_dir/'subbasin.ctl').read_text()
    assert 'undef 0' in (map_dir/'subbasin.ctl').read_text()
    assert np.fromfile(map_dir/'subbasin.bin','<i4').reshape(2,2).tolist()==[[1,1],[2,0]]
    assert set(p.name for p in map_dir.iterdir())==set(before)|{'subbasin.bin','subbasin.ctl','subbasin.json','figure'}
    assert set(p.name for p in (map_dir/'figure').iterdir())==set(plot.PNG_NAMES)
    first=hashes(map_dir);figures=hashes(map_dir/'figure')
    with pytest.raises(FileExistsError):calc.run(map_dir,overwrite=False,make_plots=True)
    calc.run(map_dir,make_plots=True)
    assert hashes(map_dir)==first and hashes(map_dir/'figure')==figures
    assert all(hashes(map_dir)[name]==value for name,value in before.items())
    assert not list(map_dir.glob('.subbasin-*'))
    # Standalone plotting reads the specified mask and minimal JSON sidecar.
    plot.render(map_dir,map_dir/'subbasin.bin',overwrite=True)
    assert hashes(map_dir/'figure')==figures


def test_calculation_or_render_failure_preserves_previous_product(tmp_path,monkeypatch):
    map_dir=write_map(tmp_path/'map',*network());calc.run(map_dir)
    before=hashes(map_dir)
    def fail(*args,**kwargs):raise RuntimeError('synthetic drawing failure')
    monkeypatch.setattr(plot,'render',fail)
    with pytest.raises(RuntimeError,match='synthetic drawing'):calc.run(map_dir,make_plots=True)
    assert hashes(map_dir)==before and not list(map_dir.glob('.subbasin-*'))
    for name in ['nextxy.bin','uparea.bin','../outside.bin','nested/mask.bin']:
        with pytest.raises(ValueError):calc.run(map_dir,name)
    (map_dir/'foreign.txt').write_text('protect')
    calc.run(map_dir)
    assert (map_dir/'foreign.txt').read_text()=='protect'


def test_publication_failure_restores_previous_product(tmp_path,monkeypatch):
    map_dir=write_map(tmp_path/'map',*network());calc.run(map_dir)
    before=hashes(map_dir);original=calc.os.replace
    def fail(source,target):
        if Path(source).parent.name.startswith('.subbasin-stage-') and Path(target).suffix=='.json':
            raise OSError('synthetic publication failure')
        return original(source,target)
    monkeypatch.setattr(calc.os,'replace',fail)
    with pytest.raises(OSError,match='synthetic publication'):calc.run(map_dir,split_threshold=15000)
    assert hashes(map_dir)==before and not list(map_dir.glob('.subbasin-*'))


@pytest.mark.parametrize('case',['yrev','endian','type','extent','length'])
def test_bad_binary_metadata_rejected(tmp_path,case):
    directory=write_map(tmp_path/'map',*network())
    if case=='length':(directory/'uparea.bin').write_bytes(b'bad')
    else:
        path=directory/('nextxy.ctl' if case=='type' else 'uparea.ctl');s=path.read_text()
        s=s.replace({'yrev':'yrev ','endian':'little_endian','type':'-1,40,4,-1','extent':'xdef 7'}[case],
                    {'yrev':'','endian':'big_endian','type':'99','extent':'xdef 6'}[case]);path.write_text(s)
    with pytest.raises(ValueError):calc.run(directory)


def test_empty_assignment_maps_and_stable_hsv_colors(tmp_path):
    directory=write_map(tmp_path/'map',np.array([[-9]],'i4'),np.array([[-9]],'i4'),np.array([[10]],'f4'))
    calc.run(directory,make_plots=True)
    ids=np.array([[0,1,2,3,4]],'i4');areas=np.array([[-9999,2500,20000,200000,2000000]],'f4')
    colors=plot.id_colors(ids,areas);assert colors[0,0,3]==0
    np.testing.assert_array_equal(colors,plot.id_colors(ids,areas))
    import colorsys
    saturation=[colorsys.rgb_to_hsv(*color[:3])[1] for color in colors[0,1:]]
    assert saturation==sorted(saturation)


def test_shell_portability_and_options(tmp_path):
    directory=write_map(tmp_path/'map with spaces',*network());script=REPO/'map/s11-subbasin_map.sh'
    args=['bash',str(script),'--vis-map-dir',str(directory),'--python',sys.executable,'--overwrite','true']
    done=subprocess.run(args,cwd=tmp_path,capture_output=True,text=True)
    assert done.returncode==0,done.stderr
    assert (directory/'subbasin.bin').is_file()
    assert (directory/'figure/subbasin_ids.png').is_file()
    done=subprocess.run(args+['--subbasin-file','custom mask.bin'],cwd=tmp_path,capture_output=True,text=True)
    assert done.returncode==0,done.stderr
    assert (directory/'custom mask.bin').is_file()
    assert 'dset ^custom mask.bin' in (directory/'custom mask.ctl').read_text()
    assert json.loads((directory/'custom mask.json').read_text())['subbasin_file']=='custom mask.bin'
    assert set(p.name for p in (directory/'figure').iterdir())==set(plot.PNG_NAMES)
    assert not list(directory.glob('subbasin_split*'))
    done=subprocess.run(args+['--overwrite','false'],cwd=tmp_path,capture_output=True,text=True)
    assert done.returncode!=0 and 'overwrite disabled' in done.stderr
    done=subprocess.run(['bash',str(script),'--map-dir'],cwd=tmp_path,capture_output=True,text=True)
    assert done.returncode!=0 and 'requires a value' in done.stderr


def test_map_git_policy():
    for path,ignored in [('map/glb_15min/uparea.bin',False),('map/glb_15min/uparea.ctl',False),
                         ('map/glb_15min/nextxy.bin',False),('map/scripts/calc_subbasin.py',False),
                         ('map/glb_15min/subbasin.bin',True),('map/glb_15min/subbasin.json',True),
                         ('map/glb_15min/figure/subbasin_ids.png',True),
                         ('map/production/uparea.bin',True)]:
        result=subprocess.run(['git','check-ignore','--no-index','-q',path],cwd=REPO)
        assert result.returncode==(0 if ignored else 1)


def guarded_fortran_source():
    """Use original statements, guarding only unsafe terminal indexing; no colors."""
    source=(REPO/'legacy/cama/get_subbasin.F90').read_text()
    source=source[:source.index('      allocate(basin_size')]
    source=source.replace('            if( uparea(jx,jy)>uparea(ix,iy)+upa_thrs )then',
        '            if(jx>=1 .and. jx<=nx .and. jy>=1 .and. jy<=ny)then\n            if( uparea(jx,jy)>uparea(ix,iy)+upa_thrs )then')
    source=source.replace('              nexty(ix,iy)=-9\n            endif','              nexty(ix,iy)=-9\n            endif\n            endif')
    return source+"      open(19,file='../primary.bin',access='stream',form='unformatted')\n      write(19) basin\n      close(19)\n      end program calc_rivwth\n"


def test_primary_against_actual_bounds_checked_fortran(tmp_path):
    compiler=shutil.which('gfortran')
    if not compiler:pytest.skip('Optional gfortran required for compiled reference comparison')
    run_dir=tmp_path/'run';run_dir.mkdir()
    x,y,a=network();write_map(tmp_path,x,y,a)
    source=run_dir/'primary.F90';source.write_text(guarded_fortran_source())
    compiled=subprocess.run([compiler,'-O0','-fcheck=all',str(source),'-o',str(run_dir/'primary')],capture_output=True,text=True)
    assert compiled.returncode==0,compiled.stderr
    result=subprocess.run([str(run_dir/'primary'),'10000'],cwd=run_dir,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    native=np.fromfile(tmp_path/'primary.bin','<i4').reshape(x.shape)
    _,_,area=calc.read_grids(tmp_path,x.shape[1],x.shape[0])
    actual=calc.calculate(x,y,area)['stage1']
    np.testing.assert_array_equal(actual,np.where(native>0,native,0))
