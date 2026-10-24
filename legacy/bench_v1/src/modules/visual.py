#!/usr/bin/env python
# coding=utf-8
import params as pm
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import colors, cm
from mpl_toolkits.basemap import Basemap
from matplotlib import rcParams
from mpl_toolkits.axes_grid1 import make_axes_locatable
import newcolors as nc
import errlib
import seaborn as sns
import pandas as pd
from scipy import stats
import math

from matplotlib.backends.backend_pdf import PdfPages
from scipy.stats import percentileofscore
# set global variables for figures
A4w = 8.27 # Width of A4
rcParams['figure.figsize'] = A4w, A4w * 0.8
rcParams['axes.labelsize'] = 6
rcParams['xtick.labelsize'] = 5
rcParams['ytick.labelsize'] = 5
rcParams['savefig.dpi'] = 300


def get_percentile(data_bm, data_ts):
    return_back = np.zeros(len(data_bm),'f')
    for i in range(len(data_bm)):
        t = percentileofscore(data_bm, data_ts[i])
        return_back[i] = t
    
    return return_back - 50.0

def get_imi(data_bm, data_ts, best):
    return_back = np.zeros(len(data_bm),'f')
    for i in range(len(data_bm)):
        t = (data_ts[i] - data_bm[i])/(best - data_bm[i])
        return_back[i] = t
    
    return return_back 

def check_novalue(data):
    for i in range(len(data)):
        if np.isnan(data[i]) or np.isinf(data[i]):
            data[i] = np.nanmedian(data)
    return data

def visual_point_two_maps(stat_bm, stat_ts, f_pdf, slon =[], slat =[], debug=0):
    ## This is only for one pair of benchmarking and testing models. 
    metrics_name = errlib.metrics_name()
    print ("plot into file:", f_pdf)
    pdf = PdfPages(f_pdf)
    if debug:
        num_metrics = 1
    else:
        num_metrics = 14
    for i in range(num_metrics):
        tmp_bm = stat_bm[:,i]
        tmp_ts = stat_ts[:,i]
        s_min = -1
        s_max = 1

        #mb_note = "pc_max, pc_min, pc_amplitude, bias, pc_bias, rmse, rmse_nor, rv, correlation, NS, kge, corr_RM, NS_RM, kge_RM"
        title  = metrics_name[i]
        if title.find('pc')>=0 or title.find('nor')>=0 or title.find('rv')>=0:
            tmp_bm = np.exp(-abs(tmp_bm))  # (0,1]
            tmp_ts = np.exp(-abs(tmp_ts))
            s_min = 0
            s_max = 1
        if title == 'correlation':
            title = 'corr'


        fig=plt.figure(figsize=[A4w,A4w*0.6])
        fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.1)
        for j in range(5):
            if j == 0:
                Add = "(BM)"
                tmp = tmp_bm
            if j == 1:
                Add = "(Test)"
                tmp = tmp_ts
            if j == 2:
                Add = "(Diff)"
                tmp = tmp_ts - tmp_bm
            if j == 3:
                Add = '(IMI)'
                tmp = (tmp_ts - tmp_bm) / (1 - tmp_bm)
            if j == 4:
                Add = '(pctl)'
                tmp = (get_percentile(tmp_bm, tmp_ts) - get_percentile(tmp_bm, tmp_bm)) / 50.
                s_max = 0.5
                s_min = -0.5

            
            ax = plt.subplot(3,2,j+1)
            plt.title(title+Add,fontsize=8)

            west = -180
            east = 180
            south = -90
            north = 90

            m = Basemap(llcrnrlon=west, llcrnrlat=south, urcrnrlon=east, urcrnrlat=north, resolution='i', projection='cyl')
            #m.drawcoastlines(color='lightgrey',linewidth=0.2)
            m.fillcontinents(color='lightgrey')
            span = 30
            #m.drawparallels(np.arange(-90, north+0.01, span), labels=[1,0,0,0], linewidth=0) # draw latitudes
            #m.drawmeridians(np.arange(-180, east+0.01, span*2), labels=[0,0,0,1], linewidth=0) # draw longitudes

            #im1=m.scatter(slon, slat, s=3, c=tmp_bm, cmap='RdBu',zorder=2, vmax=s_max, vmin=s_min)
            
            if j <4 :
                norm_bins = np.arange(-1,1.001,1/5.)
            else:
                norm_bins = np.arange(-0.5,0.501,1/10.)
            norm = matplotlib.colors.BoundaryNorm(norm_bins,len(norm_bins),clip=True)

            s_max = 1; s_min = -1
            #im1=m.scatter(slon, slat, s=4, c=tmp, cmap=nc.t10(), norm=norm,zorder=2, vmax=s_max, vmin=s_min, linewidth=0.1, edgecolor='white')
            im1=m.scatter(slon, slat, s=4, c=tmp, cmap=nc.t10(), norm=norm,zorder=2, linewidth=0.1, edgecolor='white') # Moiz
            divider = make_axes_locatable(ax)
            cax = divider.append_axes("right", size="2%", pad=0.15)

            ex = None
            if np.nanmax(tmp) > s_max and np.nanmin(tmp) > s_min:
                ex = 'max'
            if np.nanmax(tmp) < s_max and np.nanmin(tmp) < s_min:
                ex = 'min'
            if np.nanmax(tmp) > s_max and np.nanmin(tmp) < s_min:
                ex = 'both'

            if ex == None:
                cbar=plt.colorbar(im1, cax=cax)
            else:
                cbar=plt.colorbar(im1, cax=cax, extend=ex)

            cbar.ax.tick_params(labelsize=8)

        plt.tight_layout()
        pdf.savefig()
        plt.close()
    
    pdf.close()

        
def visual_point_two_scatters(stat_bm, stat_ts, f_pdf, slon =[], slat =[],debug=0):
    ## This is only for one pair of benchmarking and testing models. 
    # PLOT: scatter plot for the relations among different metrics.
    metrics_name = errlib.metrics_name()

    pdf = PdfPages(f_pdf)

    if debug:
        num_metrics = 1
    else:
        num_metrics = 14

    for i in range(num_metrics):
        tmp_bm = stat_bm[:,i]
        tmp_ts = stat_ts[:,i]
        s_min = -1
        s_max = 1

        #mb_note = "pc_max, pc_min, pc_amplitude, bias, pc_bias, rmse, rmse_nor, rv, correlation, NS, kge, corr_RM, NS_RM, kge_RM"
        title  = metrics_name[i]
        if title.find('pc')>=0 or title.find('nor')>=0 or title.find('rv')>=0:
            tmp_bm = np.exp(-abs(tmp_bm))  # (0,1]
            tmp_ts = np.exp(-abs(tmp_ts))
            s_min = 0
            s_max = 1
        if title == 'correlation':
            title = 'corr' 

        d_M = tmp_ts - tmp_bm
        IMI_M = d_M / (1-tmp_bm)
        pctl_bm = get_percentile(tmp_bm, tmp_bm)
        pctl_ts = get_percentile(tmp_bm, tmp_ts)
        d_pctl = pctl_ts - pctl_bm

        fig=plt.figure(figsize=[A4w*1,A4w*0.4])
        fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.1)

        ax1 = plt.subplot(2,5,1)
        n, bins, patches_bm = plt.hist(tmp_bm, bins=50, range=(s_min, s_max),  color=nc.l1(), label='Benchmarking', alpha=0.3)
        n, bins, patches_ts = plt.hist(tmp_ts, bins=50, range=(s_min, s_max),  color=nc.l3(), label='Test', alpha=0.3)
        
        pp_d = np.nanmean(d_M)
        pp_imi = np.nanmean(IMI_M)
        pp_pctl = np.nanmean(d_pctl)

        pp_norm = np.nanmean(1 / (2-tmp_ts) - 1 / (2-tmp_bm))
        
        plt.title(title + ' (' + "%4.2f" %(pp_d) + ';' + "%4.2f" %(pp_imi) + ';' + "%4.2f" %(pp_pctl) +  ';' + "%4.2f" %(pp_norm) + ')',fontsize=8)
        # plt.xlabel('Statistics',fontsize=12)
        plt.ylabel('PDF')
        if i == 0: 
            plt.legend(loc=0, fontsize=6)

        for k in range(4):
            if k == 0:
                tmp1 = tmp_bm
                tmp2 = tmp_ts
                tmp = d_M
                subtitle = '(c: d_M)'
                xlabel = title + '_bm'
                ylabel = title + '_ts'
            if k == 1:
                tmp1 = tmp_bm
                tmp2 = tmp_ts
                tmp = IMI_M
                subtitle = '(c: IMI_M)'
                xlabel = title + '_bm'
                ylabel = title + '_ts'
            if k == 2:
                tmp1 = pctl_bm
                tmp2 = pctl_ts
                tmp = d_M 
                subtitle = '(c: d_M)'        
                xlabel = 'pctl_bm'
                ylabel = 'pctl_ts'       
            if k == 3:
                tmp1 = pctl_bm
                tmp2 = pctl_ts
                tmp = IMI_M
                subtitle = '(c: IMI_M)'        
                xlabel = 'pctl_bm'
                ylabel = 'pctl_ts'          

            ax2 = plt.subplot(2,5,2+k)
            norm_bins = np.arange(-1,1.001,1/5.)
            norm = matplotlib.colors.BoundaryNorm(norm_bins,len(norm_bins),clip=True)
            #plt.scatter(tmp1, tmp2, s=4, c=tmp, cmap=nc.t10(), norm=norm,zorder=2, vmax=s_max, vmin=s_min, linewidth=0.1, edgecolor='white')
            plt.scatter(tmp1, tmp2, s=4, c=tmp, cmap=nc.t10(), norm=norm,zorder=2, linewidth=0.1, edgecolor='white')
            if k < 2:
                ax2.set_xlim(max(-5,np.min(tmp_bm)),min(5,np.max(tmp_bm)))
                ax2.set_ylim(max(-5,np.min(tmp_ts)),min(5,np.max(tmp_ts)))
            else:
                ax2.set_xlim(-50,50)
                ax2.set_ylim(-50,50)
            plt.title(subtitle,fontsize=8)
            plt.xlabel(xlabel)
            plt.ylabel(ylabel)

        for k in range(4):
            if k == 0:
                tmp1 = d_M
                tmp2 = IMI_M
                tmp = d_pctl / 100
                subtitle = '(c: d_pctl)'
                xlabel = 'd_M'
                ylabel = 'IMI_M'  
            if k == 1:
                tmp1 = d_M
                tmp2 = IMI_M
                tmp = tmp_ts
                subtitle = '(c: M_ts)'
                xlabel = 'd_M'
                ylabel = 'IMI_M' 
            if k == 2:
                tmp1 = d_M
                tmp2 = d_pctl / 100
                tmp = tmp_ts
                subtitle = '(c: M_ts)'
                xlabel = 'd_M'
                ylabel = 'd_pctl'   
            if k == 3:
                tmp1 = IMI_M
                tmp2 = d_pctl / 100
                tmp = tmp_ts
                subtitle = '(c: M_ts)'
                xlabel = 'IMI_M'
                ylabel = 'd_pctl'      


            ax4 = plt.subplot(2,5,6+k)
            plt.scatter(tmp1, tmp2, s=4, c=tmp, cmap=nc.p10(), zorder=2, vmax=s_max, vmin=s_min, linewidth=0.1, edgecolor='white')    
            ax4.set_xlim(max(-5,np.min(tmp1)),min(5,np.max(tmp1)))
            ax4.set_ylim(max(-5,np.min(tmp2)),min(5,np.max(tmp2)))
            plt.title(subtitle,fontsize=6)
            plt.xlabel(xlabel)
            plt.ylabel(ylabel)
        
    
        plt.tight_layout()
        pdf.savefig()
        plt.close()
    pdf.close()



def visual_point_overall_map(models, metrics_name, stat, category, f_pdf, slon =[], slat =[]):
    ## PLOT: the comparision of multiple metrics among all testing models and benchmarking (the first model)
    ## the overall evaluation (comparions) among all models
    pdf = PdfPages(f_pdf)
    
    #index = [0,1,4,2,7,6,8,9,10,11,12,13]
    #metrics_name = np.array( ['pbias(max)', 'pbias(min)', 'pbias(ampli)', 'bias', 'pbias(mean)', \
    #'RMSE', 'RMSE_nor', 'pbias(std)', 'Corr' , 'NS', \
    #'kge', 'Corr_RM', 'NS_RM', 'kge_RM'])[index]
    for i in range(len(metrics_name)):
        print (i) 
        title = metrics_name[i]
        tmp_m0 = stat[:,0,i]
        tmp_m1 = stat[:,1,i]
        tmp_m2 = stat[:,2,i]
        
        fig=plt.figure(figsize=[A4w,A4w*0.6])
        fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.1)
        fig.suptitle(title,fontsize=8)
        for j in range(9):
            if j == 0:
                Add = models[0]
                tmp = tmp_m0
                vmin = -0.9
                vmax = 0.9
                interval = 0.2
            if j == 1:
                Add = models[1]
                tmp = tmp_m1
                vmin = -0.9
                vmax = 0.9
                interval = 0.2
            if j == 2:
                Add = models[2]
                tmp = tmp_m2
                vmin = -0.9
                vmax = 0.9
                interval = 0.2

            if category[i] == 1:
                tmp_m0 = np.abs(tmp_m0)
                tmp_m1 = np.abs(tmp_m1)
                tmp_m2 = np.abs(tmp_m2)

            if category[i] == 2:
                t00 = get_percentile(tmp_m0, tmp_m0)
                t10 = get_percentile(tmp_m0, tmp_m1)
                t20 = get_percentile(tmp_m0, tmp_m2)
                t11 = get_percentile(tmp_m1, tmp_m1)
                t21 = get_percentile(tmp_m1, tmp_m2)
                imi_10 = get_imi(np.abs(tmp_m0), np.abs(tmp_m1),1)
                imi_20 = get_imi(np.abs(tmp_m0), np.abs(tmp_m2),1)
            if category[i] == 1: 
                t00 = -get_percentile(tmp_m0, tmp_m0)
                t10 = -get_percentile(tmp_m0, tmp_m1)
                t20 = -get_percentile(tmp_m0, tmp_m2)
                t11 = -get_percentile(tmp_m1, tmp_m1)
                t21 = -get_percentile(tmp_m1, tmp_m2)
                imi_10 = get_imi(np.abs(tmp_m0), np.abs(tmp_m1),0)
                imi_20 = get_imi(np.abs(tmp_m0), np.abs(tmp_m2),0)



            if j == 3:
                #Add = "Diff (" + models[1] + '-' + models[0] + ')'
                Add = "Diff (m1 - m0)"
                tmp = tmp_m1 - tmp_m0
                vmin = -0.45
                vmax = 0.45
                interval = 0.1
            if j == 4:
                #Add = "Diff (" + models[2] + '-' + models[0] + ')'
                Add = "Diff in IMI (m1 - m0)"
                tmp = imi_10
                vmin = -0.45
                vmax = 0.45
                interval = 0.1
            if j == 5:
                #Add = "Diff (" + models[2] + '-' + models[1] + ')'
                Add = "D_pctl (m1 - m0)"
                tmp = t10 - t00 
                vmax = 18
                vmin = -18
                interval = 4


            if j == 6:
                #Add = "Diff (" + models[1] + '-' + models[0] + ')'
                Add = "Diff (m2 - m0)"
                tmp = tmp_m2 - tmp_m0
                vmin = -0.45
                vmax = 0.45
                interval = 0.1
            if j == 7:
                #Add = "Diff (" + models[2] + '-' + models[0] + ')'
                Add = "Diff in IMI (m2 - m0)"
                tmp = imi_20
                vmin = -0.45
                vmax = 0.45
                interval = 0.1
            if j == 8:
                #Add = "Diff (" + models[2] + '-' + models[1] + ')'
                Add = "D_pctl (m2 - m0)" 
                tmp = t20 - t00 
                vmax = 18
                vmin = -18
                interval = 4

            '''
            if j == 6:
                #Add = 'D_pctl (' + models[1] + '-' + models[0] + ')'
                Add = 'D_pctl (m1 - m0)'
                
                
            if j == 7:
                #Add = 'D_pctl (' + models[2] + '-' + models[0] + ')'
                Add = 'D_pctl (m2 - m0)'
                tmp = t20 - t00 
                s_max = 18
                s_min = -18
                interval = 4
            if j == 8:
                #Add = 'D_pctl (' + models[2] + '-' + models[1] + ')'
                Add = 'D_pctl (m2 - m1)'
                tmp = t21 - t11 
                s_max = 18
                s_min = -18
                interval = 4
            '''
            
            ax = plt.subplot(3,3,j+1)
            plt.title(Add,fontsize=8)

            west = -180
            east = 180
            south = -90
            north = 90

            m = Basemap(llcrnrlon=west, llcrnrlat=south, urcrnrlon=east, urcrnrlat=north, resolution='i', projection='cyl')
            #m.drawcoastlines(color='lightgrey',linewidth=0.2)
            m.fillcontinents(color='lightgrey')
            span = 30
            #m.drawparallels(np.arange(-90, north+0.01, span), labels=[1,0,0,0], linewidth=0) # draw latitudes
            #m.drawmeridians(np.arange(-180, east+0.01, span*2), labels=[0,0,0,1], linewidth=0) # draw longitudes

            #im1=m.scatter(slon, slat, s=3, c=tmp_bm, cmap='RdBu',zorder=2, vmax=s_max, vmin=s_min)
            
            norm_bins = np.arange(vmin, vmax * 1.01, interval)
            norm = matplotlib.colors.BoundaryNorm(norm_bins,len(norm_bins),clip=True)
            if j < 3:
                #im1=m.scatter(slon, slat, s=4, c=tmp, cmap=nc.p9(), norm=norm,zorder=2, vmax=vmax, vmin=vmin, linewidth=0.1, edgecolor='white')
                im1=m.scatter(slon, slat, s=4, c=tmp, cmap=nc.p9(), norm=norm,zorder=2, linewidth=0.1, edgecolor='white')
            else:
                #im1=m.scatter(slon, slat, s=4, c=tmp, cmap=nc.t9(), norm=norm,zorder=2, vmax=vmax, vmin=vmin, linewidth=0.1, edgecolor='white')
                im1=m.scatter(slon, slat, s=4, c=tmp, cmap=nc.t9(), norm=norm,zorder=2, linewidth=0.1, edgecolor='white')
        
            divider = make_axes_locatable(ax)
            cax = divider.append_axes("right", size="2%", pad=0.15)
            cbar=plt.colorbar(im1, cax=cax, extend='both')

        plt.tight_layout()
        pdf.savefig()
        plt.close()

    pdf.close()


def visual_point_overall_category(models, metrics_name, stat, metric_category, f_pdf, suparea =[], scontin=[]):
    ## PLOT: the comparision of multiple metrics among all testing models and benchmarking (the first model)
    pdf = PdfPages(f_pdf)
    
    #index = [0,1,4,2,7,6,8,9,10,11,12,13]
    #metrics_name = np.array( ['pbias(max)', 'pbias(min)', 'pbias(ampli)', 'bias', 'pbias(mean)', \
    #'RMSE', 'RMSE_nor', 'pbias(std)', 'Corr' , 'NS', \
    #'kge', 'Corr_RM', 'NS_RM', 'kge_RM'])[index]
    for i in range(len(metrics_name)):
        #print (category)
        title = metrics_name[i]
        tmp_m0 = stat[:,0,i]
        tmp_m1 = stat[:,1,i]
        tmp_m2 = stat[:,2,i]

        fig=plt.figure(figsize=(A4w*0.8,A4w*0.5),dpi=300)
        fig.subplots_adjust(left=0.1,right=0.75,top=0.90,bottom=0.1)
        fig.suptitle(title,fontsize=8)
        ax = fig.add_subplot(1,1,1)

        if metric_category[i] == 2:
            d10 = tmp_m1 - tmp_m0
            d20 = tmp_m2 - tmp_m0
            t00 = get_percentile(tmp_m0, tmp_m0)
            t10 = get_percentile(tmp_m0, tmp_m1)
            t20 = get_percentile(tmp_m0, tmp_m2)
            print (2, np.nanmean(tmp_m0), np.nanmean(tmp_m2), np.nanmean(t20))
            t11 = get_percentile(tmp_m1, tmp_m1)
            t21 = get_percentile(tmp_m1, tmp_m2)

            imi_10 = get_imi(np.abs(tmp_m0), np.abs(tmp_m1),1)
            imi_20 = get_imi(np.abs(tmp_m0), np.abs(tmp_m2),1)
        if metric_category[i] == 1: 
            #tmp_m0 = np.abs(tmp_m0)
            #tmp_m1 = np.abs(tmp_m1)
            #tmp_m2 = np.abs(tmp_m2)
            d10 = - (np.abs(tmp_m1) - np.abs(tmp_m0))
            d20 = - (np.abs(tmp_m2) - np.abs(tmp_m0))
            t00 = -get_percentile(np.abs(tmp_m0), np.abs(tmp_m0))
            t10 = -get_percentile(np.abs(tmp_m0), np.abs(tmp_m1))
            t20 = -get_percentile(np.abs(tmp_m0), np.abs(tmp_m2))
            print (1, np.nanmean(tmp_m0), np.nanmean(tmp_m2), np.nanmean(t20))
            t11 = -get_percentile(np.abs(tmp_m1), np.abs(tmp_m1))
            t21 = -get_percentile(np.abs(tmp_m1), np.abs(tmp_m2))
            imi_10 = get_imi(np.abs(tmp_m0), np.abs(tmp_m1),0)
            imi_20 = get_imi(np.abs(tmp_m0), np.abs(tmp_m2),0)
        #print(np.nanmean(t00), np.nanmean(t10), np.nanmean(t20), )
        for j in range(4):
            
            if j == 0:
                x = tmp_m0
                y1 = tmp_m2
                vmax = 3
                vmin = -3
                xlabel='M0 metric'
                ylabel='M2 metric'
            if j == 1:
                x = tmp_m0
                y1 = d20
                vmax = 3
                vmin = -3
                xlabel='M0 metric'
                ylabel='Delta1'
            
            if j == 2:
                vmax = 3
                vmin = -3
                x = tmp_m0
                y1 = imi_20
                #print (np.nanmean(x),np.nanmean(y1))
                xlabel='M0 metric'
                ylabel='Delta2'
            
            if j == 3:
                vmax = 50
                vmin = -50
                x = t00
                y1 = t20 
                #print (np.nanmean(x),np.nanmean(y1))
                xlabel='M0 Percentile'
                ylabel='Delta3'

            ax = plt.subplot(2,2,j+1)
            norm_bins = [0,1.e3,1.e4,1.e5,1.e6,1.e7]
            norm = matplotlib.colors.BoundaryNorm(norm_bins,len(norm_bins),clip=True)
            si = np.argsort(suparea)
            im=plt.scatter(x[si],y1[si],s=np.log10(suparea[si])**2/5,c=suparea[si],cmap=cm.Reds,linewidth=0.1, edgecolor='k')
            #plt.scatter(x[si],y2[si],marker='v',s=5,c=suparea[si],cmap=cm.Greys,linewidth=0.1, edgecolor='white')
            if j == 0 or j==2:
                vmin = max(vmin,np.min(y1),np.min(x))
                vmax = min(vmax,np.max(y1),np.max(x))
                ax.set_xlim(vmin,vmax)
                ax.set_ylim(vmin,vmax)
            else:
                xvmin = max(vmin,np.min(x))
                xvmax = min(vmax,np.max(x))
                yvmin = max(vmin,np.min(y1))
                yvmax = min(vmax,np.max(y1))
                ax.set_xlim(xvmin,xvmax)
                ax.set_ylim(yvmin,yvmax)
            plt.xlabel(xlabel,fontsize=8)
            plt.ylabel(ylabel,fontsize=8)
            if j == 1 or j ==2:
                plt.plot([vmin,vmax],[0,0],'k:',lw=1.0)
            else:
                plt.plot([vmin,vmax],[vmin,vmax],'k:',lw=1.0)

        #fig.subplots_adjust(right=0.75)
        cbar_ax = fig.add_axes([0.8, 0.15, 0.05, 0.7])
        cbar=fig.colorbar(im, cax=cbar_ax, fraction=0.5)
        cbar.set_label('Upstream area (km^2)',fontsize=8)
            #divider = make_axes_locatable(ax)
            #cax = divider.append_axes("right", size="2%", pad=0.15)
            #cbar=plt.colorbar(im1, cax=cax, extend='both')
        
        #plt.tight_layout()
        pdf.savefig()
        plt.close()

        # plot violin 
        # create pandas dataframe
        x11=[]; x21=[]; x3=[]; x4=[]
        x12=[]; x22=[]; x23=[]
        x33=[]
        nbgauges = len(tmp_m0)
        for k in range(nbgauges):
            x11.append(tmp_m1[k])
            x12.append(t10[k])
            x23.append(imi_10[k])
            x21.append(tmp_m1[k]-tmp_m0[k])
            x22.append(t10[k]-t00[k])
            x3.append('M1')
            x33.append(scontin[k])
            t = np.log10(suparea[k])
            t = max(3,t)
            t = min(6,t)
            x4.append(int(t))
        
        for k in range(nbgauges):
            x11.append(tmp_m2[k])
            x12.append(t20[k])
            x23.append(imi_20[k])
            x21.append(tmp_m2[k]-tmp_m0[k])
            x22.append(t20[k]-t00[k])
            x3.append('M2')
            x33.append(scontin[k])
            t = np.log10(suparea[k])
            t = max(3,t)
            t = min(6,t)
            x4.append(int(t))
        
        for k in range(nbgauges):
            x11.append(tmp_m0[k])
            x12.append(t00[k])
            x23.append(0)
            x21.append(0)
            x22.append(0)
            x3.append('M0')
            x33.append(scontin[k])
            t = np.log10(suparea[k])
            t = max(3,t)
            t = min(6,t)
            x4.append(int(t))
        

        for cat in range(2):
            if cat == 0:
                category = x4
            if cat == 1:
                category = x33
            fig=plt.figure(figsize=(A4w*0.8,A4w*0.5),dpi=300)
            fig.subplots_adjust(left=0.1,right=0.9,top=0.90,bottom=0.1)
            ax = fig.add_subplot(1,1,1)
            for l in range(6):
                if l == 0:
                    tt = 3 * nbgauges
                    yy = x11
                    category1 = category[:]
                    vmin = -5
                    vmax = 5
                    title = 'metric'
                if l == 2:
                    tt = 3 * nbgauges
                    yy = x12
                    category1 = category[:]
                    vmin = -60
                    vmax = 60
                    title = 'percentile'
                if l == 1:
                    continue
                if l == 3:
                    tt = 2 * nbgauges
                    yy = x21
                    vmin = -5
                    vmax = 5
                    title = 'd_metric'
                if l == 4:
                    tt = 2 * nbgauges
                    yy = x23
                    vmin = -10
                    vmax = 2
                    title = 'd_IMI'
                if l == 5:
                    tt = 2 * nbgauges
                    yy = x22
                    category1 = category
                    vmin = -100
                    vmax = 100
                    title = 'd_percentile'

                yy = check_novalue(yy)
                data = {'Change': yy[:tt],
                        'Runoff': x3[:tt],
                        'Category': category[:tt]}

                ax1 = plt.subplot(2,3,l+1)

                '''
                plt.style.use('ggplot')
                sns.violinplot(x='Uparea',
                                y= 'Change',
                                hue='Runoff',
                                data=data,
                                order=[3,4,5,6],
                                split=True,
                                palette='RdBu')
                
                '''
                if cat == 0:
                    sns.boxplot(x='Category', y ='Change', hue='Runoff', data=data, palette='RdBu')
                else:
                    #print(x3[:tt])
                    sns.boxplot(x='Category', y ='Change', hue='Runoff', data=data, order=['AF','AS','NA','SA','EU','AU'], palette='RdBu')
                #sns.swarmplot(x='Uparea', y ='Change', hue='Runoff', data=data, color='.25')
                ymin = max(vmin, np.min(yy)*2)
                ymax = min(vmax,np.max(yy)*2)
                ax1.set_ylim(ymin=ymin,ymax=ymax)
                plt.title(title,fontsize=8)
                plt.legend(loc=0,fontsize=6)

                #g = sns.FacetGrid(data, row="Runoff", hue="Runoff", aspect=9, height=1.2)
                #g.map(sns.kdeplot, "Change")

            pdf.savefig()
            plt.close()

    pdf.close()
        
def filter_nan(data_in):
    """
    this functions removed the data  from simulated and observed data
    whereever the observed data contains nan

    this is used by all other functions, otherwise they will produce nan as 
    output
    """
    data_in[data_in<-990] = np.nan
    data = np.array(data_in)
    v = ~np.isnan(data).any(1)
    true_columns = [index for index, column in enumerate(v) if np.all(column)]
    data = data[true_columns]
    return data

def filter_nan_1D(original_list):
    filtered_list = list(filter(lambda x: not math.isnan(x), original_list))
    return filtered_list


def point_visual_boxplot(models, metrics_name, METRICS, category, f_pdf_boxplot):
    pdf = PdfPages(f_pdf_boxplot)
    # colormap for the overall performance. 
    #METRICS_INPUT = np.copy(METRICS)
    METRICS = filter_nan(METRICS)

    Yticks = metrics_name
    Xticks = models

    M = len(models)
    N = len(metrics_name)

    data1 = np.zeros( ( METRICS.shape[0], N, M), 'f')
    data2 = np.zeros( ( METRICS.shape[0], N, M), 'f')
    data3 = np.zeros( ( METRICS.shape[0], N, M), 'f')

    for m in range(M):
        for n in range(N):
            ## print statistics
            if category[n] == 1:
                data1[:,n,m] = - (np.abs(METRICS[:,m,n]) - np.abs(METRICS[:,0,n]))
                data2[:,n,m] = (get_imi(np.abs(METRICS[:,0,n]), np.abs(METRICS[:,m,n]),0))
                data3[:,n,m] = - (get_percentile(np.abs(METRICS[:,0,n]), np.abs(METRICS[:,m,n])))
            if category[n] == 2:
                data1[:,n,m] = (METRICS[:,m,n] - METRICS[:,0,n])
                data2[:,n,m] = (get_imi(METRICS[:,0,n], METRICS[:,m,n],1))
                data3[:,n,m] = (get_percentile(METRICS[:,0,n], METRICS[:,m,n]))

    # plot image map for the metrics

    fig=plt.figure(figsize=(A4w,A4w),dpi=300)
    fig.subplots_adjust(left=0.1,right=0.85,top=0.90,bottom=0.15)
    ax1 = fig.add_subplot(1,1,1)

    for i in range(3):
        if i == 0: 
            data = np.copy(data1)
            label = 'C1 (Relative score)'
        if i == 1:
            data = np.copy(data2)
            label = 'C2 (Change in IMI)'
        if i == 2:
            data = np.copy(data3)
            label = 'C3 (Change in percentile)'

        ax = plt.subplot(3,1,1+i)

        # Determine which columns have non-NaN values
        non_nan_column_indices = [True]*N
        non_nan_column_indices[1] = False

        # boxplot
        for k in range(2):
            if k == 0:
                shift  = -0.2
                color = 'lightyellow'
            else:
                shift = 0.2
                color = 'lightblue'
            boxplot1 = ax.boxplot(data[:,:,k+1], positions=np.array(range(12))+shift, widths=0.3, patch_artist=True)
            # Loop through each box and set the face color
            for box, color in zip(boxplot1['boxes'], [color]*N):
                    box.set_facecolor(color)
            
            # Define custom outlier properties
            outlier_props = dict(marker='o', markersize=2, markeredgecolor='black')

            # Set the outlier properties using flierprops
            for flier in boxplot1['fliers']:
                    flier.set(**outlier_props)

            # add pbias (min)
            tmp = filter_nan_1D( data[:,1,k+1] )
            boxplot2 = ax.boxplot(tmp, positions=np.array([1])+shift, widths=0.3, patch_artist=True)
            # Loop through each box and set the face color
            for box, color in zip(boxplot2['boxes'], [color]):
                    box.set_facecolor(color)
            
            # Define custom outlier properties
            outlier_props = dict(marker='o', markersize=2, markeredgecolor='black')

            # Set the outlier properties using flierprops
            for flier in boxplot2['fliers']:
                    flier.set(**outlier_props)


        
        ax.plot([-0.5,N-0.5],[0,0],'k',ls=':',lw=0.5, zorder=10)
        ax.set_xlim(-0.5, N-0.5)
        ax.set_ylabel(label, fontsize=8)
        if i == 0:
            ax.set_ylim(-2,2)
            plt.xticks(range(len(Yticks)),[])
        elif i == 1:
            ax.set_ylim(-2,1.1)
            plt.xticks(range(len(Yticks)),[])
        else:
            plt.xticks(range(len(Yticks)), Yticks, rotation=30, fontsize=8)
    pdf.savefig()
    plt.close()

    print ('boxplot sucessfully')
    pdf.close()


def point_visual_colormap(models, metrics_name, METRICS, category, f_pdf_colormap):
    # colormap for the overall performance. 
    #METRICS_INPUT = np.copy(METRICS)
    METRICS = filter_nan(METRICS)
    data = np.nanmedian(METRICS, axis=0).T

    #print (np.shape(METRICS), np.shape(tmp), np.shape(data))
    #print data
    #sys.exit()
    Yticks = metrics_name
    Xticks = models

    M = len(models)
    N = len(metrics_name)

    data1 = np.copy(data)
    data2 = np.copy(data)
    data3 = np.copy(data)

    for m in range(M):
        for n in range(N):
            ## print statistics
            #
            #print (metrics_name[n], np.percentile((METRICS[:,n],k),k=np.arange(0.1,1,0.1)))
            print (metrics_name[n], np.quantile(METRICS[:,m,n],0.5), 100-stats.percentileofscore(METRICS[:,m,n],0.5))
            if category[n] == 1:
                data1[n,m] = - np.nanmedian(np.abs(METRICS[:,m,n]) - np.abs(METRICS[:,0,n]))
                data2[n,m] = np.median(get_imi(np.abs(METRICS[:,0,n]), np.abs(METRICS[:,m,n]),0))
                data3[n,m] = - np.median(get_percentile(np.abs(METRICS[:,0,n]), np.abs(METRICS[:,m,n])))
            if category[n] == 2:
                data1[n,m] = np.nanmedian(METRICS[:,m,n] - METRICS[:,0,n])
                data2[n,m] = np.median(get_imi(np.abs(METRICS[:,0,n]), np.abs(METRICS[:,m,n]),1))
                data3[n,m] = np.median(get_percentile(METRICS[:,0,n], METRICS[:,m,n]))


    # plot image map for the metrics
    pdf = PdfPages(f_pdf_colormap)
    fig=plt.figure(figsize=(A4w,A4w),dpi=300)
    #fig.subplots_adjust(left=0.05,right=0.85,top=0.90,bottom=0.05)
    #ax = fig.add_subplot(1,1,1)

    for i in range(4):
        if i == 0:
            tmp = data
            label = 'Absolute score'
            vmin = -0.9
            vmax = 0.9
            norm_bins = np.arange(vmin, vmax*1.01, 0.2)
        if i == 1:
            tmp = data1
            label = 'C1 (Relative score)'
            vmin = -0.45
            vmax = 0.45
            norm_bins = np.arange(vmin, vmax*1.01, 0.1)
        if i == 2:
            tmp = data2
            tmp[:,0] = 0
            label = 'C2 (Change in IMI)'
            vmin = -0.45
            vmax = 0.45
            norm_bins = np.arange(vmin, vmax*1.01, 0.1)
        if i == 3:
            tmp = data3
            tmp[:,0] = 0
            label = 'C3 (Change in percentile)'
            vmin = -18
            vmax = 18
            norm_bins = np.arange(vmin, vmax*1.01, 4)

        ax1 = plt.subplot(1,4,1+i)
        norm = matplotlib.colors.BoundaryNorm(norm_bins,len(norm_bins),clip=True)
        
        #im2=plt.imshow(tmp, cmap=cm.coolwarm, norm=norm, vmin = vmin, vmax = vmax) #, vmax=10)
        if i == 0:
            #im2=plt.imshow(tmp, cmap=nc.p9(), norm=norm, vmin = vmin, vmax = vmax) #, vmax=10)
            im2=plt.imshow(tmp, cmap=nc.p9(), norm=norm) # Moiz: vmax, vmin should be specified in norm
            plt.plot([-0.5,M-0.5],[5.5,5.5],lw=2,color='k')
        else:
            if i == 1:
                tmp1 = np.copy(tmp)
                tmp1[:6,:] = - tmp[:6,:]
                #im2=plt.imshow(tmp1, cmap=nc.t9(), norm=norm, vmin = vmin, vmax = vmax) #, vmax=10)
                im2=plt.imshow(tmp1[:,1:], cmap=nc.t9(), norm=norm) # Moiz: vmax, vmin should be specified in norm
            else:
                #im2=plt.imshow(tmp, cmap=nc.t9(), norm=norm, vmin = vmin, vmax = vmax) #, vmax=10)
                im2=plt.imshow(tmp[:,1:], cmap=nc.t9(), norm=norm) #, vmax=10)
            plt.plot([-0.5,M-1.5],[5.5,5.5],lw=2,color='k')
        
        abc=['(a)','(b)','(c)','(d)']
        plt.text(-0.5,-1.05,abc[i], fontsize=10)
        print ('median: ', np.median(tmp,axis=0))
        print ('mean: ', np.nanmean(tmp,axis=0))
        print ('std: ' ,np.nanstd(tmp,axis=0))
        print ('Rstd: ', np.nanstd(tmp,axis=0)/np.mean(tmp,axis=0))

        if i == 0:
            plt.xticks(range(len(Xticks)), Xticks, rotation=30, fontsize=8)
        else:
            plt.xticks(range(len(Xticks)-1), Xticks[1:], rotation=30, fontsize=8)
        ax1.xaxis.tick_top()
        if i == 0:
            plt.yticks(range(len(Yticks)), Yticks, fontsize=8)
        else:
            plt.yticks([])

        # label the values
        for j in range(tmp.shape[0]):
            if i == 0:
                for k in range(tmp.shape[1]):
                    plt.text(k-0.2,j,"%4.2f" %(tmp[j,k]), fontsize=7)
            else:
                for k in range(1,tmp.shape[1]):
                    plt.text(k-1.2,j,"%4.2f" %(tmp[j,k]), fontsize=7)


        divider = make_axes_locatable(ax1)
        cax = divider.append_axes("bottom", size="2%", pad=0.15)
        cbar=plt.colorbar(im2, cax=cax, extend='both', orientation="horizontal")
        cbar.set_label(label, fontsize=8)
        cbar.ax.tick_params(rotation=30)


    plt.tight_layout()
    pdf.savefig()
    #savefig(figname)
    plt.close()



    pdf.close()


def basin_visual_models(models, metrics_name, stat, category, area_basin, f_pdf_p):
    # plot the comparision of multiple metrics. 
    print (area_basin)
    stat = np.ma.masked_where(stat>1e3,stat)
    stat = np.ma.masked_where(stat<-990,stat)
    pdf_p = PdfPages(f_pdf_p)
    
    #index = [0,1,4,2,7,6,8,9,10,11,12,13]
    #metrics_name = np.array( ['pbias(max)', 'pbias(min)', 'pbias(ampli)', 'bias', 'pbias(mean)', \
    #'RMSE', 'RMSE_nor', 'pbias(std)', 'Corr' , 'NS', \
    #'kge', 'Corr_RM', 'NS_RM', 'kge_RM'])[index]
    for i in range(len(metrics_name)):
        print (i) 
        title = metrics_name[i]

        fig=plt.figure(figsize=[A4w,A4w*0.2])
        fig.subplots_adjust(left=0.1,right=0.9,top=0.90,bottom=0.1)
        fig.suptitle(title,fontsize=8)
        ax = fig.add_subplot(1,1,1)

        for k in range(3):
            if k == 0:
                c = 'tab:green'
            if k == 1:
                c = 'tab:blue'
            if k == 2:
                c = 'tab:orange'
            tmp = stat[:,k,i]
            
            plt.scatter(range(len(tmp)),tmp,label=models[k], color=c, s=10*np.log10(area_basin))
            if category[i] == 1: 
                ax.set_ylim(-1,1)
            if category[i] == 2:
                ax.set_ylim(max(-3,np.min(tmp)),1)

        plt.xlabel('Order of river basins')
        plt.legend(loc=0,fontsize=6)

        pdf_p.savefig()
        plt.close()

    for i in range(len(metrics_name)):
        print (i) 
        title = metrics_name[i]
        fig=plt.figure(figsize=[A4w*0.3,A4w*0.3])
        fig.subplots_adjust(left=0.2,right=0.9,top=0.90,bottom=0.2)
        fig.suptitle(title,fontsize=8)
        ax = fig.add_subplot(1,1,1)
        plt.scatter(stat[:,0,i],stat[:,1,i], s=10*np.log10(area_basin), label=models[1], color='tab:blue')
        plt.scatter(stat[:,0,i],stat[:,2,i], s=10*np.log10(area_basin), label=models[2], color='tab:orange')
        
        if category[i] == 1: 
            plt.plot([-1,1],[-1,1],'k--')
            ax.set_ylim(-1,1)
            ax.set_xlim(-1,1)
        if category[i] == 2:
            plt.plot([max(-3,np.min(stat[:,0,i])),1],[max(-3,np.min(stat[:,0,i])),1],'k--')
            ax.set_ylim(max(-3,np.min(stat[:,0,i])),1)
            ax.set_xlim(max(-3,np.min(stat[:,0,i])),1)

        plt.xlabel('Benchmarking model')
        plt.ylabel('Test model')
        plt.legend(loc=0,fontsize=6)
        pdf_p.savefig()
        plt.close()

    pdf_p.close()

def visual_point_scatter_mean(obs, bm, ts, f_pdf, var):
    pdf = PdfPages(f_pdf)
    fig=plt.figure(figsize=(A4w*0.6,A4w*0.8*0.6),dpi=300)
    fig.subplots_adjust(left=0.15,right=0.9,top=0.90,bottom=0.15)
    ax = fig.add_subplot(1,1,1)

    plt.scatter(obs, bm, color=nc.l1(), s=3, marker='o', label='Benchmarking')
    plt.scatter(obs, ts, color=nc.l3(), s=3, marker='o', label='Test')
    if var == 'dis':
        plt.plot([0,1e5],[0,1e5],'k--', lw=0.5)
        plt.xlabel('Observed discharge ($\mathrm{m^3s^{-1}}$)', fontsize=12)
        plt.ylabel('Simulated discharge ($\mathrm{m^3s^{-1}}$)', fontsize=12)
        ax.set_xscale('log')
        ax.set_yscale('log')
    if var == 'wse':
        #plt.plot([0,1e5],[0,1e5],'k--', lw=0.5)
        plt.xlabel('Observed Water Surface Elevation ($\mathrm{m}$)', fontsize=10)
        plt.ylabel('Simulated Water Surface Elevation ($\mathrm{m}$)', fontsize=10)
        #ax.set_xscale('log')
        #ax.set_yscale('log')
    if var == 'wse_bias':
        #plt.plot([0,1e5],[0,1e5],'k--', lw=0.5)
        plt.xlabel('Observed Water Surface Elevation ($\mathrm{m}$)', fontsize=10)
        plt.ylabel('Biased Water Surface Elevation ($\mathrm{m}$)', fontsize=10)
        #ax.set_xscale('log')
        #ax.set_yscale('log')
        ax.set_ylim(-50,50)
    plt.legend(loc=0, fontsize=10)

    pdf.savefig()
    plt.close()
    pdf.close()
