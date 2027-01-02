# Roadmap

Improvements under consideration, in suggested order. Nothing here is promised or scheduled. What annoys people in real use
comes before this list.

Size: **S** is hours, **M** is a few days, **L** is longer.

## Later

### 1. Sketch view (S)

Look straight at the sketch when it opens, and go back to the earlier view when it closes.

- FreeCAD already has sketch settings for this, such as `RestoreCamera`. Check what is missing before building anything.

## Project

- **Add-on catalogue:** submit Blueslate to FreeCAD's catalogue.
- **FreeCAD 27.1:** rebuild the stylesheet from the new version and rerun every test before saying it is supported.
- **Windows, macOS and touchpads:** none has been tested yet. Help is welcome.
- **Report a crash to FreeCAD:** calling `isActive()` on every command crashes 26.3. Find which command does it first.

## Decided against

- **History timeline** along the bottom, as in Fusion: the rollback bar in the feature tree covers most of it.
- **Icons from SolidCraft:** its licence needs written permission for use in another program.
- **Restyling the desktop's own file dialog:** an add-on can't do that.