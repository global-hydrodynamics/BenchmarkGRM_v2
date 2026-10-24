#!/usr/bin/env python
# coding=utf-8
# Visualization of the comparison result.

# 
# 1. MEAN( Obs, Benchmarking, Test )
# 2. Bias( benchmarking vs obs, Test vs obs, changes) 
# 3. Correlation( benchmarking vs obs, Test vs obs, changes) 
# 4. NSE( benchmarking vs obs, Test vs obs, changes) 

import sys,os
from unicodedata import name 
sys.path.append('./../src/modules/')
import params as pm
import numpy as np
import matplotlib
matplotlib.use('Agg')
from netCDF4 import Dataset

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import colors
from matplotlib.ticker import FormatStrFormatter
from mpl_toolkits.axes_grid1 import make_axes_locatable
from matplotlib import rcParams
from mpl_toolkits.basemap import Basemap
import newcolors as nc


from matplotlib.backends.backend_pdf import PdfPages

import warnings;warnings.filterwarnings('ignore') 

# set global variables for figures
A4w = 8.27 # Width of A4
rcParams['figure.figsize'] = A4w, A4w * 0.8
rcParams['axes.labelsize'] = 8
rcParams['xtick.labelsize'] = 8
rcParams['ytick.labelsize'] = 8
rcParams['savefig.dpi'] = 300

#-------------------------------------------------- 
argv = sys.argv
bm_wsa_statis_out = argv[1]
ts_wsa_statis_out = argv[2]
wsaname = argv[3]
#bm_wsa_statis_out = pm.bm_wsa_statis_out()
#ts_wsa_statis_out = pm.ts_wsa_statis_out()

o = Dataset( bm_wsa_statis_out, 'r') 
lat = o.variables['lat'][:]
lon = o.variables['lon'][:]
stat_bm = o.variables['metrics'][:]

o = Dataset( ts_wsa_statis_out, 'r') 
stat_ts = o.variables['metrics'][:]


#-------------------------------------------------- 
pdf = PdfPages(pm.outfolder()+pm.exptag()+'/figures/eval_stat_wsa_'+wsaname+'.pdf')

west = np.min(lon)
east = np.max(lon)
south = np.min(lat)
north = np.max(lat)

def NormTrans(indata):
    outdata = np.copy(indata)
    for i in range(outdata.shape[0]):
        for j in range(outdata.shape[1]):
            if indata[i,j] > -900:
                outdata[i,j] = np.exp(-abs(indata[i,j]))
    return outdata

for i in range(4):
    if i < 6: 
        tmp_bm = stat_bm[i,:,:]
        tmp_ts = stat_ts[i,:,:]
    if i == 0 :
        title = 'pc_bias'
        unit = 'pc_bias'
        tmp_bm = NormTrans(stat_bm[0,:,:])
        tmp_ts = NormTrans(stat_ts[0,:,:])
    if i == 1 :
        title = 'Correlation'
        unit = '(-)'
    if i == 2 :
        title = 'NSE'
        unit = '(-)'
    if i == 3:
        title = 'kge'
        unit = '(-)'
    if i == 4:
        title = 'rmse_nor'
        title = '1/(1+rmse_nor)'
        tmp_bm = 1. / (1. + tmp_bm)
        tmp_ts = 1. / (1. + tmp_ts)
        s_min=0
        #s_min = 0
        #s_max = 3
    if i == 5:
        title = 'relative variation (STD)'



    fig=plt.figure(figsize=(A4w,A4w*0.5))
    fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.1)
    #ax = fig.add_subplot(1,1,1)

    for j in range(3):
        if j == 0:
            Add = '(BM)'
            tmp = tmp_bm
            tmp = np.ma.masked_where(tmp<-900,tmp)
        if j == 1:
            Add = '(TS)'
            tmp = tmp_ts
            tmp = np.ma.masked_where(tmp<-900,tmp)
        if j == 2:
            Add = '(Diff)'
            tmp = tmp_ts - tmp_bm 
            tmp = np.ma.masked_where(tmp_bm<-900,tmp)

        ax = plt.subplot(2,2,j+1)
        plt.title(title+Add,size=10)


        m = Basemap(llcrnrlon=west, llcrnrlat=south, urcrnrlon=east, urcrnrlat=north, resolution='i', projection='cyl')
        m.drawcoastlines(color='lightgrey',linewidth=0.2)
        m.fillcontinents(color='lightgrey')
        #m.drawcountries(linewidth=0.5)
        span = 30
        #m.drawparallels(np.arange(-90, north+0.01, span), labels=[1,0,0,0], linewidth=0) # draw latitudes
        #m.drawmeridians(np.arange(-180, east+0.01, span), labels=[0,0,0,1], linewidth=0) # draw longitudes
        if i < 3: 
            norm_bins = np.arange(-1,1.001,0.2)
            norm = matplotlib.colors.BoundaryNorm(norm_bins, len(norm_bins),clip=True)
            im2=plt.imshow(tmp, cmap=nc.t10(), norm=norm, origin='lower', zorder=2, extent=(west, east, south, north))
        else:
            if wsaname == 'giems':
                vmin = 500
                vmax = -500 
                im2=plt.imshow(tmp, cmap=nc.t10(), origin='lower', zorder=2, extent=(west, east, south, north), vmax=vmax, vmin=vmin)
        divider = make_axes_locatable(ax)
        cax = divider.append_axes("right", size="2%", pad=0.15)

        
        extend = 'None'
        if np.max(tmp) > 1:
            if np.min(tmp) < -1: 
                extend = 'both'
            else:
                extend = 'max'
        else:
            if np.min(tmp) < -1:
                extend = 'min'
        if extend == 'None':
            cbar=plt.colorbar(im2, cax=cax)
        else:
            cbar=plt.colorbar(im2, cax=cax, extend=extend)
        #cbar.set_label('Water suface area ($\mathrm{10^9 m^2}$)', size=ssize*1.2)
        #cbar.set_label('Tree-density', size=ssize*1.2)

    plt.tight_layout()
    pdf.savefig()
    plt.close()
pdf.close()
