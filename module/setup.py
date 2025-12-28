#!/usr/bin/evn python
'''
 *usare: python setup.py build
 *       python setup.py install
 *       
 *   python setup.py sdist   questo crea un file con dentro i sorgenti (trovo in dist)
 *
 *   python setup.py bdist_wininst
 *   python setup.py bdist_rpm
 *  python setup.py bdist_dumb  usare questo per inviare solo necessario (trovo in dist)
 *
'''     
from setuptools import setup, Extension

# Definiamo i due moduli
modules = [
    Extension('PeB', sources=['PeBmodule.c'], libraries=['bcm2835']),
    Extension('spidev', sources=['spidev_module.c'])
]

setup(
    name='PeB_Project',
    version='3.0',
    description='Interfaccia SPI per Raspberry Pi su Trixie',
    author='Andrea Sant',
    ext_modules=modules,
)