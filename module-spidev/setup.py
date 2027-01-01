from setuptools import setup, Extension

# PeB 3.1 — port spidev: non serve piu' la libreria bcm2835,
# solo pthread (gia' in libc) e gli header del kernel (linux-libc-dev).
#
# -funsigned-char: su ARM (il Raspberry Pi) 'char' e' unsigned per default;
# il modulo originale PeBmodule.c si basa su questa semantia (criptazione,
# CRC, comandi 0xB800|byte). Lo rendiamo esplicito cosi' il comportamento
# e' identico su qualsiasi piattaforma di compilazione.
module1 = Extension(
    'PeB',
    sources=['PeBmodule_spidev.c'],
    libraries=['pthread'],
    extra_compile_args=['-funsigned-char'],
)

setup(
    name='peb-project',
    version='3.1.3',
    description='Modulo RFM12B via /dev/spidev0.1 + gpiochip (senza root, senza bcm2835)',
    author='Andrea Sant',
    ext_modules=[module1],
)
