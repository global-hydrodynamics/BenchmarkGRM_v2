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
from visual import * 

# read files of the statistics
argv = sys.argv
bm_dis_statis_out = argv[1]
ts_dis_statis_out = argv[2]


def get_cumsum(data,  s_min, s_max, cri_data=[], criterion = -1e10):
    if len(cri_data) > 0:
        data[cri_data<criterion] = np.nan
    data = data[~np.isnan(data)]
    s = len(np.where(data < s_min)[0]) 
    hist, bins = np.histogram(data, bins=50, range=(s_min, s_max))
    plot_hist_bm = np.cumsum(hist) / float(len(data)) + s / float(len(data))

    return plot_hist_bm, bins[:-1]+(bins[1]-bins[0])/2.

def get_common_ids_index_location(list1, list2):
    common_ids_index_l1 = []
    common_ids_index_l2 = []
    for index, id in enumerate(list1):
        if id in list2:
            list2_index = list2.index(id)
            common_ids_index_l1.append(index)
            common_ids_index_l2.append(list2_index)
    return common_ids_index_l1, common_ids_index_l2


###########################################
# find the index of common IDs in different lists
o_bm = Dataset(bm_dis_statis_out,'r')
id_bm = o_bm.variables['number'][:]

o_ts = Dataset(ts_dis_statis_out,'r')
id_ts = o_ts.variables['number'][:]

index_bm, index_ts = get_common_ids_index_location(id_bm.tolist(), id_ts.tolist())

# 
slat = o_bm.variables['lat'][index_bm]
slon = o_bm.variables['lon'][index_bm]
dis_area_grdc = o_bm.variables['area_grdc'][index_bm]

dis_grdc_mean = o_bm.variables['dis_grdc_mean'][index_bm]
dis_bm_mean = o_bm.variables['dis_sim_mean'][index_bm]
stat_bm = o_bm.variables['stat_daily'][index_bm,:]
o_bm.close()


o_ts = Dataset(ts_dis_statis_out,'r')
dis_ts_mean = o_ts.variables['dis_sim_mean'][index_ts]
stat_ts = o_ts.variables['stat_daily'][index_ts,:]
o_ts.close()

nbgauges = len(slat)


################################################### 
# Plot the global maps of the variations

f_pdf_m = pm.outfolder()+pm.exptag()+'/figures/eval_map_dis.pdf'
f_pdf_p = pm.outfolder()+pm.exptag()+'/figures/eval_stat_dis.pdf'

#
print ("Plots comparisons between benchmarking and testing model")

#visual_point_two_maps(stat_bm, stat_ts, f_pdf_m, slon, slat, debug=0)
visual_point_two_scatters(stat_bm, stat_ts, f_pdf_p)

#-------------------------------------------------- 
# Scatter plot of the mean values 
# between grdc and simulation
f_pdf = pm.outfolder()+pm.exptag()+'/figures/eval_stat_scatter_dis.pdf'
visual_point_scatter_mean(dis_grdc_mean, dis_bm_mean, dis_ts_mean, f_pdf, 'dis')


'''
################################################### 
# Category the gauges with different ways.
# 1. river size 
# 2. regions 


#-------------------------------------------------- 
# 1. river size
#  Var: dis_area_grdc (km^2)
# 1-10-100-1000-10000-100000-1000000- > 
# statis_bm ; statis_ts

# before that try with scatter plot of the performance with area
pdf = PdfPages(pm.outfolder()+pm.exptag()+'/figures/eval_group.pdf')
fig=plt.figure(figsize=[A4w,A4w*0.5])
fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.1)
for i in range(6):
    tmp_bm = stat_bm[:,i]
    tmp_ts = stat_ts[:,i]

    if i == 0:
        title = 'pc_bias'
        title = '1-abs(pc_bias)'
        title = 'exp(-abs(pc_bias))'
        #tmp_bm = 1 - abs(tmp_bm)
        #tmp_ts = 1 - abs(tmp_ts)
        tmp_bm = np.exp(-abs(tmp_bm))
        tmp_ts = np.exp(-abs(tmp_ts))
    if i == 1:
        title = 'correlation'
    if i == 2:
        title = 'NS'
        ex = 'min'
    if i == 3:
        title = 'kge'
        ex = 'min'
    if i == 4:
        title = 'rmse_nor'
        title = '1/(1+rmse_nor)'
        tmp_bm = 1. / (1. + tmp_bm)
        tmp_ts = 1. / (1. + tmp_ts)
    if i == 5:
        title = 'relative variation (STD)'


    ax = plt.subplot(2,3,i+1)
    plt.title(title,fontsize=8)
    plt.scatter(dis_area_grdc, tmp_ts - tmp_bm, color=nc.l1(), s=4, alpha = 0.1)
    ax.set_xlabel('Upstream area (km^2)')
    ax.set_ylabel('Performance change')
    if i == 2 or i ==3:
        s_max = min(np.percentile(tmp_ts - tmp_bm, 99),2)
        s_min = max(np.percentile(tmp_ts - tmp_bm, 1) ,-2)
        ax.set_ylim(s_min, s_max)
    x1,x2=ax.get_xlim()
    plt.plot([x1,x2],[0,0],'k--',lw=0.2)
    ax.set_xscale('log')
    
plt.tight_layout()
pdf.savefig()
plt.close()
pdf.close()

nbgroups = 7
intervals = [0,10,100,1000,10000,100000,1e19]
#for i in range(nbgroups):







################################################### 
# additional function:
# display the maximum / mean / minimun value of the investigated variable
# for benchmarking & test case. 
# This will be only modelled grid-scale value
f_bm = pm.bm_folder() + '/outflw'+ str(pm.endyear())+ '.bin'
f_ts = pm.ts_folder() + '/outflw'+ str(pm.endyear())+ '.bin'
csize = pm.bm_csize()
lat_global = np.arange( 90 - csize / 2., -90, -csize)
lon_global = np.arange( -180 + csize / 2. , 180, csize)

nx = len(lon_global)
ny = len(lat_global)
ftype='float32'
data_bm = np.fromfile(f_bm, ftype).reshape(-1,ny,nx)
data_bm[data_bm<0] = 0 
data_bm[data_bm>1e9] = np.nan
data_ts = np.fromfile(f_ts, ftype).reshape(-1,ny,nx)
data_ts[data_ts<0] = 0 
data_ts[data_ts>1e9] = np.nan

pdf = PdfPages(pm.outfolder()+pm.exptag()+'/figures/eval_map_dis_mmm.pdf')

for i in range(3):
    if i == 0:
        tmp_bm = np.nanmean(data_bm, axis=0)
        tmp_ts = np.nanmean(data_ts, axis=0)
        tmp_delta = tmp_ts - tmp_bm
        var = 'mean'
    if i == 1:
        tmp_bm = np.nanmax(data_bm, axis=0)
        tmp_ts = np.nanmax(data_ts, axis=0)
        tmp_delta = tmp_ts - tmp_bm
        var = 'max'
    if i == 2:
        tmp_bm = np.nanmin(data_bm, axis=0)
        tmp_ts = np.nanmin(data_ts, axis=0)
        tmp_delta = tmp_ts - tmp_bm
        var = 'min'

    # vmax = max(np.nanmax(tmp_bm),np.nanmax(tmp_ts))
    vmax = 50000
    print vmax
    vmin = 0 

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
            vmax = 2000 
            vmin = -2000

        ax1 = plt.subplot(2,2,j+1)
        plt.title(var,fontsize=8)

        #im2=plt.imshow(data, cmap=cm.YlOrRd,vmax=2000)
        if j < 2:
            im2=plt.imshow(data, cmap=cm.YlOrRd, vmin = vmin, vmax = vmax) #, vmax=10)
        else:
            im2=plt.imshow(data, cmap=cm.coolwarm, vmin = vmin, vmax = vmax) #, vmax=10)
        #im2=plt.imshow(data, cmap=cm.YlOrRd, extent=(110,120,20,30))
        #interval=np.array(range(9))
        #norml=colors.BoundaryNorm(interval,256) 
        #im2=plt.imshow(data, cmap=cm.coolwarm,norm=norml, extent=(-180, 180, -90, 90))

        divider = make_axes_locatable(ax1)
        cax = divider.append_axes("right", size="2%", pad=0.15)

        cbar=plt.colorbar(im2, cax=cax)
        #cbar=plt.colorbar(im3, cax=cax, extend='max', orientation="horizontal")
        #cbar.set_label('Water suface area ($\mathrm{10^9 m^2}$)', size=ssize*1.2)
        cbar.set_label('River discharge (m3/s)')
        #cbar.ax.tick_params()


        #ax.set_xlim(108,125)
        #ax.set_ylim(18,40)

    #figname ='test-n20e110.jpg'
    plt.tight_layout()
    pdf.savefig()
    #savefig(figname)
    plt.close()

pdf.close()

'''

#=================================================================
# Plot statistics for basins. 
