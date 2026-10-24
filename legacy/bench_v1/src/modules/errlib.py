#! /usr/bin/env python
# -*- coding: utf-8 -*-
"""
Created on Thu Jan 20 15:36:37 2011
@ author:                  Sat Kumar Tomer 
@ author's webpage:        http://civil.iisc.ernet.in/~satkumar/
@ author's email id:       satkumartomer@gmail.com
@ author's website:        www.ambhas.com

A libray with Python functions for calculations of 
micrometeorological parameters and some miscellaneous
utilities.

functions:
    pc_bias : percentage bias
    apb :     absolute percent bias
    rmse :    root mean square error
    mae :     mean absolute error
    bias :    bias
    NS :      Nash-Sutcliffe Coefficient
    L:        likelihood estimation
    correlation: correlation

    rmse_nor: normalized rmse
    kge :     Kling-Gupta efficiency score 
    rv :      Relative variability
    
"""

# import required modules
import numpy as np
from random import randrange
import matplotlib.pyplot as plt


def filter_nan(s,o):
    """
    this functions removed the data  from simulated and observed data
    whereever the observed data contains nan
    
    this is used by all other functions, otherwise they will produce nan as 
    output
    """
    data = np.array([s.flatten(),o.flatten()])
    data = np.transpose(data)
    data = data[~np.isnan(data).any(1)]
    return data[:,0],data[:,1]

def pc_bias(s,o):
    """
    Percent Bias
    input:
        s: simulated
        o: observed
    output:
        pc_bias: percent bias
    """
    s,o = filter_nan(s,o)
    return np.sum(s-o)/np.sum(o)
	
def apb(s,o):
    """
    Absolute Percent Bias
    input:
        s: simulated
        o: observed
    output:
        apb_bias: absolute percent bias
    """
    s,o = filter_nan(s,o)
    return 100.0*np.sum(abs(s-o))/np.sum(o)

def apb_ave(s,o):
    """
    Absolute Percent Bias
    input:
        s: simulated
        o: observed
    output:
        apb_bias: absolute percent bias
    """
    s,o = filter_nan(s,o)
    return 100.0*np.sum(abs(s-o))/(np.sum(o)+np.sum(s))*2

def rmse(s,o):
    """
    Root Mean Squared Error
    input:
        s: simulated
        o: observed
    output:
        rmses: root mean squared error
    """
    s,o = filter_nan(s,o)
    return np.sqrt(np.mean((s-o)**2))

def rmse_nor(s,o):
    """
    Root Mean Squared Error
    input:
        s: simulated
        o: observed
    output:
        rmses: root mean squared error
    """
    s,o = filter_nan(s,o)
    return np.sqrt(np.mean((s-o)**2))/np.mean(o) 

def mae(s,o):
    """
    Mean Absolute Error
    input:
        s: simulated
        o: observed
    output:
        maes: mean absolute error
    """
    s,o = filter_nan(s,o)
    return np.mean(abs(s-o))

def bias(s,o):
    """
    Bias
    input:
        s: simulated
        o: observed
    output:
        bias: bias
    """
    s,o = filter_nan(s,o)
    return np.mean(s-o)

def NS(s,o):
    """
    Nash Sutcliffe efficiency coefficient
    input:
        s: simulated
        o: observed
    output:
        ns: Nash Sutcliffe efficient coefficient
    """
    s,o = filter_nan(s,o)
    return 1 - np.sum((s-o)**2)/np.sum((o-np.mean(o))**2)

def L(s,o, N=5):
    """
    Likelihood 
    input:
        s: simulated
        o: observed
    output:
        L: likelihood
    """
    s,o = filter_nan(s,o)
    return np.exp(-N*np.sum((s-o)**2)/np.sum((o-np.mean(o))**2))

def correlation(s,o):
    """
    correlation coefficient
    input:
        s: simulated
        o: observed
    output:
        correlation: correlation coefficient
    """
    s,o = filter_nan(s,o)
    #print s,o
    if s.size == 0:
        corr = np.NaN
    else:
        corr = np.corrcoef(o, s)[0,1]
        
    return corr

def kge(s,o):
    """
    Kling-Gupta efficiency score
    input:
        s: simulated
        o: observed
    output:
        kge: Kling-Gupta efficiency
    """
    s,o = filter_nan(s,o)
    return 1-np.sqrt((correlation(s,o)-1)**2 + (np.std(s) / np.std(o) -1) ** 2 + (np.mean(s) / np.mean(o) - 1 )**2)

def rv(s,o):
    '''
    Relative variability
    (or amplitude ratio)
    input:
        s: simulated
        o: observed
    output:
        rv : relative variability, amplitude ratio 
    '''
    s,o = filter_nan(s,o)
    return np.std(s) / np.std(o) - 1.0

def index_agreement(s,o):
    """
	index of agreement
	input:
        s: simulated
        o: observed
    output:
        ia: index of agreement
    """
    s,o = filter_nan(s,o)
    ia = 1 -(np.sum((o-s)**2))/(np.sum(
    			(np.abs(s-np.mean(o))+np.abs(o-np.mean(o)))**2))
    return ia

def rm_mean(s,o):
    s,o = filter_nan(s,o)
    #s = s - np.mean(s) + np.mean(o)
    t1 = s - min(np.min(s),np.min(o))
    t2 = o - min(np.min(s),np.min(o))
    s = np.copy(t1)
    o = np.copy(t2)
    return s,o

def NS_RM(s,o):
    s,o = rm_mean(s,o)
    return NS(s,o)

def correlation_RM(s,o):
    s,o = rm_mean(s,o)
    return correlation(s,o)

def kge_RM(s,o):
    s,o = rm_mean(s,o)
    return kge(s,o)

# 
def pc_max(s,o):
    s,o = filter_nan(s,o)
    return (np.max(s)-np.max(o))/np.max(o)

def pc_min(s,o):
    s,o = filter_nan(s,o)
    return (np.min(s)-np.min(o))/np.min(o)

def pc_ampli(s,o):
    s,o = filter_nan(s,o)
    return (np.max(s) - np.min(s)) / (np.max(o) - np.min(o)) - 1.0

def metrics_check(s,o,stat_types=14):
    mb = np.zeros(stat_types,'f')
    mb_note = "pc_max, pc_min, pc_amplitude, bias, pc_bias, rmse, rmse_nor, rv, correlation, NS, kge, corr_RM, NS_RM, kge_RM"
    s1,o1 = filter_nan(s,o)
    if len(s1) == 0:
        mb[:]= -999.
    else:
        mb[0] = pc_max(s,o)
        mb[1] = pc_min(s,o)
        mb[2] = pc_ampli(s,o)

        mb[3] = bias(s,o)
        mb[4] = pc_bias(s,o)
        mb[5] = rmse(s,o)
        mb[6] = rmse_nor(s,o)
        mb[7] = rv(s,o)

        mb[8] = correlation(s,o)
        mb[9] = NS(s,o)
        mb[10] = kge(s,o)

        mb[11] = correlation_RM(s,o)
        mb[12] = NS_RM(s,o)
        mb[13] = kge_RM(s,o)
    return mb, mb_note

def metrics_name():
    mb_note = ['pc_max', 'pc_min', 'pc_amplitude', 'bias', 'pc_bias' \
            , 'rmse', 'rmse_nor', 'rv', 'correlation', 'NS' \
            , 'kge', 'corr_RM', 'NS_RM', 'kge_RM']
    return mb_note

class KAPPA:
    
    def __init__(self,s,o):
        s = s.flatten()
        o = o.flatten()
        #check if the length of the vectors are same or not
        if len(s) != len(o):
            raise Exception("Length of both the vectors must be same")
        
        self.s = s.astype(int)
        self.o = o.astype(int)
    
    def kappa_coeff(self):
        s = self.s
        o = self.o
        n = len(s)
        
        foo1 = np.unique(s)
        foo2 = np.unique(o)
        unique_data = np.unique(np.hstack([foo1,foo2]).flatten())
        self.unique_data = unique_data
        kappa_mat = np.zeros((len(unique_data),len(unique_data)))
        
        ind1 = np.empty(n, dtype=int)
        ind2 = np.empty(n, dtype=int)
        for i in range(len(unique_data)):
            ind1[s==unique_data[i]] = i
            ind2[o==unique_data[i]] = i
        
        for i in range(n):
            kappa_mat[ind1[i],ind2[i]] += 1
          
        self.kappa_mat = kappa_mat

        # compute kappa coefficient
        # formula for kappa coefficient taken from
        # http://adorio-research.org/wordpress/?p=2301
        tot = np.sum(kappa_mat)
        Pa = np.sum(np.diag(kappa_mat))/tot
        PA = np.sum(kappa_mat,axis=0)/tot
        PB = np.sum(kappa_mat,axis=1)/tot
        Pe = np.sum(PA*PB)
        kappa_coeff = (Pa-Pe)/(1-Pe)
        
        return kappa_mat, kappa_coeff
        
    def kappa_figure(self,fname,data,data_name):
        data = np.array(data)
        data = data.astype(int)
        
        try:
            self.kappa_mat
        except:
            self.kappa_coeff()
        
        kappa_mat = self.kappa_coeff()     
        unique_data = self.unique_data
        
        tick_labels = []
        for i in range(len(unique_data)):
            unique_data[i] == data
            tick_labels.append(data_name[find(data==unique_data[i])])
        
        plt.subplots_adjust(left=0.3, top=0.8)
        plt.imshow(kappa_mat, interpolation='nearest',origin='upper')
        #plt.gca().tick_top()
        plt.xticks(range(len(unique_data)),tick_labels, rotation='vertical')
        plt.yticks(range(len(unique_data)),tick_labels)
        #yticks(range(0,25),np.linspace(0,3,13))
        plt.colorbar(shrink = 0.8)
        #plt.title(vi_name[j])
        plt.savefig(fname)
        plt.close()
        

def calculate_hydrological_statistics(dates, flows):  # 33 IHA indicators
    import numpy as np

    # ---- 1. Monthly Mean Flow ----
    monthly_mean_flow = {}
    for i in range(1, 13):
        monthly_flows = [flows[j] for j in range(len(dates)) if dates[j].month == i]
        monthly_mean_flow[i] = sum(monthly_flows) / len(monthly_flows)

    # ---- 2. Minimum and Maximum Flows ----
    def calculate_min_max(flows, window_sizes):
        results = {}
        for window in window_sizes:
            rolling_means = [sum(flows[i:i+window]) / window for i in range(len(flows) - window + 1)]
            results[f'{window}-day min'] = min(rolling_means)
            results[f'{window}-day max'] = max(rolling_means)
        return results

    min_max_stats = calculate_min_max(flows, [1, 3, 7, 30, 90])

    # ---- 3. Zero-Flow Days ----
    zero_flow_days = flows.count(0)

    # ---- 4. Base Flow Index ----
    total_flow = sum(flows)
    baseflow = sum(f for f in flows if f < np.percentile(flows, 25))
    base_flow_index = baseflow / total_flow

    # ---- 5. Dates of Min and Max Flow ----
    min_flow = min(flows)
    max_flow = max(flows)
    date_of_min = dates[flows.index(min_flow)]
    date_of_max = dates[flows.index(max_flow)]

    # ---- 6. Low and High Pulses ----
    low_threshold = np.percentile(flows, 25)
    high_threshold = np.percentile(flows, 75)

    low_pulse_count = sum(1 for f in flows if f < low_threshold)
    high_pulse_count = sum(1 for f in flows if f > high_threshold)

    low_pulse_durations = []
    high_pulse_durations = []
    low_duration = 0
    high_duration = 0

    for f in flows:
        if f < low_threshold:
            low_duration += 1
        else:
            if low_duration > 0:
                low_pulse_durations.append(low_duration)
            low_duration = 0
        if f > high_threshold:
            high_duration += 1
        else:
            if high_duration > 0:
                high_pulse_durations.append(high_duration)
            high_duration = 0

    low_pulse_duration = np.mean(low_pulse_durations) if low_pulse_durations else 0
    high_pulse_duration = np.mean(high_pulse_durations) if high_pulse_durations else 0

    # ---- 7. Rise and Fall Rates ----
    rise_rates = []
    fall_rates = []

    for i in range(1, len(flows)):
        diff = flows[i] - flows[i - 1]
        if diff > 0:
            rise_rates.append(diff)
        elif diff < 0:
            fall_rates.append(diff)

    rise_rate = np.mean(rise_rates) if rise_rates else 0
    fall_rate = np.mean(fall_rates) if fall_rates else 0

    # ---- 8. Number of Reversals ----
    reversals = sum(1 for i in range(1, len(flows) - 1) if (flows[i] - flows[i - 1]) * (flows[i + 1] - flows[i]) < 0)

    # ---- Compile Results ----
    results = {
        "Monthly Mean Flow": monthly_mean_flow,
        **min_max_stats,
        "Zero-Flow Days": zero_flow_days,
        "Base Flow Index": base_flow_index,
        "Date of Minimum Flow": date_of_min,
        "Date of Maximum Flow": date_of_max,
        "Low Pulse Count": low_pulse_count,
        "Low Pulse Duration": low_pulse_duration,
        "High Pulse Count": high_pulse_count,
        "High Pulse Duration": high_pulse_duration,
        "Rise Rate": rise_rate,
        "Fall Rate": fall_rate,
        "Number of Reversals": reversals,
    }

    return results



if __name__=='__main__':
    #generate two random variable
    obs = np.random.normal(size=100)    
    sim = np.random.normal(size=100)  
    
    # print error indices
    print(pc_bias(sim,obs))
    print(apb(sim,obs)) 
    print(rmse(sim,obs)) 
    print(mae(sim,obs)) 
    print(bias(sim,obs)) 
    print(NS(sim,obs)) 
    print(L(sim,obs))
    print(correlation(sim,obs))
    
