#!/usr/bin/env python
# coding=utf-8
import numpy as np
import string

###################
# 
# Parameters list
#
###################

def version():
    #return "Benchmarking test, modified 2021-06-16"
    return "Benchmarking test, modified 2023-07-28"
    #return "Check VIC_BC "

def exptag():
    tag = 'Runoffs_global_vic'
    #tag = 'Manuscript'
    #tag = 'rivhgt'
    #tag = 'testnc'
    return tag

def outfolder():
    return "./../out/"

def workingfolder():
    return ""

###################
def csize():
    return 0.25

def models_folder():
    if csize() == 0.1:
        return "./../models/6min/"
    if csize() == 0.25:
        return "./../models/15min/"

def models():
    # The name of all simulation to compare. 
    # If the model name is "Cli", it is the climateological runs (mean average)
    #return ['VIC_BC_15min_kinematic', 'VIC_BC_15min_NoFlp', 'VIC_BC_15min']
    #return ['e2o_ecmwf',  'VIC_BC']
    #return ['VIC_BC_15min']
    #return ['VIC_BC_15min_rivhgt100', 'VIC_BC_15min_rivhgt120', 'VIC_BC_15min_rivhgt80']
    #return ['e2o_ecmwf']
    #return ['VIC_BC_1.5YR', 'VIC_BC_MEAN']
    return ['VIC_BC_ORI', 'VIC_BC_1.5YR', 'VIC_BC_MEAN','VIC_BC_2YR_UP2']
    #return ['VIC_BC_ORI', 'VIC_BC_2YR_UP2', 'VIC_BC_2YR_UP3', 'VIC_BC_2YR_UP5', 'VIC_BC_2YR_UP10', 'VIC_BC_2YR_UP20']
    #return ['e2o_ecmwf', 'ERA5', 'VIC_BC']
    #return [ 'ERA5']
    #return ['VIC_BC_06min','test6-amz_06min', 'test6-amz_06min_nc']
    #return ['test6-amz_06min', 'test6-amz_06min_nc']
    #return ['test6-amz_06min_nc']
    #return ['Amazon_e2o_anu', 'VIC_BC_06min']
    #return ['ERA5_amz_06min','ERA5_amz_06min_tmp','ERA5_amz_06min_tmp1']

# Definition of CaMa-Flood 
# prepare the key information, and store it somewhere else (preparing)
def mapfloder():
    if csize() == 0.1:
        #return '/cluster/data6/x.zhou/CaMa_v396b/glb_06min/map/glb_06min/'
        return '/cluster/data6/x.zhou/CaMa_v400/VIC_BC/map/glb_06min/'
    if csize() == 0.25:
        return '/cluster/data6/x.zhou/CaMa_v400/VIC_BC/map/glb_15min/'


###################
# Overall analysis period (including discharge, WSE and WSA)
def startyear():
    #return 1980
    return 2001

def endyear():
    return 2014

###################
# if force_update() = 1. all have to restart
def force_update():
    return 1

# Select gauges from the entire database
# based on the area threshold and coveryear threshold
def GRDC_folder():
    return "/cluster/data6/x.zhou/data/discharge/GRDC_2019/"

def area_threshold():
    return 10000  # km2

def year_threshold():
    return 2 

# climatology discharge
#def cl_dis_out():
#    return exptag()+"/temp_out/" + 'cl_grdc_daily_dis.nc'

# if the area_threshold or year_threshold is changed
# please set force_update = 1


###################################################
def WSE_folder():
    return '/cluster/data6/x.zhou/data/Altimetry/'

# Observations of WSE is not continous. 
def wse_obsnum_threshold():
    return 60

def WSE_file():
    if csize() == 0.1:
        return WSE_folder()+'hydroweb_cmf_daily_wse_VIC_BC.nc'
    if csize() == 0.25:
        return WSE_folder()+'hydroweb_cmf_daily_wse_VIC_BC_glb_15min.nc'

###################################################

def WSA_file():
    return '/cluster/data6/x.zhou/data/WaterMask/GIEMS/GIEMS_2020/fldare_15min.nc'



###################################################
# output definition
# Discharge

def grdc_selected_file():
    return outfolder()+exptag()+"/temp_out/" + "GRDC_Daily_selected-"+exptag()+"-"+str(startyear())+"_"+str(endyear())+".nc"

# Water surface area & MODIS
def bm_wsa_statis_out():
    return outfolder()+exptag()+"/temp_out/" + 'bm_statis_wsa.nc'

def ts_wsa_statis_out():
    return outfolder()+exptag()+"/temp_out/" + 'ts_statis_wsa.nc'

# Water surface elevation
def hydroweb_selected_file():
    return outfolder()+exptag()+"/temp_out/" + "Hydroweb_Daily_selected-"+exptag()+"-"+str(startyear())+"_"+str(endyear())+".nc"
