#!/usr/bin/env python
# coding=utf-8
# This sub program read and calculate the statistics of the river discharge 
# for simulations against observations 
# The output is the statistical diagnosis (e.g., bias, correlation, NSE) for each gauge
import sys
sys.path.append('./../src/modules/')
import numpy as np
from netCDF4 import Dataset
import errlib
import string 



stat_types = 14
def statis_cal(sim, obs):
    # pc_bias, correlation, NS, kge, rmse_nor

    sim[sim<0] = np.nan
    sim[sim>1e9] = np.nan
    obs[obs<0] = np.nan
    obs[obs>1e9] = np.nan

    statis_tmp = np.zeros( (nbgauges, stat_types), 'f')
    for i in range(nbgauges):
        if np.nanmean(obs[:,i]) <= 0:
            statis_tmp[i,:] = -999
        else:
            statis_tmp[i,:], mb_notes = errlib.metrics_check(sim[:,i], obs[:,i], stat_types)
        
    return statis_tmp, mb_notes


argv = sys.argv
f_input = argv[1]
f_output = argv[2]
f_basin_input = argv[3]
f_basin_output = argv[4]

# Read the files
o = Dataset(f_input, 'r')
lat = o.variables['lat'][:]
lon = o.variables['lon'][:]
number = o.variables['number'][:]
area_grdc = o.variables['area_grdc'][:]
nbgauges = len(lat)

dis_grdc = o.variables['hydrographs_grdc'][:]
#dis_grdc_max = o.variables['hydrographs_grdc_max'][:]
#dis_grdc_min = o.variables['hydrographs_grdc_min'][:]

dis_sim = o.variables['hydrographs_cmf'][:]
#dis_sim_max = o.variables['hydrographs_cmf_max'][:]
#dis_sim_min = o.variables['hydrographs_cmf_min'][:]
o.close()

# Mean values 
dis_grdc_mean = np.nanmean(dis_grdc, axis=0)
dis_sim_mean = np.nanmean(dis_sim, axis=0)


# error: pc_bias, correlation, NS, kge, rmse_nor
stat_daily, mb_notes = statis_cal(dis_sim, dis_grdc)
#stat_max = statis_cal(dis_sim_max, dis_grdc_max)
#stat_min = statis_cal(dis_sim_min, dis_grdc_min)

# Write the statistics to output
print (f_output)
o = Dataset(f_output,'w')
o.history="statistics for discharge comparison against GRDC observations"

o.createDimension('stations', nbgauges)
o.createDimension('stat_type', stat_types)

v=o.createVariable('lat', 'f', ('stations'))
v.longname='latitude'
v[:] = lat[:]

v=o.createVariable('lon', 'f', ('stations'))
v.longname='longitude'
v[:] = lon[:]

v=o.createVariable('number', 'i', ('stations'))
v.longname='GRDC ID'
v[:] = number[:]

v=o.createVariable('area_grdc', 'f', ('stations'))
v.longname='upstream area'
v.units='km^2'
v[:] = area_grdc[:]

v=o.createVariable('dis_grdc_mean','f',('stations'))
v.longname="mean discharge for grdc"
v.units='m3s-1'
v[:] = dis_grdc_mean[:]

v=o.createVariable('dis_sim_mean','f',('stations'))
v.longname="mean discharge for simulation"
v.units='m3s-1'
v[:] = dis_sim_mean[:]

v=o.createVariable('stat_daily','f',('stations','stat_type'))
v.longname="statistics for all gauges for daily discharge, in "+str(stat_types)+" metric"
v.notes=mb_notes
v[:] = stat_daily[:]


#v=o.createVariable('stat_max','f',('stations','stat_type'))
#v.longname="statistics for all gauges for max annual discharge, in five metric"
#v.notes=mb_notes
#v[:] = stat_max[:]

#v=o.createVariable('stat_min','f',('stations','stat_type'))
#v.longname="statistics for all gauges for min annual discharge, in five metric"
#v.notes=mb_notes
#v[:] = stat_min[:]

o.close()


sys.exit()

# evaluate the performance in the large rivers (100)
# Read the files
o = Dataset(f_basin_input, 'r')
lat = o.variables['lat'][:]
lon = o.variables['lon'][:]
number = o.variables['number'][:]
area_grdc = o.variables['area_grdc'][:]
nbgauges = len(lat)

dis_grdc = o.variables['hydrographs_grdc'][:]
dis_sim = o.variables['hydrographs_cmf'][:]
#dis_sim_outlet = o.variables['hydrographs_cmf_outlet'][:]

# Mean values 
dis_grdc_mean = np.nanmean(dis_grdc, axis=0)
dis_sim_mean = np.nanmean(dis_sim, axis=0)

stat_daily, mb_notes = statis_cal(dis_sim, dis_grdc)

for i in range(100):
    print (np.nanmean(dis_grdc[:,i]), np.nanmean(dis_sim[:,i]), stat_daily[i,:])

o = Dataset(f_basin_output,'w')
o.history="statistics for discharge comparison against GRDC observations"

o.createDimension('stations', nbgauges)
o.createDimension('stat_type', stat_types)

v=o.createVariable('lat', 'f', ('stations'))
v.longname='latitude'
v[:] = lat[:]

v=o.createVariable('lon', 'f', ('stations'))
v.longname='longitude'
v[:] = lon[:]

v=o.createVariable('number', 'i', ('stations'))
v.longname='GRDC ID'
v[:] = number[:]

v=o.createVariable('area_grdc', 'f', ('stations'))
v.longname='upstream area'
v.units='km^2'
v[:] = area_grdc[:]

v=o.createVariable('dis_grdc_mean','f',('stations'))
v.longname="mean discharge for grdc"
v.units='m3s-1'
v[:] = dis_grdc_mean[:]

v=o.createVariable('dis_sim_mean','f',('stations'))
v.longname="mean discharge for simulation"
v.units='m3s-1'
v[:] = dis_sim_mean[:]

v=o.createVariable('stat_daily','f',('stations','stat_type'))
v.longname="statistics for all gauges for daily discharge, in five metric"
v.notes=mb_notes
v[:] = stat_daily[:]

o.close()
