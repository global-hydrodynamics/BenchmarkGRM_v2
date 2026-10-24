"""Focused observation display checks; statistics are tested by wrapper fixtures."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
import xarray as xr
from scripts import show_map_grdc as plot
from matplotlib.collections import PathCollection


@pytest.mark.parametrize('means', [[0., -2., np.nan, 10.], [0., -2., np.nan, 0.]])
def test_compact_panels_zero_negative_missing_and_norms(tmp_path, monkeypatch, means):
    pytest.importorskip('cartopy')
    monkeypatch.setattr(plot, 'natural_earth_geometries', lambda _features, _borders=False: ())
    saved=[]
    monkeypatch.setattr(plt.Figure,'savefig',lambda fig,*args,**kwargs:saved.append(fig))
    stats=pd.DataFrame(dict(station_id=['0001','0002','0003','0004'],longitude=[-100,-30,45,150],
        latitude=[50,-10,30,-40],available_years=[1,1,0,2],first_valid_year=[2000,2000,np.nan,2001],
        last_valid_year=[2001,2001,np.nan,2002],mean_discharge_m3s=means))
    plot.plot_map(stats,tmp_path/'map.png',2000,2010,map_projection='platecarree')
    fig=saved[0];fig.canvas.draw()
    axes=[ax for ax in fig.axes if hasattr(ax, 'projection')]
    bars=[ax for ax in fig.axes if ax not in axes]
    assert len(axes)==len(bars)==4
    for ax,bar in zip(axes,bars):
        assert ax.projection.__class__.__name__ == 'PlateCarree'
        box,cb=ax.get_position(),bar.get_position(original=True)
        # Colorbars are positioned to 68% of their corresponding map axes.
        rendered_bar=bar.get_position()
        assert rendered_bar.width==pytest.approx(.68*box.width)
        assert (rendered_bar.x0+rendered_bar.x1)/2==pytest.approx((box.x0+box.x1)/2)
        scatters=[artist for artist in ax.collections if isinstance(artist,PathCollection)]
        assert all(scatter.get_sizes()[0]==18 for scatter in scatters)
    ax=axes[-1]
    assert next(t.get_text() for t in ax.texts if t.get_text().startswith('N ='))=='N = 3'
    # Scatter order: zero circles, negative triangles, positive colors, missing crosses.
    scatters=[artist for artist in ax.collections if isinstance(artist,PathCollection)]
    np.testing.assert_array_equal(scatters[0].get_offsets(),
        stats.loc[np.array(means)==0,['longitude','latitude']].to_numpy())
    np.testing.assert_array_equal(scatters[1].get_offsets(),[[-30,-10]])
    np.testing.assert_array_equal(scatters[-1].get_offsets(),[[45,30]])
    if means[-1]>0:
        assert scatters[2].norm.vmin==9 and scatters[2].norm.vmax==11
    first=[artist for artist in axes[0].collections if isinstance(artist,PathCollection)][0]
    assert first.norm.vmin==0 and first.norm.vmax==11


def test_missing_cartopy_message_is_actionable(monkeypatch):
    monkeypatch.setitem(__import__('sys').modules, 'cartopy', None)
    with pytest.raises(RuntimeError, match='Cartopy is required.*no CaMa-Flood map files'):
        plot.cartopy_modules()


def test_plot_cli_has_no_model_map_options():
    import inspect
    source=inspect.getsource(plot.main)
    assert '--subbasin-file' not in source
    assert '--map-dir' not in source


def test_observation_statistics_keep_valid_zero_and_missing_station(tmp_path):
    nc=tmp_path/'discharge.nc'
    csv=tmp_path/'stations.csv'
    xr.Dataset(
        {'discharge':(('time','station'),[[0.,np.nan],[np.nan,np.nan],[4.,np.nan]])},
        coords={'time':pd.date_range('2000-01-01',periods=3),
                'station':['0001','0002'],
                'station_id':('station',['0001','0002'])},
        attrs={'data_profile':'daily'},
    ).to_netcdf(nc,engine='scipy')
    pd.DataFrame({'station_id':['0001','0002'],'latitude':[10.,20.],
                  'longitude':[30.,40.]}).to_csv(csv,index=False)
    result=plot.metrics(nc,csv,2000,2000)
    assert result.station_id.tolist()==['0001','0002']
    assert result.n_valid_days.tolist()==[2,0]
    assert result.available_years.iloc[0]==pytest.approx(2/365.2425)
    assert result.first_valid_year.iloc[0]==2000
    assert result.last_valid_year.iloc[0]==pytest.approx(2000+2/366)
    assert result.mean_discharge_m3s.iloc[0]==2.
    assert result[['first_valid_year','last_valid_year','mean_discharge_m3s']].iloc[1].isna().all()
