# Toolchains

RCS needs a cross toolchain per target. The pTOS repository has the full,
tested instructions, including installing without sudo:
<https://github.com/kelihlodversson/pTOS/blob/master/.claude/skills/toolchain-install/SKILL.md>

## m68k (Atari TOS, EmuTOS and pTOS)

The `m68k-atari-mintelf-` toolchain. It links a hybrid executable: a GEMDOS PRG
that is also an ELF, so the same file loads on real TOS, EmuTOS and pTOS.

Ubuntu (this is what CI does):

    sudo add-apt-repository -y ppa:vriviere/mintelf
    sudo apt-get update
    sudo apt-get install -y cross-mintelf-essential

macOS: Thorsten Otto's archives from <https://tho-otto.m68k.eu/crossmint.php>
(`binutils-*-mintelf-*-bin-macos`, `gcc-*-mintelf-*-bin-macos` and
`mintlib-*-mintelf-*-dev`), extracted into `/opt/cross-mint`, then:

    export PATH=/opt/cross-mint/bin:$PATH

libcmini's configuration also needs Python 3 and kconfiglib:

    pip3 install kconfiglib

## ARM (pTOS)

    sudo apt-get install -y gcc-arm-none-eabi       # Ubuntu
    brew install gcc-arm-embedded                   # macOS

`make arm` builds libcmini and gemlib for ARM from the submodules and links
`build/arm/RCS.PRG`. It needs kconfiglib, as the m68k build does.

## x32 (pTOS with libaes)

Use the pTOS x32 SDK and initialize the pTOS submodules. Build pTOS with
the external desktop enabled. The x32 RCS target uses the matching shared
pt/libc headers, CRT and runtime.

    make -C /path/to/pTOS pc-x86_64-desktop_defconfig
    make -C /path/to/pTOS -j4 all x32-vdi
    make -j4 x32 PTOS=/path/to/pTOS

`X32_CROSS_COMPILE` selects the SDK prefix and defaults to
`x86_64-unknown-ptos-elfx32-`. `X32_CC` and `X32_OBJCOPY` override the
compiler and objcopy. The pTOS build must provide `obj/pt-libc-build`,
`obj/libaes/libaes.so`, `obj/gemlib/libgem.a` and
`obj/x32/libptos-vdi.a`.

Copy `build/x32/RCS.PRG`, `RCS.RSC`, `RCSLOW.RSC` and the two `.DFN` files
into one folder on the guest drive. Install the pTOS build's
`obj/ldso/runtime/GEMSYS` directory on that drive. Launch RCS from EmuDesk.
The ELF interpreter is `/GEMSYS/LIB/X32/LD.SO`; AES calls resolve to
`libaes.so` and the shared CRT uses `libc.so`.

The application uses the same GEMlib headers and AES APIs as the other
targets. The VDI wrappers use GEMlib's portable parameter marshalling. A
small adapter converts its control words to pTOS's typed native VDI layout;
objcopy gives the native archive's `vdi` entry a private name so both
bindings can coexist. Resource disk conversion is the existing `rcsdisk.c`
code, including native structure alignment and big-endian image words.

The GUI regression uses the same pTOS build's desktop test harness (its
`pc-x86_64-desktop-tests_defconfig`). It requires QEMU, OVMF, mtools and dosfstools:

    make -C /path/to/pTOS pc-x86_64-desktop-tests_defconfig
    make -C /path/to/pTOS -j4 all x32-desktop-test x32-vdi
    python3 tests/emulator/x32.py --ptos /path/to/pTOS \
        --ovmf-code /path/to/OVMF_CODE_4M.fd --ovmf-vars /path/to/OVMF_VARS_4M.fd

It opens RCS.RSC, compares a saved copy byte for byte with the ARM golden
output, deletes its menu tree, saves and reloads the result, and checks
clean process exit and the saved resource's tree/object counts. Screenshots,
serial logs and saved resources are kept in `build/emulator/x32`.
