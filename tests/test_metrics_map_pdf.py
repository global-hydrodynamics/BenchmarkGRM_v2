"""Focused s14 checks: saved-result joins, map conventions, colors and pagination."""
import json
import shutil
from pathlib import Path
import subprocess
import sys

import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np
import pytest
from metrics.scripts import plot_metrics_map_pdf as plot
from metrics.scripts import calc_improvement as calc
from test_improvement import evaluation, options, edit_csv
from test_subbasin import write_map
from map.scripts import calc_subbasin

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def results(evaluation):
    # Reorder a comparison before creating saved IMI. IDs, not positions, must join.
    edit_csv(evaluation['metrics'][1], lambda rows: list(reversed(rows)))
    settings = options(evaluation)
    settings['output_dir'] = evaluation['root']/'comparison/GRDC_test_daily'
    calc.run(**settings)
    return evaluation


@pytest.fixture
def background(tmp_path):
    x = np.array([[2,-9],[-9,-9999]], 'i4')
    y = np.array([[1,-9],[-9,-9999]], 'i4')
    area = np.array([[15000,20000],[3000,-9999]], 'f4')
    directory = write_map(tmp_path/'map', x, y, area)
    calc_subbasin.run(directory)
    return directory


def load(results):
    return plot.prepare(results['root'], 'nat', ['lev', 'new'], 'GRDC_test')


def test_exact_ids_coordinates_and_no_scientific_recalculation(results, monkeypatch):
    monkeypatch.setattr(calc, 'run', lambda **kwargs: pytest.fail('No IMI calculation in plotter'))
    data = load(results)
    assert data.experiments == ('nat', 'lev', 'new')
    assert data.coordinates['002'] == (10., 0.)
    assert data.coordinates['001'] == (11., 1.)
    assert '2' not in data.coordinates
    assert list(data.metrics['lev'])[0] != list(data.metrics['nat'])[0]
    assert data.improvements['lev']['002']['NS_imi'] == calc.read_rows(
        results['root']/'comparison/GRDC_test_daily/lev_vs_nat.csv')['002']['NS_imi']


def test_common_valid_all_valid_nan_and_unsupported(results):
    data = load(results)
    data.metrics['nat']['002']['status'] = 'partial_metrics'
    data.improvements['lev']['002']['NS_imi'] = 'nan'
    common = plot.panel_values(data, 'NS', 'common_valid')
    assert all(set(values) == {'001'} for values in common.values())
    separate = plot.panel_values(data, 'NS', 'all_valid')
    assert set(separate['absolute', 'nat']) == {'001','002'}
    assert set(separate['imi', 'lev']) == {'001'}
    data.metrics['lev']['extra'] = dict(data.metrics['lev']['002'], NS='.3')
    data.coordinates['extra'] = (12.,3.)
    assert 'extra' in plot.panel_values(data,'NS','all_valid')['absolute','lev']
    assert 'extra' not in plot.panel_values(data,'NS','common_valid')['absolute','lev']
    # Unsupported dimensional IMI does not remove valid absolute observations.
    dimensional = plot.panel_values(data, 'bias', 'common_valid')
    assert len(dimensional['absolute', 'nat']) == 2
    assert dimensional['imi', 'lev'] == dimensional['imi', 'new'] == {}


def test_saved_provenance_and_conflicting_observation_coordinates(results):
    path = results['metrics'][1]
    edit_csv(path, lambda rows: [dict(row, latitude='85') if row['station_id']=='002' else row for row in rows])
    with pytest.raises(ValueError, match='coordinates'): load(results)
    edit_csv(path, lambda rows: [dict(row, latitude='0') if row['station_id']=='002' else row for row in rows])
    # Still reject a stale source hash even when the coordinate conflict is removed.
    with pytest.raises(ValueError, match='stale'): load(results)


def test_orientation_outlet_area_units_connected_rivers_and_gray(background):
    bg = plot.load_background(background, river_min_uparea_km2=12000.)
    assert bg.extent == (10., 10.5, 49.5, 50.)
    np.testing.assert_array_equal(bg.rgba[0,0], bg.rgba[0,1])  # full outlet area, not local area
    assert bg.rgba[0,0,0] < bg.rgba[1,0,0]  # 20000 versus 3000 km2
    assert 75 <= bg.rgba[0,0,0] <= 180
    np.testing.assert_array_equal(bg.rgba[1,1], [255,255,255,255])
    np.testing.assert_allclose(bg.rivers, [[[10.125,49.875],[10.375,49.875]]])
    assert plot.load_background(background, river_min_uparea_km2=50000).rivers.shape == (0,2,2)


def test_dateline_links_are_split_at_map_edges():
    grid = (4,1,90.,-180.,180.,-45.,45.)
    segments = plot.river_segments(np.array([[4,-9999,-9999,-9]]),
        np.array([[1,-9999,-9999,-9]]),np.array([[60000.,-9999,-9999,90000.]]),grid,50000.)
    assert segments.shape == (2,2,2)
    assert np.all(np.abs(segments[:,1,0]-segments[:,0,0]) <= 180)
    assert set(segments[:,:,0].ravel()) == {-180.,180.,-135.,135.}


def test_stale_map_metadata_rejected(background):
    path = background/'uparea.ctl'; path.write_text(path.read_text()+'\n* changed input\n')
    with pytest.raises(ValueError, match='map inputs changed'): plot.load_background(background)


def test_metric_specific_shared_scales_dimensional_strategy_and_imi_colors(results):
    data = load(results)
    norm, _, info = plot.absolute_style(data, 'NS')
    assert (norm.vmin,norm.vmax) == (-1,1)
    assert plot.absolute_style(data, 'rmse_nor')[2]['limits'] == [0.,2.]
    assert plot.absolute_style(data, 'bias', bias_limit=100)[2]['limits'] == [-100,100]
    style = plot.absolute_style(data, 'rmse')[2]
    expected = np.percentile([v for table in data.metrics.values() for v in plot.valid_values(table,'rmse').values()],95)
    assert style['limits'] == pytest.approx([0,expected])
    signed = TwoSlopeNorm(vmin=-.5,vcenter=0,vmax=.5)
    red, white, blue = plot.IMI_CMAP(signed(np.array([-.5,0,.5])))
    assert red[0] > red[2] and blue[2] > blue[0]
    np.testing.assert_allclose(white,[1,1,1,1])
    assert plot.colorbar_extension([-2,3], norm) == 'both'


@pytest.mark.parametrize('comparisons,pages', [(1,1),(2,1),(3,2),(6,3)])
def test_multiple_comparison_layout(comparisons,pages):
    experiments = ('base', *(f'c{i}' for i in range(comparisons)))
    groups = plot.page_groups(experiments,3)
    assert len(groups) == pages
    assert all(g[0] == ('absolute','base') and len(g) <= 5 for g in groups)
    assert [e for group in groups for mode,e in group if mode=='imi'] == list(experiments[1:])
    assert len(plot.page_groups(experiments,1)) == comparisons


def test_pdf_generation_shared_norm_counts_na_and_source_preservation(results,background,tmp_path,monkeypatch):
    data = load(results); bg = plot.load_background(background)
    values = plot.panel_values(data,'NS','common_valid'); style = plot.absolute_style(data,'NS')
    fig = plot.draw_page(data,bg,'NS',plot.page_groups(data.experiments)[0],values,style,map_zoom=1.)
    maps = [ax for ax in fig.axes if ax.images]
    assert len(maps)==5
    assert all(maps[i].collections[1].norm is style[0] for i in [0,1,3])
    assert all(ax.get_xlim()==(10.,10.5) and ax.get_ylim()==(49.5,50.) for ax in maps)
    plt.close(fig)
    # The short one-row page must leave room between colorbar labels and footer.
    fig = plot.draw_page(data,bg,'NS',plot.page_groups(('nat','lev'))[0],values,style)
    fig.canvas.draw(); renderer = fig.canvas.get_renderer()
    footer = next(t for t in fig.texts if t.get_text().startswith('Baseline:'))
    assert all(not footer.get_window_extent(renderer).overlaps(ax.xaxis.label.get_window_extent(renderer))
               for ax in fig.axes if not ax.images)
    plt.close(fig)
    # The global-layout PDF uses the distributed visualization map. The native
    # small-grid assertions above exercise the unprojected full-extent mode.
    background = ROOT/'map/visualization/cama_glb_15min'
    bg = plot.load_background(background)
    original = plot.load_background; calls=[]
    def load_once(*args,**kwargs): calls.append(1); return original(*args,**kwargs)
    monkeypatch.setattr(plot,'load_background',load_once)
    sources = (*data.sources, *bg.sources); before = {p:plot.source_digest(p) for p in sources}
    out = tmp_path/'fig/global.pdf'
    opts = dict(metrics_root=results['root'],map_dir=background,output_file=out,
                baseline='nat',compare=['lev','new'],obs_product='GRDC_test',metrics='NS bias',map_projection='platecarree')
    metadata = plot.run(**opts)
    assert len(calls)==1 and len(metadata['pages'])==2
    if shutil.which('pdftotext') and shutil.which('pdfinfo'):
        info = subprocess.check_output(['pdfinfo',str(out)],text=True)
        assert any(line.split()==['Pages:','2'] for line in info.splitlines())
        text = subprocess.check_output(['pdftotext','-f','2','-l','2',str(out),'-'],text=True)
        assert 'N/A: dimensional IMI unsupported' in text
    assert all(p.stat().st_size > 0 for p in [out,out.with_suffix('.json')])
    assert before == {p:plot.source_digest(p) for p in sources}
    first = out.read_bytes()
    with pytest.raises(FileExistsError):plot.run(**opts)
    assert out.read_bytes()==first
    assert not list(out.parent.glob('.metrics-map-*'))


def test_shell_portability(results,background,tmp_path):
    # Exercise the distributed visualization map; the tiny regional fixture
    # is unsuitable for the deliberately negative global-layout panel gap.
    background=ROOT/'map/visualization/cama_glb_15min'
    scripts = tmp_path/'wrapper/scripts'; scripts.parent.mkdir()
    scripts.symlink_to(ROOT/'metrics/scripts',target_is_directory=True)
    script = scripts.parent/'s14-GRDC_dummy_map.sh'
    text = (ROOT/'metrics/s14-GRDC_dummy_map.sh').read_text()
    for old,new in [('OBS_PRODUCT="GRDC_dummy"','OBS_PRODUCT="GRDC_test"'),
                    ('BASELINE="glb_15min_kine"','BASELINE="nat"'),('COMPARE="glb_15min_full glb_15min_nofld"','COMPARE="lev new"'),
                    ('METRICS="all"','METRICS="NS"'),('MAP_PROJECTION="robinson"','MAP_PROJECTION="platecarree"'),('PYTHON="python3"',f'PYTHON="{sys.executable}"'),
                    ('METRICS_ROOT="${REPO_DIR}/metrics/${DATASET}"',f'METRICS_ROOT="{results["root"]}"'),
                    ('VIS_MAP_DIR="${REPO_DIR}/map/visualization/${VIS_MAP}"',f'VIS_MAP_DIR="{background}"')]:
        text = text.replace(old,new)
    script.write_text(text)
    done = subprocess.run(['bash',str(script)],cwd=tmp_path,capture_output=True,text=True)
    assert done.returncode==0,done.stderr
    assert (results['root']/'figure/GRDC_test_daily_global_metrics.pdf').is_file()


def global_background():
    rgba = np.full((36,72,4),255,dtype='uint8'); land = np.zeros((36,72),dtype=bool)
    locations = [(-160,65),(175,65),(140,36),(174,-42),(145,-30),(-70,-50),(-60,-5),(20,5)]
    for lon,lat in locations:
        row,col=int((90-lat)//5),int((lon+180)//5)
        land[row,col]=True;rgba[row,col,:3]=110
    rivers = np.array([[[140.,36.],[141.,35.]]])
    return plot.Background(rgba,(-180,180,-90,90),rivers,(),land),dict(enumerate(locations))


@pytest.mark.skipif(not shutil.which('proj'),reason='Optional PROJ executable needed for Robinson')
def test_robinson_control_roundtrip_and_shifted_seam():
    projection=plot.Projection('robinson')
    control=projection.forward(np.array([[0.,0.],[180.,0.],[0.,90.],[140.,35.]]))
    np.testing.assert_allclose(control,[[0,0],[16986804.1638,0],[0,8615503.3],[12454913.9306,3739128.3069]],atol=.01)
    points=np.array([[-160.,65.],[175.,65.],[140.,36.],[174.,-42.],[145.,-30.],[-70.,-50.]])
    np.testing.assert_allclose(projection.inverse(projection.forward(points)),points,atol=5e-5)
    rotated=plot.Projection('robinson',90.)
    np.testing.assert_allclose(rotated.inverse(rotated.forward(points)),points,atol=5e-5)
    segments=plot.projected_rivers(np.array([[[-95.,10.],[-85.,10.]]]),rotated)
    assert segments.shape==(2,2,2)
    assert np.all(np.abs(segments[:,1,0]-segments[:,0,0])<2e6)


@pytest.mark.skipif(not shutil.which('proj'),reason='Optional PROJ executable needed for Robinson')
def test_land_crop_guards_continents_all_stations_and_user_limits():
    bg,stations=global_background()
    stations['outside_selection'] = (-179.,-48.)
    for central in [0.,93.1]:
        view=plot.project_background(bg,stations,central_longitude=central,map_limits=(-1e6,1e6,-1e6,1e6))
        ny,nx=bg.land.shape;iy,ix=np.where(bg.land)
        corners=np.concatenate([np.column_stack([-180+(ix+ox)*5,90-(iy+oy)*5])
                                for ox,oy in [(0,0),(0,1),(1,0),(1,1)]])
        projected=view.projection.forward(corners)
        all_points=np.concatenate([projected,np.array(list(view.coordinates.values()))])
        assert np.all(all_points[:,0]>=view.extent[0]) and np.all(all_points[:,0]<=view.extent[1])
        assert np.all(all_points[:,1]>=view.extent[2]) and np.all(all_points[:,1]<=view.extent[3])
        np.testing.assert_allclose(view.rivers,view.projection.forward(bg.rivers))
        assert view.rgba[...,:3].min()==110 and view.rgba[...,:3].max()==255
    full=plot.project_background(bg,stations,crop_mode='full')
    cropped=plot.project_background(bg,stations)
    assert cropped.extent[3]-cropped.extent[2] < full.extent[3]-full.extent[2]


def test_platecarree_and_missing_proj_fallback(monkeypatch):
    bg,stations=global_background()
    view=plot.project_background(bg,stations,'platecarree','full')
    np.testing.assert_array_equal(view.rgba,bg.rgba)
    np.testing.assert_allclose(view.projection.forward([[140,35]]),[[140,35]])
    monkeypatch.setattr(plot.shutil,'which',lambda name:None)
    with pytest.raises(ValueError,match='PROJ'):plot.Projection('robinson')
    assert plot.Projection('platecarree').name=='platecarree'


@pytest.mark.skipif(not shutil.which('proj'),reason='Optional PROJ executable needed for Robinson')
def test_projected_panels_marker_defaults_equal_aspect_and_colorbar_spacing(results):
    data=load(results);bg,stations=global_background();stations.update(data.coordinates)
    view=plot.project_background(bg,stations)
    values=plot.panel_values(data,'NS','common_valid');style=plot.absolute_style(data,'NS')
    for group in [plot.page_groups(('nat','lev'))[0],plot.page_groups(data.experiments)[0]]:
        # Full-extent geometry is explicit; default zoom is covered by migration rendering.
        fig=plot.draw_page(data,view,'NS',group,values,style,map_zoom=1.)
        fig.canvas.draw();renderer=fig.canvas.get_renderer()
        maps=[ax for ax in fig.axes if ax.images]
        for ax in maps:
            np.testing.assert_allclose(ax.get_xlim(),view.extent[:2],rtol=0,atol=1e-8)
            np.testing.assert_allclose(ax.get_ylim(),view.extent[2:],rtol=0,atol=1e-8)
            scatter=ax.collections[1]
            assert scatter.get_sizes()[0]==18 and scatter.get_linewidths()[0]==.25 and scatter.get_alpha()==1
            assert ax.get_data_ratio()==pytest.approx((view.extent[3]-view.extent[2])/(view.extent[1]-view.extent[0]))
        bars=[ax for ax in fig.axes if not ax.images]
        for ax,bar in zip(maps,bars):
            box=ax.get_position()
            # Include extension tips; Matplotlib shortens the inner color axes.
            cb=bar.spines['outline'].get_window_extent(renderer).transformed(fig.transFigure.inverted())
            assert cb.width == pytest.approx(.68*box.width)
            assert (cb.x0+cb.x1)/2 == pytest.approx((box.x0+box.x1)/2)
            assert box.x0 < cb.x0 < cb.x1 < box.x1
        if len(maps)==3:
            gap=maps[1].get_position().x0-maps[0].get_position().x1
            assert gap*fig.get_figwidth() < .05
            assert maps[0].get_position().width*fig.get_figwidth() == pytest.approx(5.4)
        footer=next(t for t in fig.texts if t.get_text().startswith('Baseline:'))
        assert all(not footer.get_window_extent(renderer).overlaps(ax.xaxis.label.get_window_extent(renderer))
                   for ax in fig.axes if not ax.images)
        plt.close(fig)
