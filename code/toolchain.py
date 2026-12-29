"""Compile the programs of this package with the caller's compiler, flags and libraries.

Command line: toolchain.py PROGRAM OUTPUT [--sanitize]
CXX, CPPFLAGS, CXXFLAGS, LDFLAGS and LDLIBS have their usual meaning. The defaults suit a Linux system with development packages.
"""
import os, shlex, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODEC = ('-DVARIANT="variants/density.hpp"',)
PROGRAMS = {
    'study': ('code/bench/chunkio.cpp', CODEC),
    'envelope': ('code/bench/chunkio.cpp', (*CODEC, '-DDENSITY_FULL_BRACKET')),
    'integers': ('code/bench/tests/integers.cpp', ()),
    'density': ('code/bench/tests/density.cpp', ()),
    'credit_audit': ('code/credit_audit.cpp', ()),
    'inverse_probes': ('code/inverse_probes.cpp', ()),
    'mixture_experiment': ('code/mixture_experiment.cpp', ()),
    'libraries': ('checks/libraries.cpp', ()),
    'mechanism': ('checks/mechanism.cpp', ()),
    'worked_example': ('checks/worked_example.cpp', ()),
}


def words(name, default=''):
    return shlex.split(os.environ.get(name) or default)


def command(program, output, sanitize=False):
    source, defines = PROGRAMS[program]
    mode = ['-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer'] if sanitize else ['-O3', '-DNDEBUG']
    return [*words('CXX', 'c++'), '-std=c++20', *mode, '-pthread', '-Wall', '-Wextra', *words('CXXFLAGS'), *defines, '-I' + str(ROOT / 'code/bench'),
            *words('CPPFLAGS'), str(ROOT / source), '-o', str(output), *words('LDFLAGS'), *words('LDLIBS', '-lzstd -llzma -llz4 -lz')]


def build(program, output, sanitize=False):
    output = Path(output)
    if output.exists():
        raise SystemExit(f'{output} exists')
    run = subprocess.run(command(program, output, sanitize), capture_output=True, text=True)
    if run.returncode or not output.is_file():
        raise RuntimeError(f'cannot compile {program}\n{run.stderr[-4000:]}')
    return output


if __name__ == '__main__':
    options = [a for a in sys.argv[1:] if a != '--sanitize']
    if len(options) != 2 or options[0] not in PROGRAMS:
        sys.exit(__doc__ + 'Programs: ' + ' '.join(PROGRAMS))
    print(build(*options, sanitize='--sanitize' in sys.argv))
