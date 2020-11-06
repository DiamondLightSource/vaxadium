"""
from vaxadium.io.nxxpdf_nexus_reader import NxxpdfNexusReader
from vaxadium.io.serializers import NexusSerializer

nexus_serializer = NexusSerializer()

class MacroMaker():
    def __init__(self):
        raise NotImplementedError
        self.nxxpdf = ''
        self.output = ''
        self._nxs = NxxpdfNexusReader()
        self.macros = []
    def _read(self, nxxpdf_fp):
        self._nxs.read(nxxpdf_fp)
    def _make(self):
        self.macros = nexus_serializer.serialize(self._nxs,'g4diffsim')
    def echo(self):
        for mac in self.macros:
            print('\n'.join(mac.echo()))
    def _write(self, output_fp):
        with open(output_fp, 'w') as f:
            for mac in self.macros:
                f.write('\n'.join(mac.echo()))

    def make(self,nxxpdf_fp, output_fp):
        self._read(nxxpdf_fp)
        self._make()
        self._write(output_fp)

"""
def save_macro_file(macros, filepath):
    with open(filepath, 'w') as f:
        for macro in macros:
            f.write('\n'.join(macro.echo()))
