#!/usr/bin/env python
# coding=utf-8
import os, sys
import params as pm
import string

sys.path.append('./../src/')
sys.path.append('./../src/modules/')

###################
# 
# main program
#
###################

def main_act_driver(flags):
    func_flag = flags[0]
    var_flags = flags[1:]

    # Checking for flag naming convention 
    # ['outflw'='dis';'sfcelv'='wse';'fldare'='wsa']

    i=0
    for var_flag in var_flags:
        if var_flag == 'outflw':
            var_flags[i] = 'dis'
        elif var_flag == 'sfcelv':
            var_flags[i] = 'wse'
        elif var_flag == 'fldare':
            var_flags[i] = 'wsa'
        i+=1

    # dis or outflw
    # wse or sfcelv
    # wsa or fldare

    # S00 - Default (All options or Override using main_act())
    if func_flag == 'default':
        if  len(var_flags) == 0:
            print(func_flag)
            main_act('initial')
            #main_act('visual_pre')
            
            main_act('reformat_dis')
            main_act('statis_dis')
            main_act('summary_dis')
            main_act('visual_dis')

            main_act('reformat_wse')
            main_act('statis_wse')
            main_act('summary_wse')
            main_act('visual_wse')

            main_act('reformat_wsa')
            main_act('statis_wsa')
            main_act('summary_wsa')
            main_act('visual_wsa')

        if 'dis' in var_flags:
            print(func_flag,'dis')
            main_act('initial')
            #main_act('reformat_dis')
            #main_act('statis_dis')
            main_act('summary_dis')
            main_act('visual_dis')
        if 'wse' in var_flags:
            print(func_flag,'wse')
            main_act('initial')
            main_act('reformat_wse')
            main_act('statis_wse')
            main_act('summary_wse')
            main_act('visual_wse')
        if 'wsa' in var_flags:
            print(func_flag,'wsa')
            main_act('initial')
            main_act('reformat_wsa')
            main_act('statis_wsa')
            main_act('summary_wsa')
            main_act('visual_wsa')

    # S01 - Initialize
    elif func_flag == 'initial':
        print(func_flag)
        main_act('initial')

    # S02 - Visual Pre
    elif func_flag == 'visual_pre':
        print(func_flag)
        main_act('visual_pre')

    # S03 - Reformat
    elif func_flag == 'reformat':
        if 'dis' in var_flags:
            print(func_flag,'dis')
            main_act('reformat_dis')
        if 'wse' in var_flags:
            print(func_flag,'wse')
            main_act('reformat_wse')
        if 'wsa' in var_flags:
            print(func_flag,'wsa')
            main_act('reformat_wsa')

    # S04 - Statis
    elif func_flag == 'statis':
        if 'dis' in var_flags:
            print(func_flag,'dis')
            main_act('statis_dis')
        if 'wse' in var_flags:
            print(func_flag,'wse')
            main_act('statis_wse')
        if 'wsa' in var_flags:
            print(func_flag,'wsa')
            main_act('statis_wsa')

    # S05 - Visualize
    elif func_flag == 'visual':
        if 'dis' in var_flags:
            print(func_flag,'dis')
            main_act('visual_dis')
        if 'wse' in var_flags:
            print(func_flag,'wse')
            main_act('visual_wse')
        if 'wsa' in var_flags:
            print(func_flag,'wsa')
            main_act('visual_wsa')

    # S06 - Summary
    elif func_flag == 'summary':
        if 'dis' in var_flags:
            print(func_flag,'dis')
            main_act('summary_dis')
        if 'wse' in var_flags:
            print(func_flag,'wse')
            main_act('summary_wse')
        if 'wsa' in var_flags:
            print(func_flag,'wsa')     
            main_act('summary_wsa')   

    else:
        print('No valid flag identified. Check flag.')


def main_act(flag):
    print (pm.version())

    if flag == 'initial':
        initial()

    # ------------------------------------------
    # Visualize the comparison between basic variables.
    
    elif flag == 'visual_pre':
        visual_pre()

    # discharge
    # reformat the benchmarking results and the test results for comparisons.
    elif flag == 'reformat_dis':
        reformat_dis()

    elif flag == 'statis_dis':
        statis_dis()

    # visulize the analysis
    elif flag == 'visual_dis':
        visual_dis()

    # ----------------------------------------
    # water surface elevation
    elif flag == 'reformat_wse':
        reformat_wse()

    elif flag == 'statis_wse':
        statis_wse()

    elif flag == 'visual_wse':
        visual_wse()
    # ----------------------------------------
    # water surface area (wsa) - MODIS
    #elif flag == 'statis_wsa':
    #    statis_wsa()

    # Visulize the analysis
    #elif flag == 'visual_wsa':
    #    #visual_wsa()
    #    visual_wsa_giems()
    
    # ----------------------------------------
    # water surface area (wsa) - GIEMS
    elif flag == 'reformat_wsa':
        reformat_wsa()

    # water surface area (wsa) - GIEMS
    elif flag == 'statis_wsa':
        statis_wsa()

    # Visulize the analysis
    elif flag == 'visual_wsa_giems':
        visual_wsa_giems()

    # ----------------------------------------
    # The above are only for a single pair of benchmarking and testing model
    # while later is for overall evaluation among all models. 
    elif flag == 'summary_dis':
        summary('dis')
    elif flag == 'summary_wse':
        summary('wse')
    elif flag == 'summary_wsa':
        summary('wsa')

    else:
        print('No valid flag identified. Check flag.')

###################
def initial():
    # program for initialization
    # create the folders
    print ("Start Initialization")
    print ( "Experiment name:" , pm.exptag())
    os.system("mkdir -p " + pm.outfolder() + pm.exptag())
    os.system("mkdir -p " + pm.outfolder() + pm.exptag()+"/temp_out")   # intermediate results (reformat sim and obs)
    #os.system("mkdir -p " + pm.outfolder() + pm.exptag()+"/stat_out")   # Final statistical results 
    os.system("mkdir -p " + pm.outfolder() + pm.exptag()+"/figures")
    print ("Finished Initialization")

def visual_pre():
    os.system("python ./../src/sub_pre_visual.py")
    

# ========================================================================
def reformat_dis():
    print ("reformat simulations and observations at selection GRDC gauges")
    # Take 
    # A1. check if temporal result is prepared? 
    if os.path.exists(pm.grdc_selected_file()) == 0 or pm.force_update() == 1 :
        print ("A1. reformat Benchmarking CaMa-Flood river discharge")
        os.system("python ./../src/sub_dis_gauge_selection.py")
        print ("A1. reformat Benchmarking CaMa-Flood river discharge, Finished")
    
    # A2. Reformat the Benchmarking output, 
    # the default format of the CaMa-Flood outputs is .bin (Later probably extend to .nc files)

    # A. River discharge against GRDC
    # Prepare the climatology data set (mean river discharge)
    for model in pm.models():
        model_folder = pm.models_folder() + model
        csize = pm.csize()
        dis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'grdc_cmf_daily_dis_'+model+'.nc'
        dis_out_basin = pm.outfolder()+pm.exptag()+"/temp_out/" + 'grdc_cmf_daily_dis_basin_'+model+'.nc'

        if os.path.exists(dis_out) == 0 or pm.force_update() == 1:
            print ("A2. Discharge Reformating, Started")
            if model == 'Cli':
                os.system("python ./../src/sub_dis_reformat_clim.py "+ model_folder + ' '+ str(csize) + ' ' + dis_out + ' ' + dis_out_basin)
            else:
                #os.system("python ./../src/sub_dis_reformat.py "+ model_folder + ' '+ str(csize) + ' ' + dis_out + ' ' + dis_out_basin)
                #os.system("python ./../src/sub_dis_reformat_region.py "+ model_folder +  ' ' + dis_out + ' ' + dis_out_basin)
                os.system("python ./../src/sub_reformat_region.py "+ ' dis ' + model_folder +  ' ' + dis_out + ' ' + dis_out_basin)
            print ("A2. Discharge reformating, Finished")

def statis_dis():
    # A3. Calculate all the statistics between observations and simulations (including benchmarking & testing)
    print ("A3. Calculating discharge statistics, Started")
    for model in pm.models():
        dis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'grdc_cmf_daily_dis_'+model+'.nc'
        dis_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_dis_'+model+'.nc'
        dis_basin_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'grdc_cmf_daily_dis_basin_'+model+'.nc'
        dis_statis_basin_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_dis_basin_'+model+'.nc'

        if os.path.exists(dis_statis_out) ==0 or pm.force_update() == 1:
            os.system("python ./../src/sub_dis_statis.py " + dis_out + ' ' + dis_statis_out + ' ' + dis_basin_out + ' '+ dis_statis_basin_out)
    print ("A3. Calculating discharge statistics, Finished.")

def visual_dis():
    model_bm = pm.models()[0]
    model_ts = pm.models()[-1]
    bm_dis_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_dis_'+model_bm+'.nc'
    ts_dis_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_dis_'+model_ts+'.nc'
    # A4. Visualize the benchmarking 
    os.system("python ./../src/sub_dis_visual.py " + bm_dis_statis_out + ' '+ ts_dis_statis_out)

def summary(var_flag):
    os.system("python ./../src/sub_summary_region.py " + var_flag)
    #os.system("python ./../src/sub_summary_region.py " + "dis")
    #os.system("python ./../src/sub_summary.py " + "dis")
    #os.system("python ./../src/sub_summary.py " + "wsa")
    #os.system("python ./../src/sub_region_summary.py " + "dis")

# ========================================================================
# water surface area & MODIS
def reformat_wsa():
    for model in pm.models():
        model_folder = pm.models_folder() + model
        csize = pm.csize()
        dis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'wsa_cmf_monthly_'+model+'.nc'

        if os.path.exists(dis_out) == 0 or pm.force_update() == 1:
            print ("C1. fldare Reformating, Started")
            os.system("python ./../src/sub_wsa_reformat.py "+ model_folder +  ' ' + str(csize) + ' ' + dis_out )
            print ("C1. fldare reformating, Finished")

def statis_wsa():
    # A3. Calculate all the statistics between observations and simulations (including benchmarking & testing)
    print ("C2. Calculating WSA statistics, Started")
    for model in pm.models():
        wsa_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'wsa_cmf_monthly_'+model+'.nc'
        wsa_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_wsa_'+model+'.nc'
        if os.path.exists(wsa_statis_out) ==0 or pm.force_update() == 1:
            os.system("python ./../src/sub_wsa_giems_statis.py " + wsa_out + ' ' + wsa_statis_out )

    print ("C2. Calculating WSA statistics, Finished.")
 
def visual_wsa_giems():
    # A4. Visualize the benchmarking 
    #os.system("python ./../src/sub_wsa_visual.py " + pm.bm_wsa_statis_out() + ' ' + pm.ts_wsa_statis_out() + 'modis')
    return 

# water surface area & GIEMS
def statis_wsa_giems():
    for model in pm.models():
        model_folder = pm.models_folder() + model
        csize = pm.csize()
        wsa_giems_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_wsa_giems_'+model+'.nc'
        if os.path.exists(pm.bm_wsa_statis_out()) ==0 or pm.force_update() == 1 :
            os.system("python ./../src/sub_wsa_giems_statis.py "+ model_folder + ' '+ str(csize) + ' ' + wsa_giems_statis_out)
    
def visual_wsa_giems():
    # A4. Visualize the benchmarking 
    os.system("python ./../src/sub_wsa_visual.py " + pm.bm_wsa_giems_statis_out() + ' ' + pm.ts_wsa_giems_statis_out() + ' giems')

# ========================================================================
def reformat_wse():
    print ("reformat simulations and observations at selected Hydroweb gauges")
    # Take 
    # A1. check if temporal result is prepared? 
    if os.path.exists(pm.hydroweb_selected_file()) == 0 or pm.force_update() == 1:
        print ("A1. reformat Benchmarking CaMa-Flood WSE")
        os.system("python ./../src/sub_wse_gauge_selection.py")
    else:
        print ("A1. The virtual station have been selected and prepared")     


    # A2. Reformat the Benchmarking output, 
    # the default format of the CaMa-Flood outputs is .bin (Later probably extend to .nc files)

    # A. Water Surface Elevation against Hydroweb Virtual Station
    # Prepare the climatology data set (mean river discharge)
    for model in pm.models():
        model_folder = pm.models_folder() + model
        csize = pm.csize()
        wse_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'vs_cmf_daily_wse_'+model+'.nc'

        if os.path.exists(wse_out) ==0 or pm.force_update() == 1:
            print ("A2. The benchmarking results is being reformated")
            #os.system("python ./../src/sub_wse_reformat.py "+ model_folder + ' '+ str(csize) + ' ' + wse_out)
            os.system("python ./../src/sub_reformat_region.py "+ ' wse ' + model_folder +  ' ' + wse_out)
            print ("A2. The benchmarking results have been reformated")

def statis_wse():
    # A3. Calculate all the statistics between observations and simulations (including benchmarking & testing)
    print ("A3. Calculating statistics")
    for model in pm.models():
        wse_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'vs_cmf_daily_wse_'+model+'.nc'
        wse_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_wse_'+model+'.nc'
    
        if os.path.exists(wse_statis_out) ==0 or pm.force_update() == 1 :
            os.system("python ./../src/sub_wse_statis.py " + wse_out + ' ' + wse_statis_out)
    print ("A3. Statistics of the water surface elevation have been prepared.")

def visual_wse():
    # A4. Visualize the benchmarking 
    model_bm = pm.models()[0]
    model_ts = pm.models()[2]
    bm_wse_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'vs_cmf_daily_wse_'+model_bm+'.nc'
    bm_wse_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_wse_'+model_bm+'.nc'
    ts_wse_statis_out = pm.outfolder()+pm.exptag()+"/temp_out/" + 'statis_wse_'+model_ts+'.nc'
    os.system("python ./../src/sub_wse_visual.py "+ bm_wse_out + ' '+ bm_wse_statis_out + ' '+ ts_wse_statis_out)
