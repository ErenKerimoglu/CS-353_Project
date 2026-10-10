# E/R diagram generator

`layout.py` holds the model (entities, relationships, coordinates); `render.py` draws it in Silberschatz notation (SVG),
`drawio.py` exports the same model as an editable `er_diagram.drawio`, `topdf.py` / `shot.py` produce the PDF/PNG.

```
python3 render.py er.svg && python3 drawio.py er_diagram.drawio && python3 topdf.py
```
(Paths inside the scripts point to the folder they were generated in — adjust before re-running.)
Small edits can also be made directly in draw.io; the .drawio file is self-contained.
