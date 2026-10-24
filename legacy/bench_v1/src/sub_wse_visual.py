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

def get_cumsum(data,  s_min, s_max, cri_data=[], criterion = -1e10):
    if len(cri_data) > 0:
        data[cri_data<criterion] = np.nan
    data = data[~np.isnan(data)]
    s = len(np.where(data < s_min)[0]) 
    hist, bins = np.histogram(data, bins=50, range=(s_min, s_max))
    plot_hist_bm = np.cumsum(hist) / float(len(data)) + s / float(len(data))

    return plot_hist_bm, bins[:-1]+(bins[1]-bins[0])/2.

###########################################
#
# read files of the statistics
argv = sys.argv
bm_wse_out = argv[1]
bm_statis_out = argv[2]
ts_statis_out = argv[3]

o = Dataset(bm_wse_out, 'r')
area = o.variables['area_vs'][:]


o = Dataset(bm_statis_out,'r')
slat = o.variables['lat'][:]
slon = o.variables['lon'][:]

#var_grdc_mean = o.variables['dis_grdc_mean'][:]
dis_bm_mean = o.variables['dis_sim_mean'][:]
sfcelv_obs = o.variables['sfcelv_vs'][:]
sfcelv_bm = o.variables['sfcelv_cmf'][:]
stat_bm = o.variables['stat_daily'][:]
o.close()


o = Dataset(ts_statis_out,'r')
dis_ts_mean = o.variables['dis_sim_mean'][:]
sfcelv_ts = o.variables['sfcelv_cmf'][:]
stat_ts = o.variables['stat_daily'][:]
o.close()

nbgauges = len(slat)


################################################### 
# Plot the global maps of the variations
f_pdf_m = pm.outfolder()+pm.exptag()+'/figures/eval_map_wse.pdf'
f_pdf_p = pm.outfolder()+pm.exptag()+'/figures/eval_stat_wse.pdf'

#visual_point_two_maps(stat_bm, stat_ts, f_pdf_m, slon, slat, debug=1)
#visual_point_two_scatters(stat_bm, stat_ts, f_pdf_p)


#-------------------------------------------------- 
# Scatter plot of the mean values 
# between grdc and simulation
f_pdf = pm.outfolder()+pm.exptag()+'/figures/eval_stat_scatter_wse.pdf'
#visual_point_scatter_mean(sfcelv_obs, sfcelv_bm, sfcelv_ts, f_pdf, 'wse')
visual_point_scatter_mean(sfcelv_obs, sfcelv_bm-sfcelv_obs, sfcelv_ts-sfcelv_obs, f_pdf, 'wse_bias')


sys.exit()


pdf = PdfPages(pm.outfolder()+pm.exptag()+'/figures/eval_stat_wse.pdf')

'''
fig=plt.figure(figsize=(A4w*0.6,A4w*0.8*0.6),dpi=300)
fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.15)
ax = fig.add_subplot(1,1,1)

plt.scatter(dis_grdc_mean, dis_bm_mean, color=nc.l1(), s=3, marker='o', label='Benchmarking')
plt.scatter(dis_grdc_mean, dis_ts_mean, color=nc.l3(), s=3, marker='o', label='Test')

plt.plot([0,1e5],[0,1e5],'k--', lw=0.5)
plt.xlabel('Observed discharge ($\mathrm{m^3s^{-1}}$)', fontsize=12)
plt.ylabel('Simulated discharge ($\mathrm{m^3s^{-1}}$)', fontsize=12)

ax.set_xscale('log')
ax.set_yscale('log')
plt.legend(loc=0, fontsize=10)

pdf.savefig()
plt.close()
'''


#-------------------------------------------------- 
# Plot the pdf statistics
# fig=plt.figure(figsize=(A4w,A4w*0.8),dpi=300)
fig=plt.figure(1)
fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.15)
ax = fig.add_subplot(1,1,1)

#pc_bias, correlation, NS, kge, rmse_nor
for i in range(6):
    tmp_bm = np.copy(stat_bm[:,i])
    tmp_ts = np.copy(stat_ts[:,i])

    s_min = -1; s_max = 1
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
    if i == 3:
        title = 'kge'
    if i == 4:
        title = 'rmse_nor'
        title = '1/(1+rmse_nor)'
        tmp_bm = 1. / (1. + tmp_bm)
        tmp_ts = 1. / (1. + tmp_ts)
        #s_min = 0
        #s_max = 3
    if i == 5:
        title = 'relative variation (STD)'

    ax1 = plt.subplot(3,2,i+1)
    n, bins, patches_bm = plt.hist(tmp_bm, bins=50, range=(s_min, s_max),  color=nc.l1(), label='Benchmarking', alpha=0.3)
    n, bins, patches_ts = plt.hist(tmp_ts, bins=50, range=(s_min, s_max),  color=nc.l3(), label='Test', alpha=0.3)
    plt.title(title, fontsize=12)
    # plt.xlabel('Statistics',fontsize=12)
    plt.ylabel('PDF',fontsize=12)
    if i == 0: 
        plt.legend(loc=0, fontsize=10)

plt.tight_layout()
pdf.savefig()
plt.close()

#-------------------------------------------------- 
# Plot the cumulative statistics
# fig=plt.figure(figsize=(A4w,A4w*0.8),dpi=300)
fig=plt.figure(1)
fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.15)
ax = fig.add_subplot(1,1,1)

#pc_bias, correlation, NS, kge, rmse_nor
for i in range(6):
    tmp_bm = np.copy(stat_bm[:,i])
    tmp_ts = np.copy(stat_ts[:,i])

    s_min = -1; s_max = 1
    if i == 0:
        title = 'pc_bias'
        title = 'exp(-abs(pc_bias))'
        #tmp_bm = 1 - abs(tmp_bm)
        #tmp_ts = 1 - abs(tmp_ts)
        tmp_bm = np.exp(-abs(tmp_bm))
        tmp_ts = np.exp(-abs(tmp_ts))
    if i == 1:
        title = 'correlation'
    if i == 2:
        title = 'NS'
    if i == 3:
        title = 'kge'
    if i == 4:
        title = '1/(1+rmse_nor)'
        tmp_bm = 1. / (1. + tmp_bm)
        tmp_ts = 1. / (1. + tmp_ts)
        #s_min = 0
        #s_max = 3
    if i == 5:
        title = 'relative variation (STD)'

    plot_hist_bm, bins = get_cumsum(tmp_bm, s_min, s_max)
    plot_hist_ts, bins = get_cumsum(tmp_ts, s_min, s_max)

    #plot_hist_bm_1000, bins = get_cumsum(tmp_bm, s_min, s_max, dis_grdc_mean, 1000)
    #plot_hist_ts_1000, bins = get_cumsum(tmp_ts, s_min, s_max, dis_grdc_mean, 1000)

    ax1 = plt.subplot(3,2,i+1)

    plt.plot( bins, plot_hist_bm, color=nc.l1(), label='Benchmarking' )
    plt.plot( bins, plot_hist_ts, color=nc.l3(), label='Test' )

    #plt.plot( bins, plot_hist_bm_1000, color=nc.l1(), ls='--', label='Benchmarking (>1000)' )
    #plt.plot( bins, plot_hist_ts_1000, color=nc.l2(), ls='--', label='Test (>1000)' )
    
    plt.title(title, fontsize=12)
    # plt.xlabel('Statistics',fontsize=12)
    plt.ylabel('CDF',fontsize=12)
    ax1.set_ylim(-0.05, 1.05)
    if i == 0: 
        plt.legend(loc=0, fontsize=10)

    t1 = np.sum(plot_hist_bm)
    t2 = np.sum(plot_hist_ts)
    print (title, -(t2-t1)/(t2+t1)*2. )

plt.tight_layout()
pdf.savefig()
plt.close()
pdf.close()



################################################### 
# Category the gauges with different ways.
# 1. river size 
# 2. regions 


#-------------------------------------------------- 
# 1. river size
#  Var: dis_area_grdc (km^2)
# 1-10-100-1000-10000-100000-1000000- > 
# statis_bm ; statis_ts
'''
# before that try with scatter plot of the performance with area
pdf = PdfPages(pm.outfolder()+pm.exptag()+'/figures/eval_group.pdf')
fig=plt.figure(figsize=[A4w,A4w*0.5])
fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.1)
for i in range(5):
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
'''

nbgroups = 7
intervals = [0,10,100,1000,10000,100000,1e19]
#for i in range(nbgroups):
