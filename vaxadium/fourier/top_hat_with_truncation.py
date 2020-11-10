'''
Created on 14 May 2019

@author: Timothy Spain, timothy.spain@diamond.ac.uk
'''

import numpy as np
from vaxadium.fourier import XPDFFT

def top_hat_with_truncation(q, f, q_width, q_truncation, number_density, r, r_min, g0_minus_1):
    # Initial truncation: Q_t + 2* Q_w
    trunc1 = q_truncation + 2 * q_width
    itrunc = np.searchsorted(q, trunc1)

    q_trunc = q[:itrunc]
    f_trunc = f[:itrunc]

    #f_tophat = XPDFFT.topHatConvolutionSubtraction(q_trunc, f_trunc, q_width)
    f_tophat = XPDFFT.topHatConvolutionSubtraction(q, f, q_width)

    #f_topped = f_trunc - f_tophat # this is th_Dprimedofq in the orginal code,
    f_topped = f - f_tophat # this is th_Dprimedofq in the orginal code,

    #d_topped = XPDFFT.FT_qtor(q_trunc,f_topped,number_density,r)
    d_topped = XPDFFT.FT_qtor(q,f_topped,number_density,r)

    fqt = 3*np.power(q_width*r,-3)*(np.sin(q_width*r)-q_width*r*np.cos(q_width*r))

    br_topped = -d_topped*fqt/(1-fqt)
    br_topped[r<r_min] = d_topped[r<r_min]+g0_minus_1

    bq_topped = XPDFFT.FT_rtoq(r,br_topped,number_density,q_trunc)

    sofq = f_topped-bq_topped
    """
    # S(0) probably equals nan or something.
    obj.th_sofq[0] = 0
    obj.th_sofq[0] = obj.th_sofq[1]
    ########################################################## ORIGINANL CODE
    # FT D'(Q) to make d(r)
    obj.th_dofr = XPDFFT.FT_qtor(obj.Q,obj.th_Dprimedofq,\
                                                obj.number_density,r)
    # Need to know the following twice for the following equation
    fqt = 3*np.power(tophatwidth*r,-3)*(np.sin(tophatwidth*r)-\
                                        tophatwidth*r*np.cos(tophatwidth*r))
    # see? told you. calculate b(r)
    obj.th_bofr = -obj.th_dofr*fqt/(1-fqt)
    # and set b(r) to be d(r)+g0_minus_1 at r < r_min
    obj.th_bofr[r<r_min] = obj.th_dofr[r<r_min]+obj.g0_minus_1
    # FT b(r) back to real-space to make B(Q)
    obj.th_Bofq = XPDFFT.FT_rtoq(r,obj.th_bofr,obj.number_density,obj.Q)
    # S(Q) now equals D'(Q)-B(Q)
    obj.th_sofq = obj.th_Dprimedofq-obj.th_Bofq
    # S(0) probably equals nan or something.
    obj.th_sofq[0] = 0
    obj.th_sofq[0] = obj.th_sofq[1]
    """






    itrunc = np.searchsorted(q, q_truncation)
    q_trunc = q[:itrunc]
    sofq_trunc = sofq[:itrunc]

    return (q_trunc, sofq_trunc)
