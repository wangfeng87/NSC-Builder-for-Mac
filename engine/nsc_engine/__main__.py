"""NSC Builder for Mac processing engine."""

import os
import sys

# When frozen with PyInstaller the package is inside _internal.
import nsc_engine
from nsc_engine.protocol import main

# Add vendor source to Python path so upstream squirrel can import its
# modules.  In the frozen layout the vendor tree is under _internal.
_internal = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir)
_vendor_ztools = os.path.join(_internal, "Vendor", "NSCBuilder", "py", "ztools")
if os.path.isdir(_vendor_ztools):
    sys.path.insert(0, _vendor_ztools)
else:
    # In development (non-frozen) use the repository layout.
    _repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _vendor_ztools = os.path.join(_repo, "Vendor", "NSCBuilder", "py", "ztools")
    if os.path.isdir(_vendor_ztools):
        sys.path.insert(0, _vendor_ztools)

raise SystemExit(main())
