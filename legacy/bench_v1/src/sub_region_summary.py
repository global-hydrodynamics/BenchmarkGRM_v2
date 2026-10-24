#!/usr/bin/env python
# coding=utf-8
# Visualization of the results together in a selected region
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
import datetime

from matplotlib.backends.backend_pdf import PdfPages



# set global variables for figures
A4w = 8.27 # Width of A4
rcParams['figure.figsize'] = A4w, A4w * 0.8
rcParams['axes.labelsize'] = 8
rcParams['xtick.labelsize'] = 8
rcParams['ytick.labelsize'] = 8
rcParams['savefig.dpi'] = 300


# 
west=-92.3
east=-89
south=29
north=37
year=2011
m1 = 5 ; d1 = 1
m2 = 6 ; d2 = 9



def add_pdf_gauge(ss_lat, ss_lon, ss_dis_cmf, ss_dis_grdc):

    fig=plt.figure(figsize=[A4w,A4w*0.2])
    fig.subplots_adjust(left=0.1,right=0.9,top=0.90,bottom=0.1)
    #fig.suptitle(title,fontsize=8)
    ax = fig.add_subplot(1,1,1)

    day_s = int((datetime.date(year,1,1) - datetime.date(2001,1,1)).days)
    day_e = int((datetime.date(year+1,1,1) - datetime.date(2001,1,1)).days)

    day_s1 = int((datetime.date(year,m1,d1) - datetime.date(year,1,1)).days)
    day_e1 = int((datetime.date(year,m2,d2) - datetime.date(year,1,1)).days)

    print (np.nanmean(ss_dis_cmf[day_s:day_e]), np.nanmean(ss_dis_grdc[day_s:day_e]))

    plt.plot(ss_dis_cmf[day_s:day_e],'r')
    plt.plot(ss_dis_grdc[day_s:day_e],'k')

    ymin, ymax = ax.get_ylim()
    plt.plot([day_s1,day_s1],[ymin,ymax],'k:')
    plt.plot([day_e1,day_e1],[ymin,ymax],'k:')
    ax.set_ylim(ymin,ymax)

    pdf.savefig()
    plt.close()


# River discharge

o = Dataset(pm.outfolder()+pm.exptag()+"/temp_out/" + 'grdc_cmf_daily_dis_VIC_BC_15min.nc', 'r')
s_lat = o.variables['lat'][:]
s_lon = o.variables['lon'][:]
dis_area_grdc = o.variables['area_grdc'][:]
hydrographs_grdc = o.variables['hydrographs_grdc'][:]
hydrographs_cmf = o.variables['hydrographs_cmf'][:]

nbgauges = len(s_lat)

pdf = PdfPages(pm.outfolder()+pm.exptag()+'/figures/display_region.pdf')
for i in range(nbgauges):
    if s_lon[i] > west and s_lon[i]< east and s_lat[i]>south and s_lat[i]<north:
        add_pdf_gauge(s_lat[i],s_lon[i],hydrographs_cmf[:,i],hydrographs_grdc[:,i])

pdf.close()





sys.exit()

def visual(var, data_bm, data_ts, vmin, vmax, vmin1, vmax1, unit):

    pdf = PdfPages(pm.outfolder()+pm.exptag()+'/figures/eval_map_'+var+'_mmm.pdf')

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
    f_bm = pm.bm_folder() + '/'+var + str(pm.endyear())+ '.bin'
    f_ts = pm.ts_folder() + '/'+var + str(pm.endyear())+ '.bin'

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




