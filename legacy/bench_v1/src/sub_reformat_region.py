#!/usr/bin/env python
# coding=utf-8
# Extract CMF discharge at corresponding gauges and store them into a separate file
#
import os, sys
sys.path.append('./../src/modules/')
sys.path.append('./../gosh/')
import numpy as np
from netCDF4 import Dataset
import datetime
import string
from read_discharge import read_discharge, read_discharge_multi, read_dph_multi
import params as pm
import re
import sub_gloabl_params

argv = sys.argv
var = argv[1]
runoff_folder = argv[2]
dis_out_file = argv[3]
if var == 'dis':
    dis_out_basin_file = argv[4]


syear = pm.startyear()
eyear = pm.endyear()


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
    
# Read discharge from files
# multiple gauges
def read_dis_multi(ix1, iy1, ix2, iy2, syear, eyear):
    dis = np.zeros( (len(ix1), nbdays), 'f')
    dis_max = np.zeros( (len(ix1), nbyears), 'f')
    dis_min = np.zeros( (len(ix1), nbyears), 'f')
    dis_q10 = np.zeros( (len(ix1), nbyears), 'f')
    for year in range(syear, eyear+1):
        print ('outflw',year)
        s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
        e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
        
        if os.path.exists( runoff_folder + '/outflw' + str(year) + '.bin'):
            f = runoff_folder + '/outflw'+str(year)+'.bin'
            tmp = read_discharge_multi( ix1, iy1, ix2, iy2, e_days-s_days, f, len(lon_global), len(lat_global))
        elif os.path.exists( runoff_folder + '/o_outflw' + str(year) + '.nc'):
            # read netcdf file 
            f = runoff_folder + '/o_outflw'+str(year)+'.nc'
            tmp = read_var_multi_netcdf(ix1, iy1, ix2, iy2, e_days-s_days, f, 'outflw')
        else:
            print ('ERROR & STOP: cannot find the correct data')
            print ('runoff:', runoff_folder, year)
            sys.exit()

        dis[:,s_days:e_days] = tmp
        dis_max[:,year-syear] = np.nanmax(tmp, axis=1)
        dis_min[:,year-syear] = np.nanmin(tmp, axis=1)
        for j in range(len(ix1)):
            dis_q10[j,year-syear] = baseflow( tmp[j,:], 10)

    #print (ix1,iy1, np.mean(dis,axis=1))
    return dis , dis_max, dis_min, dis_q10

def find_closest_index(arithmetic_sequence, target):

    closest_index = min(range(len(arithmetic_sequence)), key=lambda i: abs(arithmetic_sequence[i] - target))
    return closest_index

def read_dis_multi_glofas(s_lat, s_lon, syear, eyear):
    dis = np.zeros( (len(s_lat), nbdays), 'f')
    dis_max = np.zeros( (len(s_lat), nbyears), 'f')
    dis_min = np.zeros( (len(s_lat), nbyears), 'f')
    dis_q10 = np.zeros( (len(s_lat), nbyears), 'f')

    f = '/work/a06/x.zhou/data/GloFAS/his_lisflood/yearly/glofas_'+str(syear)+'.nc'
    o = Dataset(f, 'r')
    lat = o.variables['lat'][:]
    lon = o.variables['lon'][:]-360
    
    
    #ilat = []; ilon = []
    #for k in range(len(s_lat)):
    #    ilat.append(find_closest_index(lat, s_lat[k]))
    #    ilon.append(find_closest_index(lon, s_lon[k]))

    for year in range(syear, eyear+1):
        print ('outflw',year)
        s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
        e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
        
        f = '/work/a06/x.zhou/data/GloFAS/his_lisflood/yearly/glofas_'+str(year)+'.nc'
        if os.path.exists(f):
            o = Dataset(f,'r')
            for k in range(len(s_lat)):
                ilat = find_closest_index(lat, s_lat[k])
                ilon = find_closest_index(lon, s_lon[k])
                tmp = o.variables['dis24'][:,ilat,ilon]
                #print (np.mean(tmp),tmp[:])

                dis[k,s_days:e_days] = tmp[:]
                dis_max[k,year-syear] = np.nanmax(tmp[:])
                dis_min[k,year-syear] = np.nanmin(tmp[:])
                dis_q10[k,year-syear] = baseflow( tmp[:], 10)
    #print (ix1,iy1, np.mean(dis,axis=1))
    return dis, dis_max, dis_min, dis_q10




def read_var_multi_netcdf(ix1, iy1, ix2, iy2, ndays, f, var):
    return_dis = np.zeros( (len(ix1), ndays), 'f')
    return_dis[:] = -999
    print (f)
    o = Dataset( f, 'r')
    v = o.variables[var]
    nlat = len(o.dimensions['lat'])
    nlon = len(o.dimensions['lon'])
    # Adding: set domain boundry limits
    flag = 0
    for i in range(len(ix1)):
        if (ix1[i]>=0 and iy1[i]>=0 and ix1[i]<nlon and iy1[i] <nlat):
            if (ix2[i]>=0 and iy2[i]>=0 and ix2[i]<nlon and iy2[i]<nlat):
                flag = 1
                if var == 'outflw':
                    return_dis[i,:] = v[:,iy1[i],ix1[i]] + v[:,iy2[i],ix2[i]]
                elif var == 'sfcelv':
                    return_dis[i,:] = (v[:,iy1[i],ix1[i]] + v[:,iy2[i],ix2[i]] )/2.
            else:
                return_dis[i,:] = v[:,iy1[i],ix1[i]]
                flag = 2
    return_dis[return_dis > 1.e10] = -999
    return return_dis

def read_rivdph_multi(ix1, iy1, ix2, iy2, syear, eyear):
    dis = np.zeros( (len(ix1), nbdays), 'f')
    for year in range(syear, eyear+1):
        print ('rivdph', year)
        s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
        e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
        
        use_sfcelv = 1
        if os.path.exists( runoff_folder + '/sfcelv' + str(year) + '.bin'):
            f = runoff_folder + '/sfcelv'+str(year)+'.bin'
            tmp = read_dph_multi( ix1, iy1, ix2, iy2, e_days-s_days, f, len(lon_global), len(lat_global))
        elif os.path.exists( runoff_folder + '/o_sfcelv' + str(year) + '.nc'):
            # read netcdf file 
            f = runoff_folder + '/o_sfcelv'+str(year)+'.nc'
            tmp = read_var_multi_netcdf(ix1, iy1, ix2, iy2, e_days-s_days, f, 'sfcelv')
        else:
            use_sfcelv = 0
            if os.path.exists( runoff_folder + '/rivdph' + str(year) + '.bin'):
                f = runoff_folder + '/rivdph'+str(year)+'.bin'
                tmp = read_dph_multi( ix1, iy1, ix2, iy2, e_days-s_days, f, len(lon_global), len(lat_global))
            elif os.path.exists( runoff_folder + '/o_rivdph' + str(year) + '.nc'):
                # read netcdf file 
                f = runoff_folder + '/o_rivdph'+str(year)+'.nc'
                tmp = read_var_multi_netcdf(ix1, iy1, ix2, iy2, e_days-s_days, f, 'rivdph')

        f = mapfolder + '/elevtn.bin'
        elevtn = read_discharge_multi( ix1, iy1, ix2, iy2, 1, f, len(lon_global), len(lat_global))
        f = mapfolder + '/rivhgt.bin'
        rivhgt = read_discharge_multi( ix1, iy1, ix2, iy2, 1, f, len(lon_global), len(lat_global))

        if use_sfcelv :
            dis[:,s_days:e_days] = tmp
        else:
            dis[:,s_days:e_days] = tmp + elevtn - rivhgt

        #print tmp[0,:]

    return dis, elevtn 

# read dicharge from CMF outputs 
# single gauge
def read_dis(ix1, iy1, ix2, iy2, syear, eyear):
    dis = np.zeros( nbdays, 'f')
    dis_max = np.zeros( nbyears, 'f')
    dis_min = np.zeros( nbyears, 'f')
    dis_q10 = np.zeros( nbyears, 'f')

    for year in range(syear, eyear+1):
        s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
        e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
        
        f = runoff_folder + '/outflw'+str(year)+'.bin'

        tmp = read_discharge( ix1, iy1, ix2, iy2, e_days-s_days, f, len(lon_global), len(lat_global)) 

        dis[s_days:e_days] = tmp
        dis_max[year-syear] = np.nanmax(tmp)
        dis_min[year-syear] = np.nanmin(tmp)
        dis_q10[year-syear] = baseflow(tmp, 10)

    return dis, dis_max, dis_min


if 'GloFAS' in runoff_folder:
    print ('GloFAS input')
else:
    # read information of map folder from "runoff_folder/input_cmf.nam"
    mapfolder = sub_gloabl_params.read_map_dir(runoff_folder+'/input_cmf.nam')
    csize, west, east, south, north = sub_gloabl_params.read_map_params(mapfolder+'/params.txt')
    # Change global domain to regional domain, using west, east, south, north
    lat_global = np.arange( north - csize / 2., south, -csize)
    lon_global = np.arange( west + csize / 2., east, csize) 
    print (mapfolder, csize, west, east, north, south)


# =============================
# Read the GRDC daily data(only selected gauges)
name = []
river = []
country = []
grdc_styear = pm.startyear()

if var == 'dis':
    o = Dataset(pm.grdc_selected_file(), 'r')
    lat = o.variables['lat'][:]
    lon = o.variables['lon'][:]
    area = o.variables['area'][:]
    number = o.variables['number'][:]
    hydrographs = o.variables['hydrographs'][:]
    hydrographs[hydrographs>1.e10] = np.nan
    for i in range(len(lat)):
        name.append((b"".join(o.variables['name'][i,:])).rstrip()) # Python version >= 3.0
        river.append((b"".join(o.variables['river'][i,:])).rstrip())
        country.append((b"".join(o.variables['country'][i,:])).rstrip())

    c_history=getattr(o, 'history')
    c_threshold=getattr(o, 'threshold')
        
    o.close()

elif var == 'wse':
    o = Dataset(pm.hydroweb_selected_file(), 'r')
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

if var == 'dis':
    if "GloFAS" in runoff_folder:
        csize = 0.25
        west=-180; east = 180; south=-60; north=90
    if csize == 0.25:
        data = np.loadtxt('../inp/GRDC_alloc_15min.txt', skiprows=1)
    elif csize == 0.1:
        data = np.loadtxt('../inp/GRDC_alloc_06min.txt', skiprows=1)
    #number_cmf = map(int, data[:,0]) 
    number_cmf = list(map(int, data[:,0]))  # Python version >= 3.0

    lat_cmf = data[:,1]
    lon_cmf = data[:,2]
    # err
    area_grdc = data[:,4]
    area_cmf = data[:,5]
    diff = data[:,6]

    ups_num=list(map(int, data[:,7]))  # Python version >= 3.0
    ix1 = np.array(list(map(int, data[:,8]-1)))-int((west+180)/csize) # modified according to map params
    iy1 = np.array(list(map(int, data[:,9]-1)))-int((90-north)/csize)
    ix2 = np.array(list(map(int, data[:,10]-1)))-int((west+180)/csize)
    iy2 = np.array(list(map(int, data[:,11]-1)))-int((90-north)/csize)

    area1 = data[:,12]
    area2 = data[:,13]


    # check how many gauges in the domain
    NN = 0 
    for i in range(len(lat)):
        if (lat[i] > south and lat[i] < north and lon[i]> west and lon[i] < east):
            NN+=1
    print ('In totoal there are ', NN, ' gauges in the domain')


# =============================
# define the variables that will be writen to files
coll_area_grdc = []
coll_area_cmf = []

coll_lat = []
coll_lon = []
coll_number = []
coll_name = []
coll_river = []
coll_country = []

if var == 'wse':
    coll_ele_diff = []

nbdays = int( (datetime.date(eyear + 1, 1,1) - datetime.date(syear, 1, 1)). days)
nbyears = eyear - syear + 1

coll_dis = np.zeros( (nbdays, len(lat), 2), 'f')
coll_dis_max = np.zeros( ( nbyears, len(lat), 2), 'f')
coll_dis_min = np.zeros( ( nbyears, len(lat), 2), 'f')
coll_dis_q10 = np.zeros( ( nbyears, len(lat), 2), 'f')


IX1=[];IY1=[];IX2=[];IY2=[]

# =============================
# loop from the first gauges to check if it exists in grdc definitions
# if exists, read the CMF outflw
count = 0 
for i in range(len(lat)):
#for i in range(50):
    #print (i, " of ", len(lat))
    if var == 'dis':            # only GRDC gauges which are allocated will remain
        num = number[i]
        try :  # check if river gauges have been processed in allocation. 
            a = np.where( number_cmf == number[i])[0][0]
            found = 1
        except:
            found = 0
            print (i, number[i])
    else:                       # all virtual stations will remain
        found = 1

    if found == 1:
        coll_area_grdc.append(area[i])
        if var == 'dis':
            coll_area_cmf.append(area_cmf[a])
        coll_lat.append(lat[i])
        coll_lon.append(lon[i])
        coll_number.append(number[i])
        coll_name.append(name[i])
        coll_river.append(river[i])
        coll_country.append(country[i])
        if var == 'wse':
            coll_ele_diff.append(ele_diff[i])

        for year in range(syear, eyear+1):
            s_days = int( (datetime.date(year , 1,1) - datetime.date(syear, 1, 1)). days)
            e_days = int( (datetime.date(year+1, 1, 1) - datetime.date(syear, 1, 1)). days)
            s_days_grdc = int( (datetime.date(year , 1,1) - datetime.date(grdc_styear, 1, 1)). days)
            e_days_grdc = int( (datetime.date(year+1, 1, 1) - datetime.date(grdc_styear, 1, 1)). days)

            #print s_days_grdc, e_days_grdc

            if var =='dis':
                coll_dis[s_days:e_days, count, 0] = hydrographs[s_days_grdc:e_days_grdc,i]
                coll_dis_max[year-syear,count,0] = np.nanmax( hydrographs[s_days_grdc:e_days_grdc,i] )
                coll_dis_min[year-syear,count,0] = np.nanmin( hydrographs[s_days_grdc:e_days_grdc,i] )
                coll_dis_q10[year-syear,count,0] = baseflow( hydrographs[s_days_grdc:e_days_grdc,i], 10 )
            elif var == 'wse':
                coll_dis[s_days:e_days, count, 0] = sfcelv_hydroweb[s_days_grdc:e_days_grdc,i]

        #tmp = hydrographs[:,i]
        #tmp[tmp>1.e10] = np.nan

        if var == 'dis':
            IX1.append(ix1[a])
            IY1.append(iy1[a])
            IX2.append(ix2[a])
            IY2.append(iy2[a])
        else:  
            IX1.append(x_coord[i])
            IY1.append(y_coord[i])
            IX2.append(-9999)  # Not two divers
            IY2.append(-9999)

        count += 1

if var == 'dis':

    if "GloFAS" in runoff_folder:
        # Read GloFAS from 
        # /work/a06/x.zhou/data/GloFAS/his_lisflood/yearly/glofas_yyyy.nc
        print ('Reading GloFAS dataset')
        dis_cmf, dis_cmf_max, dis_cmf_min, dis_cmf_q10 = read_dis_multi_glofas(coll_lat, coll_lon, syear, eyear) #, number[i], lat[i], lon[i], np.nanmean(tmp)) 
        coll_dis[:,:count,1] = dis_cmf.T
        coll_dis_max[:,:count,1] = dis_cmf_max.T
        coll_dis_min[:,:count,1] = dis_cmf_min.T
        coll_dis_q10[:,:count,1] = dis_cmf_q10.T


    else:
        dis_cmf, dis_cmf_max, dis_cmf_min, dis_cmf_q10 = read_dis_multi(IX1, IY1, IX2, IY2, syear, eyear) #, number[i], lat[i], lon[i], np.nanmean(tmp)) 

        coll_dis[:,:count,1] = dis_cmf.T
        coll_dis_max[:,:count,1] = dis_cmf_max.T
        coll_dis_min[:,:count,1] = dis_cmf_min.T
        coll_dis_q10[:,:count,1] = dis_cmf_q10.T

        sfcelv_cmf, Elevtn = read_rivdph_multi(IX1, IY1, IX2, IY2, syear, eyear) #, number[i], lat[i], lon[i], np.nanmean(tmp)) 
        sfcelv_cmf = sfcelv_cmf.T
# var = 'wse'
else:  
    sfcelv_cmf, Elevtn = read_rivdph_multi(IX1, IY1, IX2, IY2, syear, eyear)#, number[i], lat[i], lon[i], np.nanmean(tmp)) 
    coll_dis[:,:count,1] = sfcelv_cmf.T

    dis_cmf, dis_cmf_max, dis_cmf_min, dis_cmf_q10 = read_dis_multi(IX1, IY1, IX2, IY2, syear, eyear)#, number[i], lat[i], lon[i], np.nanmean(tmp)) 
    dis_cmf = dis_cmf.T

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

if not 'GloFAS' in runoff_folder:
    v=o.createVariable('elevtn', 'f', ('stations'))
    v.longname='elevation of the unit catchment'
    v[:] = Elevtn[:]

if var == 'wse':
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

v=o.createVariable('number', 'i', ('stations'))
v.longname='GRDC ID'
v[:] = coll_number[:]

if var == 'dis':
    v=o.createVariable('area_grdc', 'f', ('stations'))
    v.longname='upstream area of GRDC'
    v.unit='km2'
    v[:] = coll_area_grdc[:]

    v=o.createVariable('area_cmf', 'f', ('stations'))
    v.longname='upstream area of CMF'
    v.unit='km2'
    v[:] = coll_area_cmf[:]

    v=o.createVariable('hydrographs_grdc', 'f', ('nbdays', 'stations'))
    v.longname='hydrographs at the GRDC points'
    for i in range(count):
        v[:,i] = coll_dis[:,i,0]

    v=o.createVariable('hydrographs_cmf', 'f', ('nbdays', 'stations'))
    v.longname='hydrographs at the CMF estimation'
    for i in range(count):
        v[:,i] = coll_dis[:,i,1]

    v=o.createVariable('hydrographs_grdc_max', 'f', ('nbyears', 'stations'))
    v.longname='Annual maximum hydrographs at the GRDC points'
    for i in range(count):
        v[:,i] = coll_dis_max[:,i,0]

    v=o.createVariable('hydrographs_cmf_max', 'f', ('nbyears', 'stations'))
    v.longname='Annual maximum hydrographs at the CMF estimation'
    for i in range(count):
        v[:,i] = coll_dis_max[:,i,1]

    v=o.createVariable('hydrographs_grdc_min', 'f', ('nbyears', 'stations'))
    v.longname='Annual minimum hydrographs at the GRDC points'
    for i in range(count):
        v[:,i] = coll_dis_min[:,i,0]

    v=o.createVariable('hydrographs_cmf_min', 'f', ('nbyears', 'stations'))
    v.longname='Annual minimum hydrographs at the CMF estimation'
    for i in range(count):
        v[:,i] = coll_dis_min[:,i,1]

    v=o.createVariable('hydrographs_grdc_q10', 'f', ('nbyears', 'stations'))
    v.longname='baseflow Q10 at the GRDC points'
    for i in range(count):
        v[:,i] = coll_dis_q10[:,i,0]

    v=o.createVariable('hydrographs_cmf_q10', 'f', ('nbyears', 'stations'))
    v.longname='baseflow q10 at the CMF estimation'
    for i in range(count):
        v[:,i] = coll_dis_q10[:,i,1]


    if not 'GloFAS' in runoff_folder:
        v=o.createVariable('sfcelv_cmf', 'f', ('nbdays', 'stations'))
        v.longname='water surface level at the CMF estimation'
        for i in range(count):
            v[:,i] = sfcelv_cmf[:,i]

else:
    v=o.createVariable('area_vs', 'f', ('stations'))
    v.longname='upstream area of GRDC'
    v.unit='km2'
    v[:] = coll_area_grdc[:]

    v=o.createVariable('sfcelv_vs', 'f', ('nbdays', 'stations'))
    v.longname='WSE at the VS points'
    for i in range(count):
        v[:,i] = coll_dis[:,i,0]

    v=o.createVariable('sfcelv_cmf', 'f', ('nbdays', 'stations'))
    v.longname='WSE at the CMF estimation'
    for i in range(count):
        v[:,i] = coll_dis[:,i,1]

    v=o.createVariable('outflw_cmf', 'f', ('nbdays', 'stations'))
    v.longname='River discharge at the CMF estimation'
    for i in range(count):
        v[:,i] = dis_cmf[:,i]

o.close()

sys.exit()

# =================================================================================
# Dealing with basins
# Write the outlet (no matter there is a river gauge) & 
# the most largest river gauge (with simulations and observations) 
# If there is no river gauge here, record the outlet. 
f = mapfolder + 'basin.bin'
basin = np.fromfile(f,'int32').reshape(len(lat_global), len(lon_global))
f = mapfolder + 'uparea.bin'
uparea = np.fromfile(f,'float32').reshape(len(lat_global), len(lon_global))
#
MaxBasin = 100
BASIN_IX1 = np.zeros(MaxBasin, 'i')
BASIN_IY1 = np.zeros(MaxBasin, 'i')
BASIN_IX2 = np.zeros(MaxBasin, 'i')
BASIN_IY2 = np.zeros(MaxBasin, 'i')
BASIN_UPAREA = np.zeros(MaxBasin, 'f')
BASIN_IX_OUTLET = np.zeros(MaxBasin, 'i')
BASIN_IY_OUTLET = np.zeros(MaxBasin, 'i')
BASIN_UPAREA_OUTLET = np.zeros(MaxBasin, 'f')


coll_area_grdc_basin = np.zeros(MaxBasin, 'f')
coll_area_cmf_basin = np.zeros(MaxBasin, 'f')
coll_lat_basin = np.zeros(MaxBasin, 'f')
coll_lon_basin = np.zeros(MaxBasin, 'f')
coll_number_basin = np.zeros(MaxBasin, 'i')
coll_name_basin = []
coll_river_basin = []
coll_country_basin = []
coll_dis_basin = np.zeros( (nbdays, MaxBasin, 2), 'f')

for i in range(len(IX1)):
    if IX1[i]>0 and IY1[i]>0:
        ibasin = basin[IY1[i],IX1[i]]
        ibasin_uparea = uparea[IY1[i],IX1[i]] / 1e6
        if ibasin < MaxBasin and ibasin_uparea > BASIN_UPAREA[ibasin]:
            BASIN_IX1[ibasin] = IX1[i]
            BASIN_IY1[ibasin] = IY1[i]
            BASIN_IX2[ibasin] = IX2[i]
            BASIN_IY2[ibasin] = IY2[i]
            BASIN_UPAREA[ibasin] = ibasin_uparea

            coll_area_grdc_basin[ibasin] = coll_area_grdc[i]
            coll_area_cmf_basin[ibasin]=coll_area_cmf[i]
            coll_lat_basin[ibasin]=coll_lat[i]
            coll_lon_basin[ibasin]=coll_lon[i]
            coll_number_basin[ibasin]=coll_number[i]
            #coll_name_basin[ibasin]=coll_name[i]
            #coll_river_basin[ibasin]=coll_river[i]
            #coll_country_basin[ibasin]=coll_country[i]
            coll_dis_basin[:,ibasin,0] = coll_dis[:,i,0] 

dis_cmf, dis_cmf_max, dis_cmf_min, dis_cmf_q10 = read_dis_multi(BASIN_IX1, BASIN_IY1, BASIN_IX2, BASIN_IY2, syear, eyear)
coll_dis_basin[:,:count,1] = dis_cmf.T


uparea_tmp = np.copy(uparea)          
for ibasin in range(1,MaxBasin):
    uparea_tmp[:] = 0
    uparea_tmp[basin==ibasin] = 1
    uparea_tmp = uparea_tmp * uparea
    ty1,tx1 = np.where(uparea_tmp == np.max(uparea_tmp))
    BASIN_UPAREA_OUTLET[ibasin] = np.max(uparea[basin==ibasin])/1e6
    BASIN_IX_OUTLET[ibasin] = tx1
    BASIN_IY_OUTLET[ibasin] = ty1



for ibasin in range(MaxBasin):
    print (ibasin, BASIN_IX1[ibasin], BASIN_IY1[ibasin], BASIN_UPAREA[ibasin], BASIN_IX_OUTLET[ibasin], BASIN_IY_OUTLET[ibasin], BASIN_UPAREA_OUTLET[ibasin])

tmp = np.zeros(MaxBasin, 'i')
tmp[:] = -999
dis_cmf, dis_cmf_max, dis_cmf_min, dis_cmf_q10 = read_dis_multi(BASIN_IX_OUTLET, BASIN_IY_OUTLET, tmp, tmp, syear, eyear)


#

o = Dataset( dis_out_basin_file, 'w')
o.history=c_history
o.threshold=c_threshold

o.createDimension('lat', len(coll_lat_basin))
o.createDimension('lon', len(coll_lon_basin))
o.createDimension('stations', len(coll_lat_basin))
o.createDimension('nbdays', nbdays)
o.createDimension('nbyears', nbyears)
strlen=60
o.createDimension('str', strlen)

v=o.createVariable('lat', 'f', ('lat'))
v.longname='latitude'
v[:] = coll_lat_basin[:]

v=o.createVariable('lon', 'f', ('lon'))
v.longname='longitude'
v[:] = coll_lon_basin[:]

'''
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
'''

v=o.createVariable('area_grdc', 'f', ('stations'))
v.longname='upstream area of GRDC'
v.unit='km2'
v[:] = coll_area_grdc_basin[:]

v=o.createVariable('area_cmf', 'f', ('stations'))
v.longname='upstream area of CMF'
v.unit='km2'
v[:] = coll_area_cmf_basin[:]

v=o.createVariable('area_cmf_outlet', 'f', ('stations'))
v.longname='upstream area of CMF at the outlet'
v.unit='km2'
v[:] = BASIN_UPAREA_OUTLET[:]

v=o.createVariable('number', 'i', ('stations'))
v.longname='GRDC ID'
v[:] = coll_number_basin[:]

v=o.createVariable('hydrographs_grdc', 'f', ('nbdays', 'stations'))
v.longname='hydrographs at the GRDC points'
for i in range(MaxBasin):
    v[:,i] = coll_dis_basin[:,i,0]

v=o.createVariable('hydrographs_cmf', 'f', ('nbdays', 'stations'))
v.longname='hydrographs at the CMF estimation'
for i in range(MaxBasin):
    v[:,i] = coll_dis_basin[:,i,1]

v=o.createVariable('hydrographs_cmf_outlet', 'f', ('nbdays', 'stations'))
v.longname='hydrographs at the CMF estimation at river outlet'
for i in range(MaxBasin):
    v[:,i] = dis_cmf.T[:,i]

o.close()
