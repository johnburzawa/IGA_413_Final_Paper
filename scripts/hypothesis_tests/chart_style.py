"""Shared 1990s statistics-textbook chart style (black and white, serif, boxed, hatched)."""
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
# 1990s statistics-textbook style: black and white, serif type, boxed plot with inward ticks,
# no background rules, series told apart by fill and hatching rather than colour.
plt.rcParams.update({'font.family':'Times New Roman','font.size':10,'axes.linewidth':0.8,'axes.edgecolor':'black',
  'xtick.direction':'in','ytick.direction':'in','xtick.top':True,'ytick.right':True,'xtick.major.size':4,'ytick.major.size':4,
  'xtick.color':'black','ytick.color':'black','hatch.linewidth':0.6,'legend.fancybox':False,
  'legend.edgecolor':'black','legend.framealpha':1})
B=dict(facecolor='white',edgecolor='black',hatch='////')     # series 1
O=dict(facecolor='#8c8c8c',edgecolor='black')                # series 2
A=dict(facecolor='black',edgecolor='black')                  # series 3
SOLO=dict(facecolor='#bdbdbd',edgecolor='black')             # single series
INK='black'
def leg(ax,ncol=2):
    # framed key above the plot, so it never covers a bar; category axis gets no tick marks
    ax.tick_params(axis='y',length=0)
    L=ax.legend(frameon=True,fontsize=8,borderpad=0.5,handlelength=2.2,handleheight=1.0,ncol=ncol,columnspacing=1.5,
                loc='lower center',bbox_to_anchor=(0.5,1.03))
    L.get_frame().set_linewidth(0.6); return L
