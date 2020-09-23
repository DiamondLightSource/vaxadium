"""Console script for vaxadium."""
import argparse
import sys
import vaxadium


def main(experiment_fp, simulation_fp, config_fp, transmission_fp):
    """Console script for vaxadium."""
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
