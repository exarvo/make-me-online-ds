# PyInstaller build definition. Run on Windows: uv run pyinstaller MakeMeOnline.spec
analysis = Analysis(
    ["src/make_me_online/__main__.py"],
    pathex=["src"],
    datas=[("src/make_me_online/assets/*.ico", "make_me_online/assets")],
    # pystray picks its backend at runtime, so PyInstaller may not detect it.
    hiddenimports=["pystray._win32"],
    # Libraries that the app never uses, left out to keep the .exe small.
    excludes=[
        "PIL",
        "_bz2",
        "_decimal",
        "_elementtree",
        "_hashlib",
        "_lzma",
        "_ssl",
        "_zstd",
        "pyexpat",
        "tkinter",
        "unicodedata",
    ],
    optimize=2,
)

EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="MakeMeOnline",
    icon="assets/icon.ico",
    version="version_info.txt",
    console=False,
    upx=False,
)
