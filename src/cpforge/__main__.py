import sys

if sys.argv[1:] == ["--version"]:  # answered before the command line is built
    from . import __version__
    print(f"cpforge {__version__}")
    sys.exit(0)

from .cli import main

sys.exit(main())
