"""Console script for vaxadium.macro"""
import argparse
import sys
from pathlib import Path

from vaxadium.g4diffsim.macro_maker import MacroMaker

def main_macro_maker(nxxpdf_fp, output_fp):
    """
    Console script for vaxadium.macro
    This creates a macro file suitable for launching g4diffsim from an 
    nxxpdf nexus file.
    """
    return 0

def main():
    text = "extract the relevant information from an nxxpdf nexus file and creates a mac file for g4diffsim"

    parser = argparse.ArgumentParser(description = text)
    parser.add_argument("-n","--nxxpdf_nexus_file_path",
                        type=str,
                        required=True,
                        dest = 'nxxpdf_fp',
                        help="filepath to nxxpdf  nxs file")
    parser.add_argument("-o","--output_file_path",
                        type=str,
                        required=True,
                        dest = 'output_fp',
                        help="Location to save the resulting macro file")

    args = parser.parse_args()
    nxxpdf_fp = Path(args.nxxpdf_fp).absolute()
    output_fp = Path(args.output_fp).absolute()
    macro_maker = MacroMaker()
    macro_maker.make(nxxpdf_fp, output_fp)

if __name__ == "__main__":
    sys.exit(main()) #pragma: no cover
