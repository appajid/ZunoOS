#!/usr/bin/env python3
"""Prepare the device tree for the RC2 ARM64 UEFI QEMU profile with RTC wake."""
import argparse
from pathlib import Path
import subprocess
import tempfile

MACHINE = 'virt,acpi=off'
MEMORY_MIB = '1024'
CPUS = '2'


def prepare_dtb(destination):
    """Hand PL031 to Linux via AMBA while keeping the stock UEFI boot chain."""
    with tempfile.TemporaryDirectory(prefix='.zuno-arm64-dtb-', dir=destination.parent) as temporary:
        tree = Path(temporary) / 'virt.dtb'
        subprocess.run([
            'qemu-system-aarch64', '-machine', f'{MACHINE},dumpdtb={tree}',
            '-accel', 'hvf', '-cpu', 'host', '-m', MEMORY_MIB, '-smp', CPUS,
            '-nic', 'none', '-display', 'none', '-vga', 'none', '-monitor', 'none', '-serial', 'null',
        ], check=True)
        nodes = subprocess.check_output(['fdtget', '-l', str(tree), '/'], text=True).splitlines()
        (rtc,) = [f'/{node}' for node in nodes if node.startswith('pl031@')]
        original = subprocess.check_output(['fdtget', '-t', 's', str(tree), rtc, 'compatible'],
                                           text=True).split()
        if original != ['arm,pl031', 'arm,primecell']:
            raise ValueError(f'Unexpected QEMU PL031 binding: {original}')
        # EDK2 claims arm,pl031. Linux's AMBA bus probes the actual PrimeCell ID.
        subprocess.run(['fdtput', '-t', 's', str(tree), rtc, 'compatible', 'arm,primecell'], check=True)
        with destination.open('xb') as output:
            output.write(tree.read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dtb', type=Path, help='Path for the new QEMU device tree file')
    args = parser.parse_args()
    prepare_dtb(args.dtb.resolve())
