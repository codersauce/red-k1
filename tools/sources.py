#!/usr/bin/env python3
"""Build native C sources from checksum-pinned archives. Cargo is not needed."""

import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CACHE = Path(".cache/sources")
LIBS = Path("libs")


def archive_name(dep):
    ext = ".tar.gz" if "repository" in dep else ".crate"
    return dep["name"] + "-" + dep["version"] + ext


def source(dep):
    name = dep["name"]
    prefix = name + "-" + dep["version"]
    digest = dep["checksum"]
    out = CACHE / digest[:16] / prefix
    if (out / ".extracted").exists():
        return out
    archive = archive_name(dep)
    candidates = [CACHE / archive]
    if "repository" in dep:
        # Blood's name on crates.io belongs to a different parser.
        url = f"https://codeload.github.com/{dep['repository']}/tar.gz/{dep['version']}"
    else:
        url = f"https://static.crates.io/crates/{name}/{archive}"
        local = Path(os.getenv("CARGO_HOME", Path.home() / ".cargo")) / "registry/cache"
        candidates.extend(local.glob("*/" + archive))
    for path in candidates:
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            data = path.read_bytes()
            break
    else:
        data = subprocess.check_output(["curl", "-fsSL", "--retry", "3", url])
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Checksum mismatch for " + prefix)
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / archive).write_bytes(data)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar:
            if not member.isfile():
                continue
            parts = Path(member.name).parts
            if parts[0] != prefix or ".." in parts:
                raise ValueError("Invalid archive path " + member.name)
            dst = out.joinpath(*parts[1:])
            dst.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as src, dst.open("wb") as target:
                shutil.copyfileobj(src, target)
    (out / ".extracted").touch()
    return out


def compile_c(unit):
    file, args, tag = unit
    compiler = os.environ.get("CC", "cc")
    target = f"{compiler}:{os.environ.get('MACOSX_DEPLOYMENT_TARGET')}:{args}"
    cache_key = hashlib.sha256((str(file) + target).encode()).hexdigest()[:12]
    obj = CACHE / f"{tag}-{file.stem}-{cache_key}.o"
    if not obj.exists() or obj.stat().st_mtime < file.stat().st_mtime:
        tmp = obj.with_suffix(".tmp")
        subprocess.run(
            [
                compiler,
                "-std=gnu11",
                "-O2",
                "-w",
                "-c",
                str(file),
                *args,
                "-o",
                str(tmp),
            ],
            check=True,
        )
        tmp.replace(obj)
    return obj


def build(units, archive):
    with ThreadPoolExecutor(max_workers=min(os.cpu_count() or 1, 6)) as pool:
        objects = list(pool.map(compile_c, units))
    fresh = LIBS / (archive + ".tmp.a")
    fresh.unlink(missing_ok=True)
    subprocess.run(
        [os.environ.get("AR", "ar"), "rcs", str(fresh), *map(str, objects)], check=True
    )
    fresh.replace(LIBS / (archive + ".a"))


def main():
    LIBS.mkdir(exist_ok=True)
    deps = json.loads(Path("vendor/sources.json").read_text())
    trees = []
    pixels = []
    for dep in deps:
        name = dep["name"]
        path = source(dep)
        if name == "lua-src":
            lua = path / "lua-5.5.1"
            flags = (
                []
                if os.environ.get("RED_K1_TARGET") == "windows"
                else ["-DLUA_USE_POSIX"]
            )
            units = [
                (src, flags, "lua")
                for src in sorted(lua.glob("*.c"))
                if src.name not in ("lua.c", "luac.c")
            ]
            build(units, "liblua")
            for header in lua.glob("*.h"):
                shutil.copyfile(header, LIBS / header.name)
        elif name == "miniz":
            # Static linkage, PNG encoder only. Disabling inflate also
            # excludes the archive reader and writer.
            (LIBS / "miniz_export.h").write_text("#define MINIZ_EXPORT\n")
            flags = [
                "-I" + str(LIBS),
                "-DMINIZ_NO_STDIO",
                "-DMINIZ_NO_TIME",
                "-DMINIZ_NO_INFLATE_APIS",
                "-DMINIZ_NO_ZLIB_APIS",
            ]
            for unit in ("miniz.c", "miniz_tdef.c"):
                pixels.append((path / unit, flags, "miniz"))
        elif name == "wuffs-mirror-release-c":
            # Use only Red's three formats and their compression dependencies.
            modules = "BASE ADLER32 CRC32 DEFLATE GIF JPEG LZW PNG ZLIB"
            flags = [
                "-DWUFFS_IMPLEMENTATION",
                "-DWUFFS_CONFIG__ENABLE_DROP_IN_REPLACEMENT__STB",
                "-DSTBI_NO_STDIO",
                "-DWUFFS_CONFIG__MODULES",
                *["-DWUFFS_CONFIG__MODULE__" + m for m in modules.split()],
            ]
            pixels.append((path / "release/c/wuffs-v0.4.c", flags, "wuffs"))
        elif name == "tree-sitter":
            trees.append(
                (
                    path / "src/lib.c",
                    ["-I" + str(path / "include"), "-I" + str(path / "src")],
                    "trees",
                )
            )
        else:
            for parser in sorted(path.rglob("parser.c")):
                include = ["-I" + str(parser.parent)]
                trees.append((parser, include, name))
                scanner = parser.with_name("scanner.c")
                if scanner.exists():
                    trees.append((scanner, include, name))
    build(trees, "libtrees")
    build(pixels, "libpixels")


if __name__ == "__main__":
    main()
