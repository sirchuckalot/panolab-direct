# Virtual I/O exploration

Planning / Draft revision 2. December 14, 2026 discussion capture. Candidate directions and checks are open for review.

## Motivation and candidate direction

Discuss application-facing display, input/HID, block storage and audio independently of any first G2 application. Define behavior at the peripheral boundary and compare native peripherals with host-backed implementations. Reuse generated LiteX metadata and existing drivers. LiteScope is optional instrumentation.

## Findings and alternatives

- The [Virtual I/O architecture](../../PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) separates app semantics from transport and host presentation. The December 14 peer review found that a useful endpoint also needs explicit ordering, backpressure, reset and failure behavior. Candidate examples are frame updates, input release on disconnect, block write completion and audio underrun behavior. These are review questions, with no selected contract.
- Compare host display/HID/block/audio services with native board peripherals and simulation models. An app may mix them. Existing [LiteScope](https://github.com/enjoy-digital/litescope/tree/b28dcccea1009fa983684cabd55e61e4082d53a1) can help debug behavior without becoming the data path.

### G2 physical USB exploration

The separate microcoded USB host project archive supplied to this ChatGPT project contains `pano-g2-microcoded-usb-host-development/specs/USB_HOST_MICROARCHITECTURE_v1_0_FINAL.txt` (SHA-256 `ee0a6c7fb1461355c3a5d45293d1e243dcddf8715e9515f0d89e77fd8da7ea1e`), verified by ChatGPT directly in `pano-g2-microcoded-usb-host-development.zip`. Its scope is architecture and microarchitecture only; RTL, microcode, assembler, testbench and physical implementation are excluded. ChatGPT independently rechecked the member hash and directly inspected §0.1, which assigns enumeration, configuration, scheduling, recovery, HID and mass storage to the microprogram. RTL is bounded to physical signaling, packet and handshake handling, CRC and timing. The reviewed baseline is Single-TT with no mandatory composite support. The parent constraints v1.4 and implementation architecture v0.4 are in the same archive. Recover and reconcile the authoritative project inputs before proposing execution; the archive is not copied into this repository. The [Anchor directive](../../PANOLAB_ANCHOR_PRODUCT_FINALIZATION_DIRECTIVE.txt) independently references a microcoded USB host, but does not identify that archived specification.

Study the G2 ULPI and onboard hub boundary separately from application HID/block services. The prior review identified the need for local high-speed split scheduling for FS/LS devices behind a high-speed transaction translator. Pinned [LiteX OHCI](https://github.com/enjoy-digital/litex/blob/afed66238638fac1d1e13c3edd6568cdccea5356/litex/soc/cores/usb_ohci.py) is a FS/LS comparison. Linux HCD and TinyUSB contracts, a host bridge, and native class services are alternatives at different layers. No USB hardware behavior was verified in this review.

### Reusable behavior and USB alternatives

Virtual I/O is the first path for the application discussion. Compare frame/text updates and backpressure, input press/release and source arbitration, sector addresses and completion/errors, read-only images and mount/reset invalidation, and audio underrun behavior. Use the [G2 application plan](../g2-application-exploration/PLAN.md) for guest-specific CGA and XTIDE/SerDrive choices. Generated CSR and analyzer maps bind the implementation, and LiteScope capture may change peripheral state.

Keep HCD transfers, USB enumeration/class handling and app-facing HID/block services distinct. Linux URBs and TinyUSB HCD callbacks are different interfaces. High-speed hub operation with FS/LS children requires local split scheduling. A full-speed fallback depends on topology and throughput. A remote host driver handling enumeration/classes is a separate exploratory alternative outside the archived division of responsibilities. A libusb client needs an OS-visible device or bridge endpoint. [USB/IP](https://docs.kernel.org/6.11/usb/usbip_protocol.html) applies to actual device passthrough. [ValentyUSB DummyUsb](https://github.com/im-tomu/valentyusb) and LiteX vendor EP0 [CommUSB](../../../third_party/litex/afed6623-pristine/src/litex/tools/remote/comm_usb.py) are device-side Wishbone references. CDC-ACM or ECM/NCM would need matching class implementations. These comparisons provide no USB implementation authority or hardware proof.

**VIO-01 · Illustrative.** Application semantics and possible implementations.

```mermaid
flowchart LR
  A["Application peripheral semantics"] --> H["Host-backed service"]
  A --> N["Native peripheral"]
  A --> S["Simulation model"]
```

The application contract can have host-backed, native or simulated implementations.

## Open decisions and candidate review checks

Choose one real peripheral use case. Compare native and host-backed behavior under reset, disconnect and overload, using the [Application architecture](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt). Resolve archived USB provenance before defining any hardware work. Cross-link [G2 application exploration](../g2-application-exploration/PLAN.md) as a potential consumer.

## Exclusions

No universal bus, mandatory CPU, mandatory framework, physical USB implementation, or requirement on the first G2 application.
