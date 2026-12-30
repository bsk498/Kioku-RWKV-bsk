# Stand-in for Kioku's package in the tests: kioku.custom is the kit's own
# folder (two levels up from here).
import os

__path__.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
