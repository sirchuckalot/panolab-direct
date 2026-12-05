# PMC loopback qualification application

A separately owned, non-deployable L2 consumer of the reusable
[PanoLab Management Core](../../shared/pmc/README.md). It connects the native
32-bit application receive stream directly to the application transmit
stream in the system clock domain. It is only a qualification fixture
keeping both application paths live for vendor implementation. It is not
an Ethernet echo protocol, product application or programming image.

The single application entry point is `qualification.py`. Its manifest
selects the same pinned PMC dependencies and imports the common
[PMC qualification builder](../pmc/README.md). The PMC does not import or
require this project. To run the reusable PMC functional regression using
this project's dependency closure:

```sh
python3 -B shared/source_registry.py run --project projects/pmc_loopback/project.toml -- python3 projects/pmc_loopback/qualification.py test
```

To build the exact application-enabled qualification source fixture:

```sh
python3 -B shared/source_registry.py run --project projects/pmc_loopback/project.toml -- python3 projects/pmc_loopback/qualification.py build --output /repo/build/pmc-loopback-build --icap-fixture
```

The fixture uses synthetic MACs, IDs and logical-slot flash addresses. Never
program it. The [PMC R5 evidence](../pmc/README.md#r5-engineering-evidence--frozen-implementation)
contains the application-enabled routed results and remaining qualification
limits; there is no duplicate PMC source, regression suite or timing report
here.
