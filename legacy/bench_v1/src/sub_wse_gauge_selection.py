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
wse_obsnum_threshold = pm.wse_obsnum_threshold()
hydroweb_selected_file = pm.hydroweb_selected_file()

lat=[]
lon=[]
y_coord=[]
x_coord=[]
number=[]
ele_diff=[]
area=[]
name=[]
river=[]
country=[]
nbdays = int((datetime.date(eyear+1,1,1) - datetime.date(syear,1,1)).days)
sfcelv = np.zeros( (nbdays, 20000), 'f')

count = 0
WSE_file = pm.WSE_file()
f_s_year = 1979

o = Dataset( WSE_file, 'r')
area_all = o.variables['area_vs'][:]/1.e6

print ('len(area_all)', len(area_all))
print (area_all)
print (np.max(area_all))


for i in range(len(area_all)):
    if area_all[i] > area_threshold:
        s_day = int((datetime.date(syear, 1,1) - datetime.date(f_s_year,1,1)).days)
        e_day = int((datetime.date(eyear+1, 1,1) - datetime.date(f_s_year,1,1)).days)
        wse = o.variables['sfcelv_hydroweb'][s_day:e_day,i]

        tmp = np.ones(len(wse))
        tmp[wse>1.e5] = 0
        tmp[wse<=-900] = 0

        if np.sum(tmp) > wse_obsnum_threshold:
            lat.append(float(o.variables['lat'][i]))
            lon.append(float(o.variables['lon'][i]))
            y_coord.append(o.variables['y-coord'][i])
            x_coord.append(o.variables['x-coord'][i])
            ele_diff.append(float(o.variables['ele_diff'][i]))
            area.append(float(o.variables['area_vs'][i]/1e6))
            number.append(int(o.variables['number'][i]))
            #name.append(string.rstrip(string.join(o.variables['name'][i,:],sep='')))
            #river.append(string.rstrip(string.join(o.variables['river'][i,:],sep='')))
            #country.append(string.rstrip(string.join(o.variables['country'][i,:],sep='')))
            name.append(("".join(o.variables['name'][i,:])).rstrip()) # Python version >= 3.0
            river.append(("".join(o.variables['river'][i,:])).rstrip())
            country.append(("".join(o.variables['country'][i,:])).rstrip())
            
            sfcelv[:, count] = wse
            count += 1
            # print (count)
print (count)

# print name 

o = Dataset(hydroweb_selected_file, 'w')
o.history='Time starts from '+str(syear)+'-01-01'
o.threshold='Larger than '+str(area_threshold)+'km2 and with >'+ str(wse_obsnum_threshold)+' days data in '+str(syear) + '_' + str(eyear)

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

v=o.createVariable('y_coord', 'f', ('lat'))
v.longname='y coordinate of the CMF grid'
v[:] = y_coord[:]

v=o.createVariable('x_coord', 'f', ('lon'))
v.longname='x coordinate of the CMF grid'
v[:] = x_coord[:]

v=o.createVariable('area', 'f', ('stations'))
v.longname='upstream area of virtual station'
v.unit='km2'
v[:] = area[:]

v=o.createVariable('ele_diff', 'f', ('stations'))
v.longname='Elevation difference (ele_mouth - ele_VS)'
v.unit='m'
v[:] = ele_diff[:]

v=o.createVariable('number', 'i', ('stations'))
v.longname='Virtual station ID'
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

v=o.createVariable('sfcelv', 'f', ('time', 'stations'))
v.longname='water surface elevation at the Virtual Stations'
for i in range(count):
    v[:,i] = sfcelv[:,i]

o.close()





