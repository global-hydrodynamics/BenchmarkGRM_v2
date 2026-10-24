#!/usr/bin/env python3
"""Two map products: outlet upstream area and sub-basin IDs colored by area prominence."""
import argparse
import colorsys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, ListedColormap
from matplotlib.patches import Patch
import json
import tempfile
import sys
if __package__:
    from .calc_subbasin import params, read_grids, digest, INPUT_NAMES, publish_files, visualization_directory
else:
    from calc_subbasin import params, read_grids, digest, INPUT_NAMES, publish_files, visualization_directory

# User-tunable visual classes only; these do not change sub-basin calculations.
SIZE_CLASSES_KM2 = (10000., 100000., 1000000.)
HSV_STYLES = ((0.12,0.965), (0.35,0.88), (0.70,0.79), (0.88,0.73))
GOLDEN_HUE_STEP = 0.618033988749895
PNG_NAMES = ('subbasin_outlet_area.png','subbasin_ids.png')


def id_colors(ids, outlet_area, small=None, medium=None, large=None):
    small=SIZE_CLASSES_KM2[0] if small is None else small
    medium=SIZE_CLASSES_KM2[1] if medium is None else medium
    large=SIZE_CLASSES_KM2[2] if large is None else large
    if not 0 < small < medium < large: raise ValueError('Require ordered area-class thresholds')
    n = int(ids.max())
    representative = np.zeros(n+1, dtype='f4')
    ok=ids>0
    np.maximum.at(representative, ids[ok], outlet_area[ok])
    lut=np.zeros((n+1,4),dtype='f4')
    for sid in range(1,n+1):
        a=representative[sid]
        hue=(sid * GOLDEN_HUE_STEP) % 1
        if a < small: sat,val=HSV_STYLES[0]
        elif a < medium: sat,val=HSV_STYLES[1]
        elif a < large: sat,val=HSV_STYLES[2]
        else: sat,val=HSV_STYLES[3]
        lut[sid,:3]=colorsys.hsv_to_rgb(hue,sat,val)
        lut[sid,3]=1
    return lut[ids.clip(min=0)]


def render(map_dir,subbasin_file=None,figure_dir=None,dpi=180,overwrite=False):
    map_dir=visualization_directory(map_dir)
    mask=Path(subbasin_file) if subbasin_file is not None else Path('subbasin.bin')
    if not mask.is_absolute():mask=map_dir/mask
    visualization_directory(mask.parent)
    out=Path(figure_dir) if figure_dir is not None else map_dir/'figure'
    if not out.is_absolute():out=map_dir/out
    visualization_directory(out)
    if out.is_symlink() or (out.exists() and not out.is_dir()):raise ValueError('Unsafe figure directory')
    if not isinstance(dpi,int) or dpi<30:raise ValueError('DPI must be an integer >=30')
    for name in PNG_NAMES:
        target=out/name
        if target.is_symlink() or (target.exists() and not target.is_file()):raise ValueError('Unsafe PNG target')
        if target.exists() and not overwrite:raise FileExistsError(f'PNG exists; overwrite disabled: {target}')
    nx,ny,step,west,east,south,north=params(map_dir/'params.txt')
    _,_,a=read_grids(map_dir,nx,ny)
    summary=json.loads(mask.with_suffix('.json').read_text())
    if any(digest(map_dir/name)!=summary['input_sha256'][name] for name in INPUT_NAMES):raise ValueError('Map inputs changed since calculation; recalculate before plotting')
    if mask.stat().st_size!=nx*ny*4:raise ValueError('Unexpected sub-basin raster size')
    if mask.name!=summary['subbasin_file'] or digest(mask)!=summary['subbasin_sha256']:
        raise ValueError('Mask and metadata differ; recalculate before plotting')
    ids=np.fromfile(mask,'<i4').reshape(ny,nx)
    if (ids<0).any() or (ids>summary['total_subbasins']).any():raise ValueError('Invalid sub-basin ID raster')
    areas=np.asarray(summary['outlet_uparea_km2'],dtype='f4')
    if len(areas)!=summary['total_subbasins']+1:raise ValueError('Invalid outlet area table')
    areas[0]=-9999
    oa=areas[ids]
    assigned=ids>0
    if np.any(~np.isfinite(oa[assigned])) or np.any(oa[assigned]<=0):raise ValueError('Invalid assigned outlet area')
    land=np.isfinite(a)&(a>0)
    if np.any(assigned&~land):raise ValueError('Assigned ocean/no-data cell')
    bg=np.ma.masked_where(~land,np.ones((ny,nx)))
    common=dict(origin='upper',extent=(west,east,south,north),interpolation='nearest')
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.subbasin-plots-',dir=out) as temporary:
        work=Path(temporary)
        for mode,name in zip(('area','id'),PNG_NAMES):
            fig,ax=plt.subplots(figsize=(15,7.5),constrained_layout=True)
            try:
                ax.set_facecolor('white')
                ax.imshow(bg,cmap=ListedColormap(['#dedede']),**common)
                if mode=='area':
                    if assigned.any():
                        cmap=plt.get_cmap('viridis').copy();cmap.set_bad((0,0,0,0))
                        minimum=float(oa[assigned].min());maximum=float(oa[assigned].max())
                        im=ax.imshow(np.ma.masked_where(~assigned,oa),cmap=cmap,
                                     norm=LogNorm(vmin=minimum,vmax=maximum if maximum>minimum else minimum*1.01),**common)
                        fig.colorbar(im,ax=ax,shrink=.70,pad=.012,label='Outlet upstream area (km²; logarithmic)')
                    else:ax.text(.5,.5,'No assigned sub-basins',transform=ax.transAxes,ha='center')
                    ax.legend(handles=[Patch(facecolor='#dedede',label='Unassigned land'),Patch(facecolor='white',edgecolor='#aaa',label='Ocean / no data')],loc='lower left',fontsize=8)
                    title='CaMa-Flood sub-basins | outlet upstream area (not incremental area)'
                else:
                    ax.imshow(id_colors(ids,oa),**common)
                    limits=SIZE_CLASSES_KM2
                    labels=[f'< {limits[0]:g} km²',f'{limits[0]:g}–{limits[1]:g} km²',
                            f'{limits[1]:g}–{limits[2]:g} km²',f'≥ {limits[2]:g} km²']
                    patches=[Patch(facecolor='#dedede',label='Unassigned land'),Patch(facecolor='white',edgecolor='#aaa',label='Ocean / no data')]
                    patches += [Patch(facecolor=colorsys.hsv_to_rgb(.58,*style),label=label) for style,label in zip(HSV_STYLES,labels)]
                    ax.legend(handles=patches,loc='lower left',framealpha=.94,fontsize=8,ncol=2)
                    title='CaMa-Flood sub-basins | stable ID hues, outlet-area prominence'
                ax.set(xlim=(west,east),ylim=(south,north),xlabel='Longitude',ylabel='Latitude',title=title)
                ax.grid(alpha=.07)
                fig.savefig(work/name,dpi=dpi)
            finally:plt.close(fig)
        publish_files([(work/name,out/name) for name in PNG_NAMES],overwrite)
    print('Generated: '+', '.join(PNG_NAMES),flush=True)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--vis-map-dir','--map-dir',dest='map_dir',type=Path,required=True);p.add_argument('--subbasin-file',type=Path)
    p.add_argument('--figure-dir',type=Path)
    p.add_argument('--dpi',type=int,default=180);p.add_argument('--overwrite',choices=('true','false'),default='false')
    args=p.parse_args(argv)
    try:render(args.map_dir,args.subbasin_file,args.figure_dir,args.dpi,args.overwrite=='true')
    except (ValueError,OSError,RuntimeError) as exc:print(f'ERROR: {exc}',file=sys.stderr);return 1
    return 0

if __name__=='__main__':sys.exit(main())
