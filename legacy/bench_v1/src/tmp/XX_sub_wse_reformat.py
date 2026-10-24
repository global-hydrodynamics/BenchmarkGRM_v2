#!/usr/bin/env python
# coding=utf-8
# Extract CMF sfcelv at corresponding gauges and store them into a separate file
#
import os, sys
sys.path.append('./../src/modules/')
sys.path.append('./../gosh/')
import numpy as np
from netCDF4 import Dataset
import datetime
import string
from read_discharge import read_discharge, read_discharge_multi
import params as pm

argv = sys.argv
runoff_folder = argv[1]
csize = float(argv[2])
dis_out_file = argv[3]


TAG = pm.exptag()
syear = pm.startyear()
eyear = pm.endyear()
mapfolder=pm.mapfloder()

# os.system("ln -s ./modules/read_discharge.so .")



ssize=12
def baseflow( dis, day):
    t = len(dis)
    #data = np.zeros( t - day, 'f')
    #for i in range(t-day):
    #    data[i] = np.nanmean( dis[i:i+day]) 
    #t1 = np.nanmin(data) 

    data = np.zeros( (day, t-day), 'f')
    for i in range( day):
        data[i,:] = dis[i:t+i-day]
    tmp = np.nanmean( data, axis= 0 )
    return np.nanmin(tmp)
    


#pdf = PdfPages( pwd + 'gauges.pdf')
def read_dis_multi(ix1, iy1, ix2, iy2, syear, eyear, number, lat, lon, grdc_mean):
    #print ix1,iy1
    dis = np.zeros( (len(ix1), nbdays), 'f')
    dis_max = np.zeros( (len(ix1), nbyears), 'f')
    dis_min = np.zeros( (len(ix1), nbyears), 'f')
    dis_q10 = np.zeros( (len(ix1), nbyears), 'f')
    for year in range(syear, eyear+1):
        print (1,year)
        s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
        e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
        
        f = runoff_folder + '/outflw'+str(year)+'.bin'
        tmp = read_discharge_multi( ix1, iy1, ix2, iy2, e_days-s_days, f, len(lon_global), len(lat_global))

        #print f, tmp
        #print year, e_days - s_days, s_days, e_days, outflw.shape
        dis[:,s_days:e_days] = tmp
        dis_max[:,year-syear] = np.nanmax(tmp, axis=1)
        dis_min[:,year-syear] = np.nanmin(tmp, axis=1)
        for j in range(len(ix1)):
            dis_q10[j,year-syear] = baseflow( tmp[j,:], 10)

    return dis , dis_max, dis_min, dis_q10

def read_rivdph_multi(ix1, iy1, ix2, iy2, syear, eyear, number, lat, lon, grdc_mean):
    #print ix1,iy1
    dis = np.zeros( (len(ix1), nbdays), 'f')
    dis_max = np.zeros( (len(ix1), nbyears), 'f')
    dis_min = np.zeros( (len(ix1), nbyears), 'f')
    for year in range(syear, eyear+1):
        print (2, year)
        s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
        e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
        
        f = runoff_folder + '/sfcelv'+str(year)+'.bin'
        tmp = read_discharge_multi( ix1, iy1, ix2, iy2, e_days-s_days, f, len(lon_global), len(lat_global))
        
        #print f, tmp
        #print year, e_days - s_days, s_days, e_days, outflw.shape
        dis[:,s_days:e_days] = tmp
        dis_max[:,year-syear] = np.nanmax(tmp, axis=1)
        dis_min[:,year-syear] = np.nanmin(tmp, axis=1)
        
        f = mapfolder + '/elevtn.bin'
        elevtn = read_discharge_multi( ix1, iy1, ix2, iy2, 1, f, len(lon_global), len(lat_global))

    return dis, dis_max, dis_min, elevtn 

# read dicharge from CMF outputs 
def read_dis(ix1, iy1, ix2, iy2, syear, eyear, number, lat, lon, grdc_mean):
    dis = np.zeros( nbdays, 'f')
    dis_max = np.zeros( nbyears, 'f')
    dis_min = np.zeros( nbyears, 'f')
    dis_q10 = np.zeros( nbyears, 'f')

    for year in range(syear, eyear+1):
        s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
        e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
        
        f = runoff_folder + '/outflw'+str(year)+'.bin'

        #outflw = np.fromfile(f, 'float32').reshape(-1,len(lat_global), len(lon_global))
        #if ix2 < 0 and iy2 < 0:
        #    tmp = outflw[:,iy1, ix1]
        #else:
        #    tmp = outflw[:,iy1, ix1] + outflw[:,iy2, ix2]

        #print tmp

        tmp = read_discharge( ix1+1, iy1+1, ix2+1, iy2+1, e_days-s_days, f, len(lon_global), len(lat_global))

        #print year, e_days - s_days, s_days, e_days, outflw.shape
        dis[s_days:e_days] = tmp
        dis_max[year-syear] = np.nanmax(tmp)
        dis_min[year-syear] = np.nanmin(tmp)
        dis_q10[year-syear] = baseflow(tmp, 10)

        '''
        # this is to check if the location is right or not.
        fig = plt.figure(figsize=(ssize ,ssize*0.5),dpi=300)
        ax = fig.add_axes([0.1, 0.1, 0.8, 0.8])
        plt.title('GRDC: '+ str(number))

        tmp = np.nanmean(outflw, axis=0)
        tmp = np.ma.masked_where(tmp > 1.e10, tmp)
        tmp = np.ma.masked_where(tmp <=0 , tmp)
        im2=plt.imshow(tmp, cmap=cm.YlOrRd, extent=(-180,180,-90,90))

        plt.scatter( lon, lat, s= 20, c='r')
        plt.scatter( lon_global[ix1], lat_global[iy1], s=10, c='b')

        divider = make_axes_locatable(ax)
        cax = divider.append_axes("right", size="2%", pad=0.15)

        cbar=plt.colorbar(im2, cax=cax)
        cbar.set_label( 'Average discharge (m3/s)', size=ssize)
        cbar.ax.tick_params(labelsize=ssize)

        pdf.savefig()
        plt.close()

        # ===== 
        fig = plt.figure(figsize=(ssize ,ssize*0.5),dpi=300)
        ax = fig.add_axes([0.1, 0.1, 0.8, 0.8])
        plt.title('GRDC: '+ str(number) + ' dis(grdc):' + str(int(grdc_mean)) + ' (cmf):'+str(int(np.nanmean(dis))))

        tmp = np.nanmean(outflw, axis=0)
        tmp = np.ma.masked_where(tmp > 1.e10, tmp)
        tmp = np.ma.masked_where(tmp <=0 , tmp)
        vmax = np.nanmax( tmp[iy1-12:iy1+12, ix1-12:ix1+12] )
        im2=plt.imshow(tmp, cmap=cm.YlOrRd, extent=(-180,180,-90,90), vmax=vmax)

        plt.scatter( lon, lat, s= 20, c='r', label='GRDC')
        plt.scatter( lon_global[ix1], lat_global[iy1], s=10, c='b', label='CMF')

        ax.set_xlim( lon - 3, lon + 3)
        ax.set_ylim( lat - 3, lat + 3)

        divider = make_axes_locatable(ax)
        cax = divider.append_axes("right", size="2%", pad=0.15)

        cbar=plt.colorbar(im2, cax=cax)
        cbar.set_label( 'Average discharge (m3/s)', size=ssize)
        cbar.ax.tick_params(labelsize=ssize)
        plt.legend(loc=0)

        pdf.savefig()
        plt.close()
        '''

        #print outflw.shape
        #print outflw[:,iy1,ix1]

        #print lon, lat, lon_global[ix1], lat_global[iy1]
    return dis, dis_max, dis_min

# =============================
# Read the GRDC daily data(only selected gauges)
name = []
river = []
country = []

o = Dataset(pm.hydroweb_selected_file(), 'r')
grdc_styear = pm.startyear()

lat = o.variables['lat'][:]
lon = o.variables['lon'][:]
y_coord = o.variables['y_coord'][:]
x_coord = o.variables['x_coord'][:]
area = o.variables['area'][:]
number = o.variables['number'][:]
ele_diff = o.variables['ele_diff'][:]
sfcelv_hydroweb = o.variables['sfcelv'][:]
sfcelv_hydroweb[sfcelv_hydroweb>1.e10] = np.nan
sfcelv_hydroweb[sfcelv_hydroweb<-900] = np.nan
for i in range(len(lat)):
    #name.append(string.rstrip(string.join(o.variables['name'][i],sep='')))
    #river.append(string.rstrip(string.join(o.variables['river'][i],sep='')))
    #country.append(string.rstrip(string.join(o.variables['country'][i],sep='')))
    name.append((b"".join(o.variables['name'][i,:])).rstrip()) # Python version >= 3.0
    river.append((b"".join(o.variables['river'][i,:])).rstrip())
    country.append((b"".join(o.variables['country'][i,:])).rstrip())

c_history=getattr(o, 'history')
c_threshold=getattr(o, 'threshold')
    
o.close()
# =============================
# Read the CMF variables 
# Find the corresponding grid/unit-catchment in CMF

lat_global = np.arange( 90 - csize / 2., -90, -csize)
lon_global = np.arange( -180 + csize / 2. , 180, csize)

# =============================
# define the variables that will be writen to files
# could be simpler, but use same strucutres as that for discharge. 
coll_area_grdc = []
#coll_area_cmf = []

coll_lat = []
coll_lon = []
coll_ele_diff = []
coll_number = []
coll_name = []
coll_river = []
coll_country = []

nbdays = int( (datetime.date(eyear + 1, 1,1) - datetime.date(syear, 1, 1)). days)
nbyears = eyear - syear + 1

coll_dis = np.zeros( (nbdays, len(lat), 2), 'f')
#coll_dis_max = np.zeros( ( nbyears, len(lat), 2), 'f')
#coll_dis_min = np.zeros( ( nbyears, len(lat), 2), 'f')
#coll_dis_q10 = np.zeros( ( nbyears, len(lat), 2), 'f')


IX1=[];IY1=[];IX2=[];IY2=[]

# =============================
# loop from the first gauges to check if it exists in grdc definitions
# if exists, read the CMF outflw
count = 0 
for i in range(len(lat)):
    #for i in range(10):
    coll_area_grdc.append(area[i])
    #coll_area_cmf.append(area_cmf[a])
    coll_lat.append(lat[i])
    coll_lon.append(lon[i])
    coll_ele_diff.append(ele_diff[i])
    coll_number.append(number[i])
    coll_name.append(name[i])
    coll_river.append(river[i])
    coll_country.append(country[i])

    for year in range(syear, eyear+1):
        s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
        e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
        s_days_grdc = int( (datetime.date(year , 1,1) - datetime.date(grdc_styear, 1, 1)). days)
        e_days_grdc = int( (datetime.date(year+1, 1, 1) - datetime.date(grdc_styear, 1, 1)). days)

        #print s_days_grdc, e_days_grdc
        coll_dis[s_days:e_days, count, 0] = sfcelv_hydroweb[s_days_grdc:e_days_grdc,i]
        #coll_dis_max[year-syear,count,0] = np.nanmax( sfcelv_hydroweb[s_days_grdc:e_days_grdc,i] )
        #coll_dis_min[year-syear,count,0] = np.nanmin( sfcelv_hydroweb[s_days_grdc:e_days_grdc,i] )
        #coll_dis_q10[year-syear,count,0] = baseflow( sfcelv_hydroweb[s_days_grdc:e_days_grdc,i], 10 )


    tmp = sfcelv_hydroweb[:,i]
    tmp[tmp>1.e10] = np.nan

    IX1.append(x_coord[i])
    IY1.append(y_coord[i])
    IX2.append(-9999)  # Not two divers
    IY2.append(-9999)
    #dis_cmf, dis_cmf_max = read_dis(ix1[a], iy1[a], ix2[a], iy2[a], syear, eyear, number[i], lat[i], lon[i], np.nanmean(tmp)) 
    #coll_dis[:, count, 1] = dis_cmf
    #coll_dis_max[:,count, 1] = dis_cmf_max

    #tmp1 =  np.nanmean(coll_dis[:,count,0])
    #tmp2 = np.nanmean(coll_dis[:,count,1])
    #print i, number[i], name[i], river[i], country[i], lon[i], lat[i], area[i], lon_global[ix1[a]], lat_global[iy1[a]], area_cmf[a], tmp1, tmp2, tmp2/tmp1

    count += 1


dis_cmf, dis_cmf_max, dis_cmf_min, dis_cmf_q10 = read_dis_multi(IX1, IY1, IX2, IY2, syear, eyear, number[i], lat[i], lon[i], np.nanmean(tmp)) 
dis_cmf = dis_cmf.T

sfcelv_cmf, sfcelv_cmf_max, sfcelv_cmf_min, Elevtn = read_rivdph_multi(IX1, IY1, IX2, IY2, syear, eyear, number[i], lat[i], lon[i], np.nanmean(tmp)) 
coll_dis[:,:count,1] = sfcelv_cmf.T
#coll_dis_max[:,:count,1] = sfcelv_cmf_max.T
#coll_dis_min[:,:count,1] = sfcelv_cmf_min.T

print ("write the results.")

o = Dataset( dis_out_file, 'w')
o.history=c_history
o.threshold=c_threshold

o.createDimension('lat', len(coll_lat))
o.createDimension('lon', len(coll_lon))
o.createDimension('stations', len(coll_lat))
o.createDimension('nbdays', nbdays)
o.createDimension('nbyears', nbyears)
strlen=60
o.createDimension('str', strlen)

v=o.createVariable('lat', 'f', ('lat'))
v.longname='latitude'
v[:] = coll_lat[:]

v=o.createVariable('lon', 'f', ('lon'))
v.longname='longitude'
v[:] = coll_lon[:]

v=o.createVariable('elevtn', 'f', ('stations'))
v.longname='elevation of the unit catchment'
v[:] = Elevtn[:]

v=o.createVariable('ele_diff', 'f', ('stations'))
v.longname='elevation difference (ele_mouth - ele_VS)'
v[:] = coll_ele_diff[:]

stname=o.createVariable('name', 'c', ('stations','str',))
stname.long_name="Station Name"
for i in range(count) :
    nana=coll_name[i]
    stname[i,:]=np.asarray(list(nana.ljust(strlen)))

riv=o.createVariable('river', 'c', ('stations','str',))
riv.long_name="River Name"
for i in range(count) :
    nana=coll_river[i]
    riv[i,:]=np.asarray(list(nana.ljust(strlen)))

ctry=o.createVariable('country', 'c', ('stations','str',))
ctry.long_name="Country of station"
for i in range(count) :
    nana=coll_country[i]
    ctry[i,:]=np.asarray(list(nana.ljust(strlen)))

v=o.createVariable('area_vs', 'f', ('stations'))
v.longname='upstream area of GRDC'
v.unit='km2'
v[:] = coll_area_grdc[:]

#v=o.createVariable('area_cmf', 'f', ('stations'))
#v.longname='upstream area of CMF'
#v.unit='km2'
#v[:] = coll_area_cmf[:]

v=o.createVariable('number', 'i', ('stations'))
v.longname='GRDC ID'
v[:] = coll_number[:]

v=o.createVariable('sfcelv_vs', 'f', ('nbdays', 'stations'))
v.longname='WSE at the VS points'
for i in range(count):
    v[:,i] = coll_dis[:,i,0]

v=o.createVariable('sfcelv_cmf', 'f', ('nbdays', 'stations'))
v.longname='WSE at the CMF estimation'
for i in range(count):
    v[:,i] = coll_dis[:,i,1]

#v=o.createVariable('sfcelv_vs_max', 'f', ('nbyears', 'stations'))
#v.longname='Annual maximum WSE at the VS points'
#for i in range(count):
#    v[:,i] = coll_dis_max[:,i,0]

#v=o.createVariable('sfcelv_cmf_max', 'f', ('nbyears', 'stations'))
#v.longname='Annual maximum WSE at the CMF estimation'
#for i in range(count):
#    v[:,i] = coll_dis_max[:,i,1]

#v=o.createVariable('sfcelv_vs_min', 'f', ('nbyears', 'stations'))
#v.longname='Annual minimum WSE at the VS points'
#for i in range(count):
#    v[:,i] = coll_dis_min[:,i,0]

#v=o.createVariable('sfcelv_cmf_min', 'f', ('nbyears', 'stations'))
#v.longname='Annual minimum WSE at the CMF estimation'
#for i in range(count):
#    v[:,i] = coll_dis_min[:,i,1]

v=o.createVariable('outflw_cmf', 'f', ('nbdays', 'stations'))
v.longname='River discharge at the CMF estimation'
for i in range(count):
    v[:,i] = dis_cmf[:,i]


o.close()

#pdf.close()
