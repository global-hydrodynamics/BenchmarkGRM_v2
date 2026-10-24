#!/usr/bin/env python
# coding=utf-8
# select the river discharge data with several conditions
import numpy as np
from netCDF4 import Dataset
import datetime
import sys
sys.path.append('./../gosh/')
import string
import params as pm 

# basic settings from the params

syear = pm.startyear()
eyear = pm.endyear()
area_threshold = pm.area_threshold()
year_threshold = pm.year_threshold()
grdc_selected_file = pm.grdc_selected_file()

lat=[]
lon=[]
number=[]
area=[]
name=[]
river=[]
country=[]
nbdays = int((datetime.date(eyear+1,1,1) - datetime.date(syear,1,1)).days)
hydrographs= np.zeros( (nbdays, 10000), 'f')

count = 0
for fs in range(2):
    if fs == 0:
        f = pm.GRDC_folder()+'GRDC_Daily_Feb20_p1.nc'
        f_s_year = 1860
    if fs == 1:
        f = pm.GRDC_folder()+'GRDC_Daily_Feb20_p2.nc'
        f_s_year = 1806

    o = Dataset( f, 'r')
    area_all = o.variables['area'][:]
    for i in range(len(area_all)):
        if area_all[i] > area_threshold:
            s_day = int((datetime.date(syear, 1,1) - datetime.date(f_s_year,1,1)).days)
            e_day = int((datetime.date(eyear+1, 1,1) - datetime.date(f_s_year,1,1)).days)
            dis = o.variables['hydrographs'][s_day:e_day,i]

            tmp = np.copy(dis)
            tmp[tmp>1.e10] = 0
            tmp[tmp>0] = 1
            tmp[tmp<=0] = 0
            if np.sum(tmp) > 365 * year_threshold:
                lat.append(float(o.variables['lat'][i]))
                lon.append(float(o.variables['lon'][i]))
                area.append(float(o.variables['area'][i]))
                number.append(int(o.variables['number'][i]))
                #name.append(string.rstrip(string.join(o.variables['name'][i,:],sep='')))
                #river.append(string.rstrip(string.join(o.variables['river'][i,:],sep='')))
                #country.append(string.rstrip(string.join(o.variables['country'][i,:],sep='')))
                name.append((b"".join(o.variables['name'][i,:])).rstrip()) # Python version >= 3.0
                river.append((b"".join(o.variables['river'][i,:])).rstrip())
                country.append((b"".join(o.variables['country'][i,:])).rstrip())
                
                hydrographs[:, count] = dis
                #print len(tmp)
                #print np.sum(tmp)
                #print dis
                #print lat, lon, area
                #print number
                count += 1
                # print (count)
print (count)

# print name 

o = Dataset(grdc_selected_file, 'w')
o.history='Daily discharge starts from '+str(syear)+'-01-01'
o.threshold='Larger than '+str(area_threshold)+'km2 and with >'+ str(year_threshold)+' years data in '+str(syear) + '_' + str(eyear)

strlen=60

o.createDimension('lat', len(lat))
o.createDimension('lon', len(lon))
o.createDimension('stations', count)
o.createDimension('time', nbdays)
o.createDimension('str', strlen)

v=o.createVariable('lat', 'f', ('lat'))
v.longname='latitude'
v[:] = lat[:]

v=o.createVariable('lon', 'f', ('lon'))
v.longname='longitude'
v[:] = lon[:]

v=o.createVariable('area', 'f', ('stations'))
v.longname='upstream area'
v.unit='km2'
v[:] = area[:]

v=o.createVariable('number', 'i', ('stations'))
v.longname='GRDC ID'
v[:] = number[:]

stname=o.createVariable('name', 'c', ('stations','str',))
stname.long_name="Station Name"
for i in range(count) :
    nana=name[i]
    stname[i,:]=np.asarray(list(nana.ljust(strlen)))

riv=o.createVariable('river', 'c', ('stations','str',))
riv.long_name="River Name"
for i in range(count) :
    nana=river[i]
    riv[i,:]=np.asarray(list(nana.ljust(strlen)))

ctry=o.createVariable('country', 'c', ('stations','str',))
ctry.long_name="Country of station"
for i in range(count) :
    nana=country[i]
    ctry[i,:]=np.asarray(list(nana.ljust(strlen)))

v=o.createVariable('hydrographs', 'f', ('time', 'stations'))
v.longname='hydrographs at the GRDC points'
for i in range(count):
    v[:,i] = hydrographs[:,i]

o.close()





