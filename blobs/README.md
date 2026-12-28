# Blobs needed for the NUC6i5SYH build

No binary blobs are committed to this repository. The build fetches what it
can from official coreboot submodules and takes the rest from the owner's
own dump.

| Blob | Source | Path expected by coreboot | Size | SHA-256 |
|---|---|---|---|---|
| FSP-M / FSP-S (FSP 2.0, Kaby Lake package) | official submodule `3rdparty/fsp` (Intel FSP repo) | `3rdparty/fsp/KabylakeFspBinPkg/Fsp.fd` | 606208 | `32baa4ca1d167180f889517248ec49dfef513d4ae37ffca7ffbe3e170eebae46` |
| Microcode for CPUID 0x406E3 (Skylake-U) | official submodule `3rdparty/intel-microcode` | `3rdparty/intel-microcode/intel-ucode/06-4e-03` | 106496 | `2bbc1de08a66818f3f30f91e398d4ce0653a0a135954d4b12a9fe24d4da90819` |
| ME | **owner's dump, kept untouched** | not built into the image | 5 MiB-ish | n/a |
| GbE / MAC | **owner's dump, kept untouched** | not built into the image | 8 KiB | n/a |
| EC firmware | **owner's dump, kept untouched** | not built into the image | ? | n/a |
| VBT | not required (libgfxinit, FSP GOP disabled) | — | — | — |
| Descriptor | **owner's dump** (`tools/make_full_image.py`) | — | 4 KiB | n/a |

## Why the Kaby Lake FSP and not the Skylake one

`src/soc/intel/skylake/Kconfig` (26.09):

> Use KabylakeFsp for both Skylake and Kabylake as it supports both.
> SkylakeFsp is FSP 1.1 and therefore incompatible.

`3rdparty/fsp/SkylakeFspBinPkg/FspBin/SkylakeFsp.fd` is present in the
submodule but is FSP 1.1 and is **not** used by current coreboot.

## How to populate the submodules

```bash
cd ~/agent-work/coreboot-nuc/coreboot
git submodule update --init 3rdparty/fsp 3rdparty/blobs 3rdparty/intel-microcode
```

If the shallow superproject refuses to fetch submodule commits, do what this
project did:

```bash
cd 3rdparty/fsp
git init . && git remote add origin https://review.coreboot.org/fsp.git
git fetch --depth 1 origin 98426bfd958eb7397c474ff5d440dc9a1d146215
git checkout FETCH_HEAD
```

(the commit id is what the 26.09 superproject records; `git ls-tree HEAD
3rdparty/fsp` prints it).

## If the owner wants to build without network

Copy these two files into the tree at the paths above and build with
`make`. Both are redistributable under Intel's FSP licence (present in
`3rdparty/fsp/FSP_License.pdf`) and Intel's microcode licence.

## What must NOT be committed

`Fsp.fd`, the microcode file, any `*.rom`, any dump, any extracted region.
`.gitignore` already excludes them.
