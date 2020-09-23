"""Main module."""
import json

class Vaxadium(object):
    def __init__(self,config_fp):
        self.experiment = None
        self.simulation = None
        with open(config_fp, 'r') as f:
            self.config = json.load(f)
    def addExperiment(self,experiment):
        self.experiment = experiment
    def addSimulation(self,simulation):
        self.simulation = simulation
    def scale(self):
        """
        The main processing instruction
        what does this need to do, and what does it need to do it?

        step 1 - create all the objects we're going to need
        ---------------------------------------------------
        o simulation transmission maps (thin wrapper which opens a nexus file and gets the data)
        o simulation data (thin wrapper on output from g4diffsims in our case)
          - load the data
          - correct for non-ideal detector
            > needs an aximuthal integrator to get incidence angle
            > needs detector thickness, composition, density for mu
          - do an energy integration (nothing else needed) - assumption here is that we can just subtract container sim from sample.
          - correct for solid angle (needs ai)
          - correct for incident photons (divides by intenal number)
        o experiment data (wrapper on i15-1-12345.preprocessedindawn.nxs)
          - load the calibration and make an ai and form the detector correction
          - get the data (recalling that it might be multidimensional and we'll basically apply the same thing to everything)
          - provide canonical chemical formula (but interface so interactive user can override)
            > mehtod to calculate the KM sum
            > method to calculate the sum of the f**2s
            > method to calculate rho
            > method to calculate g0-1



        step 2 - Do the extraction from the simulation
        ----------------------------------------------
        o correct the container simulation for attenuation and subtract from sample simulation [extract_geant4.py:490]
          - needs the simulation transmission maps object
          - needs the _n_ simulations (actually pretty sure we only support 1 container at this stage at this stage)
        o fit a function to the sim data
          - needs a function
          - needs the data from above
          - needs tth, chi, r from the ai above
        o extrapolate fit onto real detector geometry
          - needs instrument ai

        step 3 - pre-process the experimental data
        ------------------------------------------
        o subtract the background scattering from the sample and container scattering
          - data have already been normalised, etc. this is straightforward
        o correct the container data for attenuation in the sample and subtract from the sample scattering
          - needs the experimetnal transmission map object
        o convert to per-atom scattering
          - needs atom number desnity, calc from formula+mass_density -> xraylib -> mols per m3 -> atoms per m3 [run.py:510]

        step 4 - iterate the scaling (climb the mountain)
        -------------------------------------------------
        o keep the attenuation correction close to hand
        o scale the experimental data by the "new" scale factor
        o subtract the per-atom-sim data from the per-atom-exp data
        o correct the result by the attenuation correction and the detector efficiency correction
          - detector correction should be calculated when the ai is made
        o integrate to 1d
          - requires experiment.ai
        o calculate the qsq integral, the k_m sum, alter the gain as required
          - needs density and composition for km (km should be calculated at file parsing)

        step 5 - post-process the scaled data
        -------------------------------------
        o divide by the sum of the square iof the form factors or is that the square of the sum (this should be done when parsing the file)
          - requires composition and q

        step 6 - our love is reciprocal
        -------------------------------
        o define the r-range
        o crop the data at qmax and do the top hat processing
        o lorch FT (s(q) -> h(r) -> g(r) -> d(r)


        












        The same thing, but for the calculation of the maps. This code won't live here but whatever

        step 1 - collect the classes we need


        step 2 - (when does this happpen? - when the file is on disk? you've already wreitten a thing which open the i15-1-12345.nxs file and 
                 spaffs a bunch of stuff into json files. But we need the calibration, and saving that in a json file to just try and parse it
                 sounds like shit to me. So the thing that creates the transmission map needs to know the real calibration, which we'll just
                 open directly from the file. The simultion doesn't need that (in fact, it's better that every simulation is comparable so
                 should not just be done from the file but shiould be done against the same config every time. 
                 so from a zocalo perspective, step 1 is open the file and get the json file, which allows this step and the simulation to
                 take place simulataneously

                 but this _also_ feels like shit

                 why open the file to grab metadata twice in a row

                 i guess we need different things shrug

                 so this opens the file, make an ai from the calibration, and constructs the attenuators, and gets the beam energy and size, 
                 and does it, and saves it in a file how much overlap is there? 

                  

        """
        pass

