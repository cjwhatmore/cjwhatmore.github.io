"""PHGN 311: Cahn-Hilliard equation, constant mobility M=1.
Run: python cahn_hilliard.py. Requires numpy, scipy, matplotlib.
Cell-centered finite differences, FFT (periodic) or DCT (no flux).
All dimensions and times are nondimensional. No measured data used.
"""
from pathlib import Path
import csv
import numpy as np
from scipy.fft import fftn, ifftn, dctn, idctn
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent / 'plots'
OUT.mkdir(exist_ok=True)
EPS = 1.0
S = 2.0  # linear stabilization; not a physical parameter

def solve(u0, L, bc, times, dt=0.2, eps=EPS):
    """Return snapshots and [time, mean, energy density] at every time step."""
    u = np.array(u0, dtype=float)
    dx = L / u.shape[0]
    if bc == 'periodic':
        forward = lambda a: fftn(a, norm='ortho')
        inverse = lambda a: ifftn(a, norm='ortho').real
        modes = [4*np.sin(np.pi*np.fft.fftfreq(n))**2/dx**2 for n in u.shape]
    elif bc == 'no_flux':
        forward = lambda a: dctn(a, type=2, norm='ortho')
        inverse = lambda a: idctn(a, type=2, norm='ortho')
        modes = [4*np.sin(np.pi*np.arange(n)/(2*n))**2/dx**2 for n in u.shape]
    else:
        raise ValueError('Unknown boundary condition')
    # q = eigenvalues of the negative discrete Laplacian
    q = sum(v.reshape(tuple(len(v) if i == j else 1 for i in range(u.ndim)))
            for j, v in enumerate(modes))
    den = 1 + dt*q*(S + eps**2*q)
    steps = {int(round(t/dt)): t for t in times}
    if any(abs(k*dt-t)>1e-9 for k,t in steps.items()):
        raise ValueError('Snapshot times must be multiples of dt')
    snapshots, history = {}, []
    uh = forward(u)
    for n in range(max(steps)+1):
        if n in steps:
            snapshots[steps[n]] = u.copy()
        energy = np.mean((u*u-1)**2/4) + eps**2/2*np.sum(q*abs(uh)**2)/u.size
        history.append((n*dt, u.mean(), energy))
        if n == max(steps):
            break
        # (u_new-u)/dt = Lap[f(u)+S*(u_new-u)-eps^2*Lap(u_new)]
        uh = (uh - dt*q*forward(u**3-u-S*u))/den
        u = inverse(uh)
    return snapshots, np.array(history)

def save(fig, name):
    fig.savefig(OUT / (name+'.png'), dpi=180, bbox_inches='tight')
    plt.close(fig)

def plot_maps(snapshots, L, title, name):
    fig, axes = plt.subplots(1,len(snapshots),figsize=(13,3.2),layout='constrained')
    for ax,(t,u) in zip(axes,snapshots.items()):
        im=ax.imshow(u, origin='lower', extent=(0,L,0,L), cmap='RdBu_r',vmin=-1,vmax=1)
        ax.set_title(f't = {t:g}'); ax.set_xlabel('x'); ax.set_ylabel('y')
    fig.colorbar(im,ax=axes,shrink=.75,label='Composition u')
    fig.suptitle(title); save(fig,name)

def main():
    plt.rcParams.update({'font.size':10, 'axes.spines.top':False, 'axes.spines.right':False})
    N,L=128,64.0
    rng=np.random.default_rng(311)
    noise=rng.normal(0,0.05,(N,N)); noise-=noise.mean()
    times=[0,20,60,150,300]
    cases=[('A_periodic_balanced',noise,'periodic','A: Periodic, mean = 0'),
           ('B_no_flux_balanced',noise,'no_flux','B: No flux, mean = 0'),
           ('C_periodic_offcritical',noise+0.4,'periodic','C: Periodic, mean = 0.4')]
    histories={}; snapshots_all={}
    for name,u,bc,title in cases:
        snaps,h=solve(u,L,bc,times)
        histories[name]=h; snapshots_all[name]=snaps
        plot_maps(snaps,L,title,name)
        print(name, 'energy:',h[0,2], '->', h[-1,2], 'mean drift:',np.max(abs(h[:,1]-h[0,1])),flush=True)
    # 1D equilibrium kink and localized pulse on a stable background
    L1=40.; x=(np.arange(512)+.5)*L1/512-L1/2
    kink=np.tanh(x/(np.sqrt(2)*EPS)); pulse=1-.4*np.exp(-x*x/2)
    times1=[0,5,20,80]
    fig,axes=plt.subplots(1,2,figsize=(10,3.5),layout='constrained')
    for ax,(name,u,title) in zip(axes,[('D_kink',kink,'D: Stationary interface'),('E_pulse',pulse,'E: Localized depression')]):
        snaps,h=solve(u,L1,'no_flux',times1,dt=.1)
        histories[name]=h; snapshots_all[name]=snaps
        for t,v in snaps.items(): ax.plot(x,v,label=f't = {t:g}')
        ax.set(xlabel='x',ylabel='u',title=title); ax.legend(fontsize=8); ax.grid(alpha=.2)
        print(name,'max profile change:',np.max(abs(snaps[80]-u)),'min/max final:',snaps[80].min(),snaps[80].max(),flush=True)
    save(fig,'D_E_solitary_wave_search')
    # Free energy and mass conservation for all cases
    fig,axes=plt.subplots(1,2,figsize=(10,3.6),layout='constrained')
    for name,h in histories.items():
        axes[0].plot(h[:,0],h[:,2],label=name[0]); axes[1].plot(h[:,0],h[:,1]-h[0,1],label=name[0])
    axes[0].set(xlabel='t',ylabel='Free energy / volume',title='Energy dissipation')
    axes[1].set(xlabel='t',ylabel='Mean u - initial mean u',title='Composition conservation')
    for ax in axes: ax.legend(ncol=2); ax.grid(alpha=.2)
    save(fig,'F_diagnostics')
    # Small-amplitude Fourier mode: compare continuum and discrete growth rates.
    # Choose k = 2*pi*4/40, in the unstable band for mean zero.
    n=256; Lm=40.; xm=(np.arange(n)+.5)*Lm/n; k=2*np.pi*4/Lm
    mode=np.cos(k*xm); initial=1e-5*mode
    sigma=k*k*(1-EPS**2*k*k)
    fig,ax=plt.subplots(figsize=(6,3.6),layout='constrained')
    validation=[]
    for dt in [.2,.1,.05]:
        tlist=list(np.arange(0,10.01,1))
        snaps,_=solve(initial,Lm,'periodic',tlist,dt=dt)
        amp=np.array([2*np.mean(v*mode) for v in snaps.values()])
        measured=np.polyfit(tlist,np.log(amp/amp[0]),1)[0]
        validation.append((dt,measured,sigma))
        ax.plot(tlist,amp/amp[0],'o-',ms=3,label=f'dt = {dt:g}')
    ax.plot(tlist,np.exp(sigma*np.array(tlist)),'k--',label='Continuum theory')
    ax.set(xlabel='t',ylabel='Amplitude / initial amplitude',title='Linear instability validation'); ax.legend(); ax.grid(alpha=.2)
    save(fig,'G_linear_validation')
    with open(OUT/'diagnostics.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow(['case','time','mean_u','energy_density'])
        for name,h in histories.items(): w.writerows((name,*row) for row in h)
    with open(OUT/'summary.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow(['case','initial_mean','initial_energy','final_energy','max_mean_drift','max_step_energy_increase','max_profile_change','final_min','final_max'])
        for name,h in histories.items():
            snaps=snapshots_all[name]; a=next(iter(snaps.values())); b=list(snaps.values())[-1]
            w.writerow([name,h[0,1],h[0,2],h[-1,2],np.max(abs(h[:,1]-h[0,1])),max(0,np.max(np.diff(h[:,2]))),np.max(abs(b-a)),b.min(),b.max()])
    with open(OUT/'validation.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow(['dt','measured_growth_rate','continuum_growth_rate']); w.writerows(validation)
    print('Validation:',validation)

if __name__=='__main__': main()
