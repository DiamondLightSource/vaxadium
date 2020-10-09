import numpy as np

def n_rotated_exponentials(tth_chi_r,bkg,power,*args):
    tth,chi,r = tth_chi_r
    x = r*np.cos(chi)
    y = r*np.sin(chi)
    chi_dependence = np.power(tth,power) * (np.sin(chi) + 1 * (r==0)) # forces middle pixel to be 1 rather than 0. this is ...
    arr = np.ones_like(x) * bkg                                       # important to avoid spurious fitting
    for i in range(len(args)//3):
        a = args[3*i]*np.exp(-(args[3*i+1]*x**2 + args[3*i+2]*y**2))
        if i == 0: 
            arr += np.square(chi_dependence) * a
        else:
            arr += a
    return arr.ravel()
