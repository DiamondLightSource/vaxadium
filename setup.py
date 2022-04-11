#!/usr/bin/env python

"""The setup script."""

from setuptools import setup, find_packages

with open('README.rst') as readme_file:
    readme = readme_file.read()

with open('HISTORY.rst') as history_file:
    history = history_file.read()

requirements = [ ]

setup_requirements = ['pytest-runner', ]

test_requirements = ['pytest>=3', ]

setup(
    author="Dean S. Keeble",
    author_email='dean.keeble@diamond.ac.uk',
    python_requires='>=3.5',
    classifiers=[
        'Development Status :: 2 - Pre-Alpha',
        'Intended Audience :: Developers',
        'License :: OSI Approved :: BSD License',
        'Natural Language :: English',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.5',
        'Programming Language :: Python :: 3.6',
        'Programming Language :: Python :: 3.7',
        'Programming Language :: Python :: 3.8',
    ],
    description="Vaxadium uses simulations to normalise x-ray scattering data. ",
    entry_points={
        'console_scripts': [
            'vaxadium.macros =vaxadium.cli_macros:main',
            'vaxadium.dls =vaxadium.cli_dls:main',
            'vaxadium.atom_density =vaxadiu,cli_density:main'
        ],
    },
    install_requires=requirements,
    license="BSD license",
    long_description=readme + '\n\n' + history,
    include_package_data=True,
    keywords='vaxadium',
    name='vaxadium',
    packages=find_packages(include=['vaxadium', 'vaxadium.*']),
    setup_requires=setup_requirements,
    test_suite='tests',
    tests_require=test_requirements,
    url='https://github.com/fer45166/vaxadium',
    version='0.1.0',
    zip_safe=False,
)
