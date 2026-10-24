#!/usr/bin/env python
# coding=utf-8
# This subfunction reformated water surface area (fldare) to 0.5degree, Monthly
# 
import sys
sys.path.append('./../src/modules/')
import numpy as np
from netCDF4 import Dataset
import errlib
import string 
import params as pm
import datetime

def region_sum( data , ratio = 1, method='sum'):
    if len(data.shape) == 2:
        x = data.shape[0]
        y = data.shape[1]
        xx = int(x / ratio)
        yy = int(y / ratio)
        if x - xx * ratio != 0 or y - yy * ratio != 0 :
            print "the orginal data cannot be converted to new data because of the shape"
            sys.exit()
        else:
            data_out = np.zeros( (xx, yy), 'f')
            for i in range(xx):
                for j in range(yy):
                    if method =='sum':
                        data_out[i,j] = np.nansum( data[i*ratio:i*ratio+ratio, j*ratio:j*ratio+ratio])
                    if method == 'mean' or method == 'ave':
                        data_out[i,j] = np.nanmean( data[i*ratio:i*ratio+ratio, j*ratio:j*ratio+ratio])

    if len(data.shape) == 3:
        x = data.shape[1]
        y = data.shape[2]
        #mask = np.zeros((x,y),'i')
        xx = int(x / ratio)
        yy = int(y / ratio)
        if x - xx * ratio != 0 or y - yy * ratio != 0 :
            print "the orginal data cannot be converted to new data because of the shape"
            sys.exit()
        else:
            data_out = np.zeros( (data.shape[0], xx, yy), 'f')
            for j in range(yy):
                for i in range(xx):
                    #mask[i*ratio:i*ratio+ratio, j*ratio:j*ratio+ratio] = 1 
                    for t in range(data.shape[0]):
                        if method =='sum':
                            data_out[t,i,j] = np.nansum( data[t,i*ratio:i*ratio+ratio, j*ratio:j*ratio+ratio])
                        if method == 'mean' or method == 'ave':
                            data_out[t,i,j] = np.nanmean( data[t,i*ratio:i*ratio+ratio, j*ratio:j*ratio+ratio])
    return data_out


def day2mon(data, year, method='ave'):
    leap = 0
    if (year - int(year / 4.) * 4) ==  0 :
        leap = 1
    if leap == 1:
        days = [31, 29, 31, 30, 31, 30 ,31, 31, 30, 31, 30, 31]
    else:
        days = [31, 28, 31, 30, 31, 30 ,31, 31, 30, 31, 30, 31]
    n = 0
    if len(data.shape)==1:
        data_out = np.zeros(12,'f')
        for i in range(len(days)):
            if method == 'ave':
                data_out[i] = np.mean(data[n:n+days[i]])
            if method == 'sum':
                data_out[i] = np.mean(data[n:n+days[i]])*days[i]
            n = n+ days[i]
    if len(data.shape)==2:
        data_out = np.zeros((12,data.shape[1]),'f')
        for i in range(len(days)):
            if method == 'ave':
                data_out[i,:] = np.mean(data[n:n+days[i],:])
            if method == 'sum':
                data_out[i,:] = np.mean(data[n:n+days[i],:]) * days[i]
            n = n+ days[i]
    if len(data.shape)==3:
        data_out = np.zeros((12,data.shape[1],data.shape[2]),'f')
        for i in range(len(days)):
            if method == 'ave':
                data_out[i,:,:] = np.mean(data[n:n+days[i],:,:],axis=0)
            if method == 'sum':
                data_out[i,:,:] = np.mean(data[n:n+days[i],:,:],axis=0)*days[i]
            n = n+ days[i]
    if len(data.shape)==4:
        data_out = np.zeros((12,data.shape[1],data.shape[2],data.shape[3]),'f')
        for i in range(len(days)):
            if method == 'ave':
                data_out[i,:,:,:] = np.mean(data[n:n+days[i],:,:,:],axis=0)
            if method == 'sum':
                data_out[i,:,:,:] = np.mean(data[n:n+days[i],:,:,:],axis=0)*days[i]
            n = n+ days[i]
    
    return data_out


argv = sys.argv
runoff_folder = argv[1]
csize = float(argv[2])
syear = pm.startyear()
eyear = pm.endyear()

#f_input = argv[1]
f_output = argv[3]

# Read the observations s
# Note that MODIS starts from 2001
syear = max(syear, 2001)
eyear = min(eyear, 2015)
nyears = eyear - syear + 1
ndays = int((datetime.date(eyear+1, 1, 1) - datetime.date(syear, 1, 1)).days)

# =============================
# Read the CMF variables 

lat_global = np.arange( -90 + csize / 2., 90, csize)
lon_global = np.arange( -180 + csize / 2. , 180, csize)

lat_global_30m = np.arange( -90 + csize / 2., 90, 0.5)
lon_global_30m = np.arange( -180 + csize / 2. , 180, 0.5)

metrics = np.zeros((len(lat_global), len(lon_global)), 'f')
metrics[:] = -999.

FLDARE_cmf = np.zeros((nyears*12, len(lat_global_30m), len(lon_global_30m)),'f')

print datetime.datetime.now()
for year in range(syear, eyear+1):
    #s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
    #e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
    s_mons = (year - syear) * 12
    e_mons = s_mons+12
    # Read CaMa-Flood outputs
    f = runoff_folder + '/fldare' + str(year) + '.bin'
    fldare_cmf = np.fromfile(f, 'float32').reshape(-1, len(lat_global), len(lon_global)) / 1.e6
    fldare_cmf = np.flip(fldare_cmf, axis=1)
    fldare_cmf[fldare_cmf>1e9] = 0 

    #tmp = day2mon(region_sum(fldare_cmf, int(0.5/csize)))
    tmp = region_sum(day2mon(fldare_cmf,year), int(0.5/csize))
    FLDARE_cmf[s_mons:e_mons,:,:] = tmp
print np.nanmean(FLDARE_cmf)

print datetime.datetime.now()
# ==================================================================
# observations
# Read GIEMS data
f_giems = pm.WSA_file()
o = Dataset(f_giems,'r')
s_mons = (syear - 1992) * 12
e_mons = s_mons + nyears * 12
fldare_giems = o.variables['fldare'][s_mons:e_mons,:,:] 
fldare_giems[fldare_giems<0] = 0
fldare_giems[fldare_giems>1e9] = 0
FLDARE_giems = region_sum(fldare_giems,2)


# Write the statistics to output
o = Dataset(f_output,'w')
o.history="simulations & observation of floodplain area. Period: "+ str(syear) + '-' + str(eyear)
o.createDimension('time', nyears*12)
o.createDimension('lat', len(lat_global_30m))
o.createDimension('lon', len(lon_global_30m))

v=o.createVariable('lat', 'f', ('lat'))
v.longname='latitude'
v[:] = lat_global_30m[:]

v=o.createVariable('lon', 'f', ('lon'))
v.longname='longitude'
v[:] = lon_global_30m[:]

v=o.createVariable('fldare_cmf','f', ('time','lat','lon'))
v.longname='floodplain area in simulations'
v.units='km2'
v[:] = FLDARE_cmf[:]

v=o.createVariable('fldare_giems','f', ('time','lat','lon'))
v.longname='floodplain area in GIEMS'
v.units='km2'
v[:] = FLDARE_giems[:]

o.close()

