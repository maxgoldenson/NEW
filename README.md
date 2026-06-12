# Kestrel GM-1 — gaming mouse, parametric CAD

A wireless ergonomic gaming mouse in the lightweight-esports class (G Pro X
Superlight / Viper V2 archetype): symmetric performance shell with a
right-handed button loadout. The entire model is code — one parametric
[build123d](https://build123d.readthedocs.io/) script generates the B-rep
solids, the colored STEP assembly, per-part STLs, and the preview renders.

![hero render](renders/hero.png)

## Specification

| Item | Value |
| --- | --- |
| Overall size | 125 × 67 × 41.3 mm (L × W × H) |
| Shape class | symmetric hump, peak 20 mm behind center, palm/claw hybrid |
| Buttons | 2 main (separate molded pieces), 2 thumb buttons, 1 DPI button |
| Scroll wheel | Ø24 × 7.4 mm, rubber-grooved, 2.5 mm proud of shell |
| Sensor | PMW3389-class optical, 11 × 11 mm centered aperture |
| Charging | USB-C, front face (9.2 × 3.6 mm cutout) |
| Construction | 2 mm molded shell, 2.5 mm base floor, parting line at z = 7 mm |
| Fasteners | 3 self-tapping screws from below into shell bosses |
| Glide | 2 PTFE feet (26 × 7 mm pockets, 0.5 mm deep) |
| Plastics mass | ≈ 47 g (+ PCB / sensor / battery ≈ 25–30 g → ~75 g target) |

![orthographic views](renders/views.png)

## How it's modeled

Everything lives in [`mouse.py`](mouse.py); dimensions are parameters at the
top of the file.

1. **Body** — lofted through 11 sculpted cross-sections along the length
   (`SECTIONS`). Each section is a closed spline: rounded crown, widest at
   40 % of local height, walls tucking in toward the desk. A loft is smooth
   by construction, so the free-form surfaces need no fillets (the tiny
   front/tail caps and the desk edge are filleted; the front cap doubles as
   the flat face for the USB-C port).
2. **Hollowing** — a second loft through wall-inset sections is subtracted,
   leaving a 2 mm shell with a 2.5 mm floor.
3. **Parting** — the hollow body is split at z = 7 mm into base plate and
   top shell; screw bosses are added to the shell and clipped to the outer
   surface.
4. **Buttons** — 1.2 mm gap cutters (one transverse at x = 20, one down the
   centerline) disconnect the front of the shell into independent left/right
   click pieces, notched by the wheel slot — exactly like a production
   2-piece button design.
5. **Details** — wheel slot, DPI hole, thumb-button slots, USB-C cutout,
   sensor aperture, screw counterbores, PTFE pockets, engraved palm logo.

![exploded view](renders/exploded.png)

## Parts

| Part | File | Material (intent) | Mass |
| --- | --- | --- | --- |
| Base plate | `exports/stl/base_plate.stl` | ABS, dark gray | 18.7 g |
| Top shell | `exports/stl/shell.stl` | ABS, graphite | 18.8 g |
| Left / right click | `exports/stl/button_left.stl`, `button_right.stl` | ABS | 2.4 g each |
| Scroll wheel | `exports/stl/scroll_wheel.stl` | POM core + TPE grooves | 3.9 g |
| DPI button | `exports/stl/dpi_button.stl` | ABS, teal accent | 0.1 g |
| Thumb buttons ×2 | `exports/stl/side_button_*.stl` | ABS, teal accent | 0.3 g each |

The full colored assembly is `exports/kestrel_gm1.step` (open in FreeCAD,
Fusion 360, SolidWorks, OnShape…) plus `exports/kestrel_gm1_assembly.stl`.

## Regenerate

```bash
pip install build123d numpy matplotlib
python3 mouse.py
```

Tweak anything in the parameter block (hump height, wheel position, gap
width, sensor window…) or reshape the body via the `SECTIONS` table and
rerun — all features re-cut themselves.

## Known simplifications / next steps

- No internal PCB, battery, switch mounts, or button flexure arms — the
  shell is the industrial-design + packaging model.
- Base-to-shell joint is a butt joint at the parting line; production would
  add a locating lip and snap hooks.
- Wheel floats on stub axles; an encoder cradle would be added to the base.
- No draft angles / wall-thinning analysis for injection molding yet.
