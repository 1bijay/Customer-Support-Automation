import os
from pathlib import Path

# Config loads .env from the working directory. Always start at the project root
# so Cursor and other hosts can launch this module from another folder.
os.chdir(Path(__file__).resolve().parent.parent)

from mcp_server.server import main

if __name__ == "__main__":
    main()
