#!/usr/bin/env python
# coding=utf-8
import matplotlib
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib import pyplot as plt

def rgb(a,b,c):
    out = np.zeros(3, 'f')
    out[0] = a / 255.
    out[1] = b / 255.
    out[2] = c / 255.
    return out 

#Lines 
def l1():
    return rgb(0,0,0)

def l2():
    return rgb(112,160,205)

def l3():
    return rgb(196,121,0)

def l4():
    return rgb(178,178,178)

def l5():
    return rgb(0,52,102)

def l2():
    return rgb(0,79,0)

def l1s():
    return rgb(128,128,128)

def l2s():
    return rgb(91,174,178)

def l3s():
    return rgb(204,174,113)

def l4s():
    return rgb(191,191,191)

def l5s():
    return rgb(67,147,195)

def l6s():
    return rgb(223,237,195)

def l41():
    return rgb(245,126,32)

def l42():
    return rgb(19,153,178)

def l43():
    return rgb(239,67,67)

def l44():
    return rgb(105,189,68)
# RCPs 

def r85l():
    return rgb(153,0,2)

def r85s():
    return rgb(252,209,197)

def r60l():
    return rgb(196,121,0)

def r60s():
    return rgb(204,174,113)

def r45l():
    return rgb(112,160,205)

def r45s():
    return rgb(146,197,222)

def r26l():
    return rgb(0,52,102)

def r26s():
    return rgb(67,147,195)


# Temperature 
def t5():
    col_dict={  1:rgb(202,0,32),
                2:rgb(244,165,130),
                3:rgb(247,247,247),
                4:rgb(146,197,222),
                5:rgb(5,113,176)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())]) # np.sort to sorted
    return cm_t

def t6():
    col_dict={  1:rgb(178,24,43),
                2:rgb(239,138,98),
                3:rgb(253,219,199),
                4:rgb(209,229,240),
                5:rgb(103,169,207),
                6:rgb(33,102,172)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def t7():
    col_dict={  1:rgb(178,24,43),
                2:rgb(239,138,98),
                3:rgb(253,219,199),
                4:rgb(247,247,247),
                5:rgb(209,229,240),
                6:rgb(103,169,207),
                7:rgb(33,102,172)          
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def t8():
    col_dict={  1:rgb(178,24,43),
                2:rgb(214,96,77),
                3:rgb(244,165,130),
                4:rgb(253,219,199),
                5:rgb(209,229,240),
                6:rgb(146,197,222),
                7:rgb(67,147,195),
                8:rgb(33,102,172)          
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def t9():
    col_dict={  1:rgb(178,24,43),
                2:rgb(214,96,77),
                3:rgb(244,165,130),
                4:rgb(253,219,199),
                5:rgb(247,247,247),
                6:rgb(209,229,240),
                7:rgb(146,197,222),
                8:rgb(67,147,195),
                9:rgb(33,102,172)          
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def t10():
    col_dict={  1:rgb(103,0,31),
                2:rgb(178,24,43),
                3:rgb(214,96,77),
                4:rgb(244,165,130),
                5:rgb(253,219,199),
                6:rgb(209,229,240),
                7:rgb(146,197,222),
                8:rgb(67,147,195),
                9:rgb(33,102,172),
                10:rgb(5,48,97)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def t11():
    col_dict={  1:rgb(103,0,31),
                2:rgb(178,24,43),
                3:rgb(214,96,77),
                4:rgb(244,165,130),
                5:rgb(253,219,199),
                6:rgb(247,247,247),
                7:rgb(209,229,240),
                8:rgb(146,197,222),
                9:rgb(67,147,195),
                10:rgb(33,102,172),
                11:rgb(5,48,97)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# Precipitation 
def p5():
    col_dict={  1:rgb(166,97,26),
                2:rgb(223,194,125),
                3:rgb(245,245,245),
                4:rgb(128,205,193),
                5:rgb(1,133,113)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def p6():
    col_dict={  1:rgb(140,81,10),
                2:rgb(216,179,101),
                3:rgb(246,232,195),
                4:rgb(199,234,229),
                5:rgb(90,180,172),
                6:rgb(1,102,94)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def p7():
    col_dict={  1:rgb(140,81,10),
                2:rgb(216,179,101),
                3:rgb(246,232,195),
                4:rgb(245,245,245),
                5:rgb(199,234,229),
                6:rgb(90,180,172),
                7:rgb(1,102,94)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def p8():
    col_dict={  1:rgb(140,81,10),
                2:rgb(191,129,45),
                3:rgb(223,194,125),
                4:rgb(246,232,195),            
                5:rgb(199,234,229),
                6:rgb(128,205,193),
                7:rgb(53,151,143),
                8:rgb(1,102,94)       
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def p9():
    col_dict={  1:rgb(140,81,10),
                2:rgb(191,129,45),
                3:rgb(223,194,125),
                4:rgb(246,232,195),   
                5:rgb(245,245,245),         
                6:rgb(199,234,229),
                7:rgb(128,205,193),
                8:rgb(53,151,143),
                9:rgb(1,102,94)       
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())]) # Moiz
    return cm_t

def p10():
    col_dict={  1:rgb(84,48,5),
                2:rgb(140,81,10),
                3:rgb(191,129,45),
                4:rgb(223,194,125),
                5:rgb(246,232,195),            
                6:rgb(199,234,229),
                7:rgb(128,205,193),
                8:rgb(53,151,143),
                9:rgb(1,102,94), 
                10:rgb(0,60,48)    
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def p11():
    col_dict={  1:rgb(84,48,5),
                2:rgb(140,81,10),
                3:rgb(191,129,45),
                4:rgb(223,194,125),
                5:rgb(246,232,195),  
                6:rgb(245,245,245),           
                7:rgb(199,234,229),
                8:rgb(128,205,193),
                9:rgb(53,151,143),
                10:rgb(1,102,94),   
                11:rgb(0,60,48)    
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# single-hue sequential schemes
def blue3s():
    col_dict={  1:rgb(222,235,147),
                2:rgb(158,202,225),
                3:rgb(49,130,189),        
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def blue4s():
    col_dict={  1:rgb(239,243,255),
                2:rgb(189,215,231),
                3:rgb(107,174,214),
                4:rgb(33,113,181)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def blue5s():
    col_dict={  1:rgb(239,243,255),
                2:rgb(189,215,231),
                3:rgb(107,174,214),
                4:rgb(49,130,189),
                5:rgb(8,81,156)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# purple
def purple3s():
    col_dict={  1:rgb(239,237,245),
                2:rgb(188,189,220),
                3:rgb(117,107,177),        
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def purple4s():
    col_dict={  1:rgb(242,240,247),
                2:rgb(203,201,226),
                3:rgb(158,154,200),
                4:rgb(106,81,163)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def purple5s():
    col_dict={  1:rgb(242,240,247),
                2:rgb(203,201,226),
                3:rgb(158,154,200),
                4:rgb(117,107,177),
                5:rgb(84,39,143)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# Red
def red3s():
    col_dict={  1:rgb(254,224,210),
                2:rgb(252,146,116),
                3:rgb(222,45,38),        
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def red4s():
    col_dict={  1:rgb(254,229,217),
                2:rgb(252,174,145),
                3:rgb(251,106,74),
                4:rgb(203,24,29)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def red5s():
    col_dict={  1:rgb(254,229,217),
                2:rgb(252,174,145),
                3:rgb(251,106,74),
                4:rgb(222,45,38),
                5:rgb(165,15,21)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# Red
def green3s():
    col_dict={  1:rgb(229,245,224),
                2:rgb(161,217,155),
                3:rgb(49,163,84),        
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def green4s():
    col_dict={  1:rgb(237,248,233),
                2:rgb(186,228,179),
                3:rgb(116,196,118),
                4:rgb(35,139,69)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def green5s():
    col_dict={  1:rgb(237,248,233),
                2:rgb(186,228,179),
                3:rgb(116,196,118),
                4:rgb(49,163,84),
                5:rgb(0,109,44)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# Multi-hue sequential schemes
# blue
def blue3m():
    col_dict={  1:rgb(237,248,177),
                2:rgb(127,205,187),
                3:rgb(44,127,184),        
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def blue4m():
    col_dict={  1:rgb(255,255,204),
                2:rgb(161,218,180),
                3:rgb(65,182,196),
                4:rgb(34,94,168)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def blue5m():
    col_dict={  1:rgb(255,255,204),
                2:rgb(161,218,180),
                3:rgb(65,182,196),
                4:rgb(44,127,184),
                5:rgb(37,52,148)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# purple
def purple3m():
    col_dict={  1:rgb(224,236,244),
                2:rgb(158,188,218),
                3:rgb(136,86,167),        
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def purple4m():
    col_dict={  1:rgb(237,248,251),
                2:rgb(179,205,227),
                3:rgb(140,150,198),
                4:rgb(136,65,157)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def purple5m():
    col_dict={  1:rgb(237,248,251),
                2:rgb(179,205,227),
                3:rgb(140,150,198),
                4:rgb(136,86,167),
                5:rgb(129,15,124)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# red
def red3m():
    col_dict={  1:rgb(254,237,160),
                2:rgb(254,178,76),
                3:rgb(240,59,32),        
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def red4m():
    col_dict={  1:rgb(255,255,178),
                2:rgb(254,204,92),
                3:rgb(253,141,60),
                4:rgb(227,26,28)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def red5m():
    col_dict={  1:rgb(255,255,178),
                2:rgb(254,204,92),
                3:rgb(253,141,60),
                4:rgb(240,59,32),
                5:rgb(189,0,38)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

# green
def green3m():
    col_dict={  1:rgb(247,252,185),
                2:rgb(173,221,142),
                3:rgb(49,163,84),        
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def green4m():
    col_dict={  1:rgb(255,255,204),
                2:rgb(194,230,153),
                3:rgb(120,198,121),
                4:rgb(35,132,67)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t

def green5m():
    col_dict={  1:rgb(255,255,204),
                2:rgb(194,230,153),
                3:rgb(120,198,121),
                4:rgb(49,163,84),
                5:rgb(0,104,55)         
                }
    cm_t = ListedColormap([col_dict[x] for x in sorted(col_dict.keys())])
    return cm_t


def __main__():
    C=np.random.rand(500).reshape((20,25))
    S=np.random.rand(500).reshape((20,25))

    def function(s,c):
        return s*2+c
    
    dc = function(S,C)

    fig=plt.figure(figsize=(4,3),dpi=300)
    fig.subplots_adjust(left=0.05,right=0.85,top=0.90,bottom=0.05)
    ax = fig.add_subplot(1,1,1)
    im = plt.imshow(dc, cmap=cm.jet)

    divider = make_axes_localtable(ax)
    cax = divider.append_axes("right", size="2%", pad=0.15)
    cbar = plt.colorbar(im, cax=cax)
    cbar.ax.tick_params()

    savefig('newcolors.jpg')
