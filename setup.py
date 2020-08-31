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
from distutils.core import setup, Extension

module1 = Extension('PeB',
    sources=['PeBmodule.c'],
    include_dirs=['/usr/local/include'],
    libraries=['bcm2835'])
    #extra_compile_args=['-std=gnu99']    ) # rimettere commento 
    
setup (name = 'PeB',
	version = '1.0',
	description= 'Pic & Berry',
	author='Andrea Sant',
	url='http://www.serielsrl.it',
	ext_modules=[module1])
