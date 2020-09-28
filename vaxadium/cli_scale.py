"""Console script for vaxadium."""
import argparse
import sys
import vaxadium


def main():
    """Console script for vaxadium."""
    text = "collects a simulation, data, and config, and scales the data"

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

    args = parser.parse_args()
    
    scaler = vaxadium.Scaler(
            args.experiment_fp,
            args.simulations_fp, 
            args.config_fp
            )

    scaler.prepare()
    scaler.scale()

    return 0


if __name__ == "__main__":
    sys.exit(main()) # pragma: no cover
