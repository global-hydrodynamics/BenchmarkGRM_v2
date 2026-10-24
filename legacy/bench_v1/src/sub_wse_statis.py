#!/usr/bin/env python
# coding=utf-8
# This sub program read and calculate the statistics of the river discharge 
# for simulations against observations 
# The output is the statistical diagnosis (e.g., bias, correlation, NSE) for each gauge
import sys
sys.path.append('./../src/modules/')
sys.path.append('./../gosh/')
import matplotlib
matplotlib.use('Agg')
import numpy as np
import params as pm
from netCDF4 import Dataset
import errlib
import string 



stat_types = 14
def statis_cal(sim, obs, offset):
    # pc_bias, correlation, NS, kge, rmse_nor

    #sim[sim<-900] = np.nan
    sim[sim>1e18] = np.nan
    #obs[obs<-900] = np.nan
    #obs[obs>1e9] = np.nan

    statis_tmp = np.zeros( (nbgauges, stat_types ), 'f')
    for i in range(nbgauges):
        statis_tmp[i,:], mb_notes = errlib.metrics_check(sim[:,i], obs[:,i], stat_types)

        #if i < 50: 
        #    testplot(pdf, sim[:,i],obs[:,i])
        #if np.isnan(statis_tmp[i,0]) == 1:
        #    print sim[:,i] , obs[:,i], offset[i]
        #    print np.nanmean(sim[:,i]), np.nanmean(obs[:,i])
        #    print statis_tmp[i,:]
        #    #sys.exit()
    return statis_tmp, mb_notes



argv = sys.argv
f_input = argv[1]
f_output = argv[2]

# Read the files
o = Dataset(f_input, 'r')
lat = o.variables['lat'][:]
lon = o.variables['lon'][:]
number = o.variables['number'][:]
nbgauges = len(lat)

area_vs = o.variables['area_vs'][:]

dis_cmf = o.variables['outflw_cmf'][:]

ele_diff = o.variables['ele_diff'][:]

sfcelv_vs = o.variables['sfcelv_vs'][:]
#sfcelv_vs_max = o.variables['sfcelv_vs_max'][:]
#sfcelv_vs_min = o.variables['sfcelv_vs_min'][:]

sfcelv_cmf = o.variables['sfcelv_cmf'][:]
#sfcelv_cmf_max = o.variables['sfcelv_cmf_max'][:]
#sfcelv_cmf_min = o.variables['sfcelv_cmf_min'][:]
o.close()



# Mean values 
dis_cmf_mean = np.nanmean(dis_cmf, axis=0)


metric_number = 6
# error: pc_bias, correlation, NS, kge, rmse_nor
stat_daily, mb_notes = statis_cal(sfcelv_cmf, sfcelv_vs, ele_diff)
#stat_max = statis_cal(sfcelv_cmf_max, sfcelv_vs_max, ele_diff)
#stat_min = statis_cal(sfcelv_cmf_min, sfcelv_vs_min, ele_diff)



# Write the statistics to output
print (f_output)
o = Dataset(f_output,'w')
o.history="statistics for water surface elevation comparison against Hydroweb observations"

o.createDimension('stations', nbgauges)
o.createDimension('stat_type', stat_types )

v=o.createVariable('lat', 'f', ('stations'))
v.longname='latitude'
v[:] = lat[:]

v=o.createVariable('lon', 'f', ('stations'))
v.longname='longitude'
v[:] = lon[:]

v=o.createVariable('number', 'i', ('stations'))
v.longname='GRDC ID'
v[:] = number[:]

v=o.createVariable('area_vs', 'f', ('stations'))
v.longname='upstream area'
v.units='km^2'
v[:] = area_vs[:]

v=o.createVariable('dis_sim_mean','f',('stations'))
v.longname="mean discharge for simulation"
v.units='m3s-1'
v[:] = dis_cmf_mean[:]

v=o.createVariable('sfcelv_vs','f',('stations'))
v.longname="Water surface elevation for vistual station"
v.units='m'
v[:] = np.nanmean(sfcelv_vs[:],axis=0)

v=o.createVariable('sfcelv_cmf','f',('stations'))
v.longname="Water surface elevation for simulation"
v.units='m'
v[:] = np.nanmean(sfcelv_cmf[:],axis=0)

v=o.createVariable('stat_daily','f',('stations','stat_type'))
v.longname="statistics for all gauges for water surface elevation, in "+ str(stat_types) +" metrics"
v.notes= mb_notes
v[:] = stat_daily[:]

#v=o.createVariable('stat_max','f',('stations','stat_type'))
#v.longname="statistics for all gauges for max water surface elevation, in "+ str(stat_types) +" metrics"
#v.notes='pc_bias, correlation, NS, kge, rmse_nor, rv'
#v[:] = stat_max[:]

#v=o.createVariable('stat_min','f',('stations','stat_type'))
#v.longname="statistics for all gauges for min water surface elevation, in "+ str(stat_types) +" metrics"
#v.notes='pc_bias, correlation, NS, kge, rmse_nor, rv'
#v[:] = stat_min[:]


o.close()
