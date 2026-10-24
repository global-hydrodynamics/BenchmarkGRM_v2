#!/usr/bin/env python
# coding=utf-8
# Visualization of the results
# 1. global maps of the results and comparisons
# 2. Cumulative results of the statistics
# 3. 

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

from matplotlib.backends.backend_pdf import PdfPages



# set global variables for figures
A4w = 8.27 # Width of A4
rcParams['figure.figsize'] = A4w, A4w * 0.8
rcParams['axes.labelsize'] = 12
rcParams['xtick.labelsize'] = 10
rcParams['ytick.labelsize'] = 10
rcParams['savefig.dpi'] = 300

class BoundaryNorm(colors.Normalize):
    def __init__(self, boundaries):
        self.vmin = boundaries[0]
        self.vmax = boundaries[-1]
        self.boundaries = boundaries
        self.N = len(self.boundaries)

    def __call__(self, x, clip=False):
        x = np.asarray(x)
        ret = np.zeros(x.shape, dtype=np.int)
        for i, b in enumerate(self.boundaries):
            ret[np.greater_equal(x, b)] = i
        ret[np.less(x, self.vmin)] = -1
        ret = np.ma.asarray(ret / float(self.N-1))
        return ret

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
bm_dis_out = pm.bm_dis_out()
ts_dis_out = pm.ts_dis_out()

o = Dataset(bm_dis_out,'r')
bm_grdc = o.variables['hydrographs_grdc'][:]
bm_cmf  = o.variables['hydrographs_cmf'][:]

o1 = Dataset(ts_dis_out,'r')
ts_cmf = o1.variables['hydrographs_cmf'][:]

o2 = Dataset(pm.bm_dis_statis_out(),'r')
bm_stat = o2.variables['stat_daily'][:]

nbgauges = bm_grdc.shape[1]

#'''
# Plot the global maps of the variations
pdf = PdfPages(pm.exptag()+'/figures/plot_test.pdf')

for i in range(nbgauges):

    if np.nanmean(bm_grdc[:,i]) > 100 and np.isnan(bm_stat[i,1]) :
        print i 
        
        fig=plt.figure(figsize=(A4w*0.6,A4w*0.8*0.6),dpi=300)
        fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.15)
        ax = fig.add_subplot(1,1,1)


        plt.plot(bm_grdc[:,i], 'k', label='GRDC')
        plt.plot(bm_cmf[:,i], 'r', label='climatology')
        plt.plot(ts_cmf[:,i], 'b', label='Test')
        
        
        plt.ylabel('Discharge ($\mathrm{m^3s^{-1}}$)', fontsize=12)

        
        plt.legend(loc=0, fontsize=10)

        pdf.savefig()
        plt.close()

pdf.close()
