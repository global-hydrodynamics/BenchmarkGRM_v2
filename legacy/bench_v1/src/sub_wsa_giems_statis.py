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
f_input = argv[1]
f_output = argv[2]
syear = pm.startyear()
eyear = pm.endyear()


# Read the observations s
# Note that MODIS starts from 2001
syear = max(syear, 2001)
eyear = min(eyear, 2015)
nyears = eyear - syear + 1
ndays = int((datetime.date(eyear+1, 1, 1) - datetime.date(syear, 1, 1)).days)

# =============================
# Read the CMF variables
print datetime.datetime.now()

o = Dataset(f_input,'r')
lat_global_30m = o.variables['lat'][:]
lon_global_30m = o.variables['lon'][:]
FLDARE_cmf = o.variables['fldare_cmf'][:]

print datetime.datetime.now()
f_giems = pm.outfolder()+pm.exptag()+"/temp_out/" + 'wsa_giems_monthly.nc'
o = Dataset(f_giems,'r')
lat_global_30m = o.variables['lat'][:]
lon_global_30m = o.variables['lon'][:]
FLDARE_giems = o.variables['fldare_giems'][:]

# calculate the evaluation metric for each pixel. 
# mean, correlation, NSE
stat_types = 14 
Metrics = np.zeros(( stat_types,len(lat_global_30m),len(lon_global_30m)),'f')

# land
'''
f_land = '/cluster/data6/x.zhou/CaMa_v400/VIC_BC/map/glb_06min_full/elevtn.bin'
land = np.fromfile(f_land, 'float32').reshape(-1, len(lat_global), len(lon_global))
print land.shape

land = np.flipud(land[0,:,:])
'''

print datetime.datetime.now()


#for i in range(len(lat_global)):
#    for j in range(len(lon_global)):
Metrics[:] = -999
for ix in range(len(lon_global_30m)):
    for iy in range(len(lat_global_30m)):
        if np.nanmean(FLDARE_cmf[:,iy,ix])>0 and np.nanmean(FLDARE_giems[:,iy,ix])>0:
            #print FLDARE_cmf[:,iy,ix], FLDARE_giems[:,iy,ix]
            Metrics[:,iy,ix], mb_notes = errlib.metrics_check(FLDARE_cmf[:,iy,ix], FLDARE_giems[:,iy,ix], stat_types)


print datetime.datetime.now()

#f_output = 'test.nc'

# Write the statistics to output
o = Dataset(f_output,'w')
o.history="statistics for Water surface area comparison against GIEMS observations"

o.createDimension('lat', len(lat_global_30m))
o.createDimension('lon', len(lon_global_30m))
o.createDimension('type', stat_types)


v=o.createVariable('lat', 'f', ('lat'))
v.longname='latitude'
v[:] = lat_global_30m[:]

v=o.createVariable('lon', 'f', ('lon'))
v.longname='longitude'
v[:] = lon_global_30m[:]

v=o.createVariable('metrics','f', ('type','lat','lon'))
v.longname=mb_notes
v[:] = Metrics[:]

o.close()



