#!/usr/bin/env python
# coding=utf-8
# Visualization of the results
# 1. global maps of the results and comparisons
# 2. Cumulative results of the statistics
# 3. 
import os, sys
sys.path.append('./../src/modules/')
sys.path.append('./../gosh/')
import params as pm
import numpy as np
from netCDF4 import Dataset

import matplotlib
matplotlib.use('Agg')
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import colors, cm
from mpl_toolkits.basemap import Basemap
from matplotlib import rcParams
from mpl_toolkits.axes_grid1 import make_axes_locatable
import newcolors as nc


from matplotlib.backends.backend_pdf import PdfPages

# read files of the statistics

csize = pm.csize()


# set global variables for figures
A4w = 8.27 # Width of A4
rcParams['figure.figsize'] = A4w, A4w * 0.8
rcParams['axes.labelsize'] = 8
rcParams['xtick.labelsize'] = 8
rcParams['ytick.labelsize'] = 8
rcParams['savefig.dpi'] = 300


csize = pm.csize()
lat_global = np.arange( 90 - csize / 2., -90, -csize)
lon_global = np.arange( -180 + csize / 2. , 180, csize)
nx = len(lon_global)
ny = len(lat_global)
ftype='float32'


def visual(var, data_bm, data_ts, vmin, vmax, vmin1, vmax1, unit):
    f_pdf = pm.outfolder()+pm.exptag()+'/figures/eval_preevaluation_'+var+'.pdf'
    pdf = PdfPages(f_pdf)

    for i in range(3):
        if i == 0:
            tmp_bm = np.nanmean(data_bm, axis=0)
            tmp_ts = np.nanmean(data_ts, axis=0)
            tmp_delta = tmp_ts - tmp_bm
            title = 'mean'
        if i == 1:
            tmp_bm = np.nanmax(data_bm, axis=0)
            tmp_ts = np.nanmax(data_ts, axis=0)
            tmp_delta = tmp_ts - tmp_bm
            title = 'max'
        if i == 2:
            tmp_bm = np.nanmin(data_bm, axis=0)
            tmp_ts = np.nanmin(data_ts, axis=0)
            tmp_delta = tmp_ts - tmp_bm
            title = 'min'

        fig=plt.figure(figsize=(A4w,A4w*0.6),dpi=300)
        fig.subplots_adjust(left=0.05,right=0.85,top=0.90,bottom=0.05)
        ax = fig.add_subplot(1,1,1)

        for j in range(3):
            if j == 0:
                data = tmp_bm
            if j == 1:
                data = tmp_ts
            if j == 2:
                data = tmp_delta

            ax1 = plt.subplot(2,2,j+1)
            plt.title(title,fontsize=8)

            #im2=plt.imshow(data, cmap=cm.YlOrRd,vmax=2000)
            if j < 2:
                im2=plt.imshow(data, cmap=cm.YlOrRd, vmin = vmin, vmax = vmax) #, vmax=10)
            else:
                im2=plt.imshow(data, cmap=cm.coolwarm_r, vmin = vmin1, vmax = vmax1) #, vmax=10)
            #im2=plt.imshow(data, cmap=cm.YlOrRd, extent=(110,120,20,30))
            #interval=np.array(range(9))
            #norml=colors.BoundaryNorm(interval,256) 
            #im2=plt.imshow(data, cmap=cm.coolwarm,norm=norml, extent=(-180, 180, -90, 90))

            divider = make_axes_locatable(ax1)
            cax = divider.append_axes("right", size="2%", pad=0.15)

            cbar=plt.colorbar(im2, cax=cax)
            #cbar=plt.colorbar(im3, cax=cax, extend='max', orientation="horizontal")
            #cbar.set_label('Water suface area ($\mathrm{10^9 m^2}$)', size=ssize*1.2)
            cbar.set_label(unit)
            #cbar.ax.tick_params()


            #ax.set_xlim(108,125)
            #ax.set_ylim(18,40)

        #figname ='test-n20e110.jpg'
        plt.tight_layout()
        pdf.savefig()
        #savefig(figname)
        plt.close()

    pdf.close()


################################################### 
# additional function:
# display the maximum / mean / minimun value of the investigated variable
# for benchmarking & test case. 
# This will be only modelled grid-scale value
for var in ['outflw', 'sfcelv', 'fldare']:
# for var in ['fldare']:
    f_bm = pm.models_folder() + pm.models()[0] + '/'+var + str(pm.endyear())+ '.bin'
    f_ts = pm.models_folder() + pm.models()[1] + '/'+var + str(pm.endyear())+ '.bin'

    dis_bm = np.fromfile(f_bm, ftype).reshape(-1,ny,nx)
    dis_ts = np.fromfile(f_ts, ftype).reshape(-1,ny,nx)

    dis_bm[dis_bm>1e18] = np.nan
    dis_ts[dis_ts>1e18] = np.nan

    if var == 'outflw':
        visual('dis', dis_bm, dis_ts, vmin=0, vmax=50000, vmin1=-2000, vmax1=2000, unit='River discharge (m3/s)')
    if var == 'sfcelv':
        visual('wse', dis_bm, dis_ts, vmin=0, vmax=40, vmin1=-40, vmax1=40,unit='water surface level (m)' )
    if var == 'fldare':
        visual('wsa', dis_bm/1e6, dis_ts/1e6, vmin=0, vmax=1000, vmin1=-200, vmax1=200, unit='water surface area (km^2)')




