"""s13 consumes saved comparisons for multiple model series without recalculation."""
import csv
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np
import pytest
pytest.importorskip('matplotlib')
from metrics.scripts import plot_hydrograph_pdf as plot
from metrics.scripts import calc_improvement as calc
from test_improvement import evaluation, options, edit_csv


@pytest.fixture
def plot_inputs(evaluation):
    outputs=calc.run(**options(evaluation))
    return dict(obs_file=evaluation['obs'],obs_stations_file=evaluation['stations'],station_list=evaluation['selection'],
        baseline='nat',compare=['lev','new'],model_files=evaluation['models'],metrics_files=evaluation['metrics'],
        improvement_files=[pair[0] for pair in outputs],start_date='2001-01-01',end_date='2001-01-04',obs_product='GRDC_test')


def test_saved_imi_display_sort_colors_and_dates(plot_inputs,monkeypatch):
    edit_csv(plot_inputs['improvement_files'][0],lambda rows:[dict(row,NS_imi={'002':'2.5','001':'-10','003':'nan'}[row['station_id']]) for row in rows])
    monkeypatch.setattr(calc,'run',lambda **kwargs:pytest.fail('Plot must not recalculate Improvement'))
    data=plot.prepare(**plot_inputs)
    assert data.experiments==('nat','lev','new')
    assert data.colors[:3]==plot.COLORS and len(set(data.colors))==4
    assert plot.sort_stations(data,'imi','desc','lev','NS')==['002','001','003']
    assert plot.sort_stations(data,'imi','asc','lev','NS')==['001','002','003']
    assert plot.table_cells(data,'002')[3][3]=='+2.5'
    assert plot.table_cells(data,'003')[3][3]=='N/A'
    np.testing.assert_equal(data.values[0,:,0],[2,4,8,6])
    np.testing.assert_equal(data.values[1,:,0],[3,4,7,5])
    np.testing.assert_equal(data.values[2,:,0],[4,5,8,6])
    np.testing.assert_equal(data.values[3,:,0],[5,6,9,7])
    figure=plot.draw_page(data,0,'002')
    assert [line.get_color() for line in figure.axes[-1].lines]==list(data.colors)
    assert len(plot.table_cells(data,'002')[0])==6
    figure.clear()


@pytest.mark.parametrize('count,pages',[(1,3),(2,2),(4,1),(6,1),(12,1)])
def test_multiple_comparison_pagination_and_retention(plot_inputs,tmp_path,count,pages):
    path=tmp_path/f'{count}.pdf'
    summary=plot.run(**plot_inputs,output_file=path,stations_per_page=count,sort_by='imi',sort_metric='NS',sort_experiment='lev',sort_order='desc')
    assert summary['pages']==pages and summary['requested']==3
    if not shutil.which('pdftotext'):pytest.skip('Optional Poppler required for page text validation')
    text=subprocess.check_output(['pdftotext','-layout',str(path),'-'],text=True)
    assert len(text.rstrip('\f\n').split('\f'))==pages
    ids=re.findall(r'GRDC (\d{3})',text)
    assert sorted(ids)==['001','002','003']
    assert 'IMI' in text and 'B: nat' in text and 'C1: lev' in text and 'C2: new' in text


@pytest.mark.parametrize('problem',['absent','stale','wrong_pair'])
def test_missing_stale_or_wrong_imi_is_clear_error(plot_inputs,problem):
    if problem=='absent':plot_inputs['improvement_files'][0].unlink()
    elif problem=='stale':
        path=plot_inputs['metrics_files'][0];path.write_text(path.read_text()+'\n')
    else:
        edit_csv(plot_inputs['improvement_files'][0],lambda rows:[dict(row,comparison_experiment='wrong') for row in rows])
    with pytest.raises((ValueError,FileNotFoundError),match='s12'):
        plot.prepare(**plot_inputs)


def test_imi_sort_requires_supported_metric_and_comparison(plot_inputs,tmp_path):
    for experiment,metric in [('nat','NS'),('lev','bias'),('unconfigured','NS')]:
        with pytest.raises(ValueError):
            plot.run(**plot_inputs,output_file=tmp_path/'bad.pdf',sort_by='imi',sort_experiment=experiment,sort_metric=metric)


@pytest.mark.parametrize('count',[1,6,12])
def test_three_comparisons_layout_and_table_widths(plot_inputs,tmp_path,count):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from netCDF4 import Dataset
    metric=tmp_path/'third.csv';model=tmp_path/'third_model.nc'
    shutil.copy2(plot_inputs['metrics_files'][2],metric)
    shutil.copy2(plot_inputs['metrics_files'][2].with_suffix('.nc'),metric.with_suffix('.nc'))
    shutil.copy2(plot_inputs['model_files'][2],model)
    with Dataset(metric.with_suffix('.nc'),'a') as ds:ds.model_experiment='third'
    with Dataset(model,'a') as ds:ds.model_experiment='third'
    pair=calc.run(baseline_file=plot_inputs['metrics_files'][0],compare_files=[metric],baseline='nat',compare=['third'],
                  obs_product='GRDC_test',output_dir=tmp_path/'third_comparison')[0][0]
    plot_inputs['compare']=[*plot_inputs['compare'],'third']
    plot_inputs['model_files']=[*plot_inputs['model_files'],model]
    plot_inputs['metrics_files']=[*plot_inputs['metrics_files'],metric]
    plot_inputs['improvement_files']=[*plot_inputs['improvement_files'],pair]
    data=plot.prepare(**plot_inputs)
    assert len(data.experiments)==4 and len(set(data.colors))==5
    if count==1:figure=plot.draw_page(data,0,'002')
    else:figure=plot.draw_grid_page(data,list(data.stations),{ident:i for i,ident in enumerate(data.stations)},count,1,1,'test')
    canvas=FigureCanvasAgg(figure);canvas.draw();renderer=canvas.get_renderer()
    for legend in figure.legends:
        box=legend.get_window_extent(renderer)
        assert box.x0>=0 and box.x1<=figure.bbox.width
    if count==1:
        for table in figure.axes[0].tables:
            for cell in table.get_celld().values():
                text=cell.get_text().get_window_extent(renderer);bounds=cell.get_window_extent(renderer)
                assert text.width<=bounds.width and text.height<=bounds.height
    else:
        for axis in figure.axes:
            for text in axis.texts:
                box=text.get_window_extent(renderer)
                assert box.x0>=axis.bbox.x0-1 and box.x1<=axis.bbox.x1+1, (text.get_text(),box.bounds,axis.bbox.bounds)
                assert box.y0>=axis.bbox.y0-1 and box.y1<=axis.bbox.y1+1, (text.get_text(),box.bounds,axis.bbox.bounds)
    figure.clear()
