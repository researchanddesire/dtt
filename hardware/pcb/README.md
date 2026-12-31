# DT Trainer PCB

- [KiCad project](kicad-rev4/217A_dttrainer_rev4/217A_dttrainer_rev4.kicad_pro)
- [Production files](production/)
- [Layout notes](kicad-rev4/217A_dttrainer_rev4/DESIGN.md)

Edit the KiCad source and run its `export_production.py` to regenerate production
files. The device BOM lists the PCB as one assembly; components belong in the
[PCB BOM](production/pcb-bom.csv). Hardware license: CERN-OHL-S v2.

M1 is labelled ESP32-WROOM-32D. The part to order,
[LCSC C701343](https://www.lcsc.com/product-detail/C701343.html), is an
ESP32-WROOM-32E-N16 with 16 MB of flash, so the board runs the V2 firmware.
