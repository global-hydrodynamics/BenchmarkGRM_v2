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
import params as pm
from multiprocessing import Pool
import datetime

stat_types = 14
def statis_cal(sim, obs):
    # pc_bias, correlation, NS, kge, rmse_nor

    sim[sim<0] = np.nan
    sim[sim>1e9] = np.nan
    obs[obs<0] = np.nan
    obs[obs>1e9] = np.nan

    statis_tmp = np.zeros( (nbgauges, stat_types), 'f')
    for i in range(nbgauges):
        statis_tmp[i,:] , mb_notes = errlib.metrics_check(sim[:,i], obs[:,i], stat_types)
        
    return statis_tmp, mb_notes



argv = sys.argv
runoff_folder = argv[1]
csize = float(argv[2])
syear = pm.startyear()
eyear = pm.endyear()
nyear = eyear - syear + 1

#f_input = argv[1]
f_output = argv[3]

# Read the observations 
# MODIS daily data in 2012
# Note that MODIS starts from 2001
syear = max(syear, 2001)

syear = 2012
eyear = 2012
# =============================
# Read the CMF variables 

lat_global = np.arange( -90 + csize / 2., 90, csize)
lon_global = np.arange( -180 + csize / 2. , 180, csize)

metrics = np.zeros((len(lat_global), len(lon_global)), 'f')
metrics[:] = -999.

nbdays = int((datetime.date(eyear+1, 1, 1) - datetime.date(syear, 1, 1)).days)

FLDARE_cmf = np.zeros((nbdays, len(lat_global), len(lon_global)),'f')
FLDARE_modis = np.zeros((nbdays, len(lat_global), len(lon_global)),'f')
'''
year = 2012
#f = runoff_folder + '/fldare' + str(year) + '.bin'
f = runoff_folder + '/fldare' + str(year) + '.bin'
fldare_cmf = np.fromfile(f, 'float32').reshape(-1, len(lat_global), len(lon_global))
fldare_cmf = np.flip(fldare_cmf, axis=1)
fldare_cmf[fldare_cmf>1e9] = 0 
print np.nanmean(fldare_cmf)

# Read Modis files
fd_modis = '/cluster/data6/x.zhou/work/WaterMask/MODIS/Full_daily_lat/'
f_modis = fd_modis + str(year) + '/modis_daily_global_6min.nc'
o = Dataset( f_modis, 'r')
fldare_modis = o.variables['day_sum_area'][:]
print np.nanmean(fldare_modis)
'''

for year in range(syear, eyear+1):
    s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
    e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)

    # Read CaMa-Flood outputs
    f = runoff_folder + '/fldare' + str(year) + '.bin'
    fldare_cmf = np.fromfile(f, 'float32').reshape(-1, len(lat_global), len(lon_global))
    fldare_cmf = np.flip(fldare_cmf, axis=1)
    fldare_cmf[fldare_cmf>1e9] = 0 
    FLDARE_cmf[s_days:e_days,:,:] = fldare_cmf
    print np.nanmean(FLDARE_cmf)

    # Read Modis files
    fd_modis = '/cluster/data6/x.zhou/work/WaterMask/MODIS/Full_daily_lat/'
    f_modis = fd_modis + str(year) + '/modis_daily_global_6min.nc'
    o = Dataset( f_modis, 'r')
    fldare_modis = o.variables['day_sum_area'][:]
    FLDARE_modis[s_days:e_days,:,:] = fldare_modis
    print np.nanmean(FLDARE_modis)

# calculate the evaluation metric for each pixel. 
# mean, correlation, NSE
Metrics = np.zeros((3,len(lat_global),len(lon_global)),'f')

# land

f_land = '/cluster/data6/x.zhou/CaMa_v400/VIC_BC/map/glb_06min_full/elevtn.bin'
land = np.fromfile(f_land, 'float32').reshape(-1, len(lat_global), len(lon_global))
print land.shape

land = np.flipud(land[0,:,:])

'''
def readfile(iy, ix):
    tmp = np.zeros((3,len(lat_global), len(lon_global), 'f'))
    if land[iy,ix] > 0:
        tmp[0,iy,ix] = errlib.pc_bias(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])
        tmp[1,iy,ix] = errlib.correlation(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])
        tmp[2,iy,ix] = errlib.NS(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])
    return tmp
'''

print datetime.datetime.now()

#pool = Pool(processes=20)

#for i in range(len(lat_global)):
#    for j in range(len(lon_global)):
Metrics[:] = -999
for iy in range(len(lat_global)):
    for ix in range(len(lon_global)):
        if land[iy,ix] > 0:
            if np.nanmean(FLDARE_cmf[:,iy,ix])>0 and np.nanmean(FLDARE_modis[:,iy,ix])>0:
                Metrics[0,iy,ix] = errlib.pc_bias(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])/100.
                Metrics[1,iy,ix] = errlib.correlation(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])
                Metrics[2,iy,ix] = errlib.NS(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])
                Metrics[3,iy,ix] = errlib.kge(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])
                Metrics[4,iy,ix] = errlib.rmse_nor(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])
                Metrics[5,iy,ix] = errlib.rv(FLDARE_cmf[:,iy,ix], FLDARE_modis[:,iy,ix])
                #print Metrics[:,iy,ix]
                #print np.nanmean(fldare_cmf[:,iy,ix])+np.nanmean(fldare_modis[:,iy,ix])
                #print fldare_cmf[:,iy,ix], fldare_modis[:,iy,ix]
                #print iy,ix,land[iy,ix],Metrics[:,iy,ix]
                #sys.exit()
        #tmp1 = pool.apply( readfile, args=(i,j))
        #Metrics += tmp1

#pool.close()
#pool.join

print datetime.datetime.now()

#f_output = 'test.nc'

# Write the statistics to output
o = Dataset(f_output,'w')
o.history="statistics for Water surface area comparison against MODIS observations"

o.createDimension('lat', len(lat_global))
o.createDimension('lon', len(lon_global))
o.createDimension('type', 3)


v=o.createVariable('lat', 'f', ('lat'))
v.longname='latitude'
v[:] = lat_global[:]

v=o.createVariable('lon', 'f', ('lon'))
v.longname='longitude'
v[:] = lon_global[:]

v=o.createVariable('metrics','f', ('type','lat','lon'))
v.longname='metrics values, bias in ratio, correction, NSE'
v[:] = Metrics[:]

o.close()