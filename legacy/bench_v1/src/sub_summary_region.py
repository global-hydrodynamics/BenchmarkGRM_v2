#!/usr/bin/env python
# coding=utf-8

# Summarize the result into a figure 
# By comparing among all experiments.

import os, sys
#from tkinter import N
#from xml.dom import registerDOMImplementation
sys.path.append('./../src/modules/')
sys.path.append('./../gosh/')
import params as pm
import numpy as np
from netCDF4 import Dataset
import matplotlib
matplotlib.use('Agg')

import errlib
from visual import visual_point_overall_map, point_visual_colormap, visual_point_overall_category,basin_visual_models, point_visual_boxplot

# 
argv = sys.argv
var = argv[1]
models = pm.models()
csize = pm.csize()



def findindex(s, inlist):
    tmp = np.abs( inlist - s )
    index = np.argmin(tmp)    
    return index

def find_continent(slat, slon):
    f_continents = "/cluster/data6/x.zhou/data/basins/World_Continents/global_ids.nc"
    o = Dataset(f_continents,'r')
    c_lat = o.variables['lat'][:]
    c_lon = o.variables['lon'][:]
    c_continents = o.variables['global_ids'][:]

    s_contin = []
    name_contin = ['None', 'AF', 'AS', 'AU', 'NA', 'OC', 'SA', 'AN', 'EU']
    # mark which continent
    for i in range(len(slat)):
        a1 = findindex(slat[i], c_lat)
        b1 = findindex(slon[i], c_lon)
        s_contin.append(name_contin[c_continents[a1,b1]])

    return s_contin

if var == 'dis' or var == 'wse':
    # Prepare a metrix for visualization
    #dis_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_dis_'+models[0]+'.nc'
    statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_'+var+'_'+models[0]+'.nc'
    o = Dataset(statis_out,'r')
    slat = o.variables['lat'][:]
    slon = o.variables['lon'][:]
    if var == 'dis':
        s_uparea = o.variables['area_grdc'][:]
    else:
        s_uparea = o.variables['area_vs'][:]
    stat = o.variables['stat_daily'][:]
    ngauges = len(slat)
    nmetrics = stat.shape[1]
    s_contin = find_continent( slat, slon)

    print (ngauges, nmetrics)

    # For points
    M = len(models)
    N = nmetrics
    METRICS = np.zeros((ngauges, M, N), 'f')

    for m in range(M):
        #statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_dis_'+models[m]+'.nc'
        statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_'+var+'_'+models[m]+'.nc'
        o = Dataset(statis_out,'r')
        METRICS[:,m,:] = o.variables['stat_daily'][:]

    '''
    if var == 'dis' :
        # For basins
        nbasins = 100
        METRICS_basin = np.zeros((nbasins, M, N), 'f')

        for m in range(M):
            #statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_dis_'+models[m]+'.nc'
            statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_'+var+'_basin_'+models[m]+'.nc'
            o = Dataset(statis_out,'r')
            METRICS_basin[:,m,:] = o.variables['stat_daily'][:]
            area_basin = o.variables['area_grdc'][:]
    '''
else:
    statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_'+var+'_'+models[0]+'.nc'
    o = Dataset(statis_out,'r')
    lat = o.variables['lat'][:]
    lon = o.variables['lon'][:]
    stat_0 = o.variables['metrics'][:]
    
    ngauges = 0
    slat = []
    slon = []
    s_uparea = []
    k = int(0.5/csize)
    for i in range(len(lat)):
        for j in range(len(lon)):
            if stat_0[0,i,j] != -999:
                slat.append(lat[i])
                slon.append(lon[j])
                #s_uparea.append(np.max(uparea[i*k:i*k+k,j*k:j*k+k]))
                ngauges += 1

    nmetrics = stat_0.shape[0]
    M = len(models)
    N = nmetrics
    METRICS = np.zeros((ngauges, M, N), 'f')

    for m in range(M):
        statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_'+var+'_'+models[m]+'.nc'
        o = Dataset(statis_out,'r')
        ngauges = 0
        for i in range(len(lat)):
            for j in range(len(lon)):
                if stat_0[0,i,j] != -999:
                    try:
                        METRICS[ngauges,m,:] = o.variables['metrics'][:,i,j]
                        ngauges += 1
                    except:
                        ngauges += 1 
    
    # because the values are too many, here we only use a part of them (1/100)
    gauges_index = np.arange(1,ngauges,40)

    slat = np.array(slat)[gauges_index]
    slon = np.array(slon)[gauges_index]
    #s_uparea = np.array(s_uparea)[gauges_index]
    METRICS = np.array(METRICS)[gauges_index,:,:]

#print METRICS

# 
metrics_name = np.array(errlib.metrics_name())
#mb_note = ['pc_max', 'pc_min', 'pc_amplitude', 'bias', 'pc_bias' \
#            , 'rmse', 'rmse_nor', 'rv', 'correlation', 'NS' \
#            , 'kge', 'corr_RM', 'NS_RM', 'kge_RM']
metrics_name = np.array( ['pbias(max)', 'pbias(min)', 'pbias(ampli)', 'bias', 'pbias(mean)', \
    'RMSE', 'RMSE_nor', 'pbias(std)', 'Corr' , 'NS', \
    'kge', 'Corr_RM', 'NS_RM', 'kge_RM'])
metrics_category = np.array([1,1,1,1,1, 1,1,1,2,2, 2,2,2,2])
index = [0,1,4,2,7,6,8,9,10,11,12,13]

print (METRICS[:,:,index])
f_pdf_colormap = pm.outfolder()+pm.exptag()+'/figures/eval_colormap_summary_'+var+'.pdf'
point_visual_colormap(models,metrics_name[index],METRICS[:,:,index], metrics_category[index], f_pdf_colormap)
f_pdf_boxplot = pm.outfolder()+pm.exptag()+'/figures/eval_boxplot_summary_'+var+'.pdf'
point_visual_boxplot(models,metrics_name[index],METRICS[:,:,index], metrics_category[index], f_pdf_boxplot)


# plot maps of comparisons
# If three models
f_pdf_m = pm.outfolder()+pm.exptag()+'/figures/eval_colormap_map_'+var+'.pdf'
f_pdf_p = pm.outfolder()+pm.exptag()+'/figures/eval_colormap_point_'+var+'.pdf'
#visual_point_overall_map(models, metrics_name[index], METRICS[:,:,index],metrics_category[index], f_pdf_m, slon, slat)
#visual_point_overall_category(models, metrics_name[index], METRICS[:,:,index],metrics_category[index], f_pdf_p, s_uparea, s_contin)

# plot comparisons in basins 
#if var == 'dis':
#    f_pdf_p = pm.outfolder()+pm.exptag()+'/figures/eval_basin_'+var+'.pdf'
#    basin_visual_models(models, metrics_name[index], METRICS_basin[:,:,index],metrics_category[index], area_basin/10000., f_pdf_p)
