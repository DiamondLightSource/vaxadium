"""Console script for vaxadium.macro"""
import argparse
import sys
from pathlib import Path
#import logging
#from vaxadium.logging import add_logging_handlers
#add_logging_handlers()
from vaxadium.io.nxxpdf_nexus_reader import NxxpdfNexusReader
from vaxadium.io import nexus_serializer, SERIALIZERS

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

    nxs = NxxpdfNexusReader()
    nxs.read(nxxpdf_fp)
    macros = nexus_serializer.serialize(nxs, SERIALIZERS.G4DIFFSIM)
    lines = [line for macro in macros for line in macro.echo()]

    with open(output_fp, 'w') as f:
        f.write('\n'.join(lines))


if __name__ == "__main__":
    sys.exit(main()) #pragma: no cover
