"""Console script for vaxadium."""
import argparse
import sys
import vaxadium


def main(experiment_fp, ...):
    """Console script for vaxadium.Transmission from a nxs file."""
    nxs_info = vaxadium.Nexus(experiment_fp)
    tmap = TransmissionMap()
    tmap.calculate(nxs_info)

def transmission_map(beam):
    cap_in = 0.05 # cm
    cap_out = cap_in + 0.001 # cm
    roo2 = 0.5**0.5
    det = Detector({"distance": 234., "pixel_size": (.15, .15), # mm
                    "n_pixels": (2880, 2880),
                    "origin": [305., 305., 234.], # mm
                    "ui": [-roo2, roo2, 0.],
                    "uk": [0., 0., -1.],
                    "thickness": 0.5, # mm
                    "material": "CsI", "density": 4.5}) # g/cm³
    inner = Attenuator({"r_inner": 0., "r_outer": cap_in, "material": "LaB6", "density": 2.25, "beam": beam})
    outer = Attenuator({"r_inner": cap_in, "r_outer": cap_out, "material": "SiO2", "density": 2.5, "beam": beam})

    tmaps = TransmissionMap({"n_pixels": (30, 30)})
    return tmaps.calculate((inner, outer), beam, det)

    transmission = vaxadium.Transmission(transmission_fp)

    experiment = vaxadium.Experiment(experiment_fp, transmission)
    simulation = vaxadium.Simulation(simulations_fp, transmission)

    processor = vaxadium.Processor(config_fp)
    processor.addExperiment(experiment)
    processor.addSimulation(simulation)

    processor.process()

    #probably more stuff here at some point...
    #   file saving?




    return 0


if __name__ == "__main__":
    text = "collects a simulation, data, config, and transmission maps to scale data and make a PDF"

    parser = argparse.ArgumentParser(description = text)
    parser.add_argument("-s","--simulation",
                        type=str,
                        required=True,
                        dest = 'simulation_fp',
                        help="filepath to simulation nxs file")
    parser.add_argument("-e","--experimental",
                        type=str,
                        required=True,
                        dest = 'experiment_fp',
                        help="filepath to experiment nxs file")
    parser.add_argument("-c","--config",
                        type=str,
                        required=True,
                        dest = 'config_fp',
                        help="filepath to config json file"),
    parser.add_argument("-t","--transmission",
                        type=str,
                        required=True,
                        dest = 'transmission_fp',
                        help="filepath to transmission maps nxs file")

    args = parser.parse_args()

    sys.exit(main(args.experiment_fp, args.simulation_fp, args.config_fp, args.transmission_fp))# pragma: no cover
