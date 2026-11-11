# ZunoOS supplied logo assets

The four SVG files under original are byte-for-byte copies from the user supplied
ZunoOS_Vector_Logo_Package_v2.zip. Package and file hashes are in manifest.json.
No logo geometry, colors, gradients, text or view boxes have been changed.

- ZunoOS_Logo_White.svg: complete logo on a white background.
- ZunoOS_Logo_Dark.svg: complete logo on its supplied dark background.
- ZunoOS_Logo_Transparent.svg: complete logo with transparent background.
- ZunoOS_Symbol_Transparent.svg: standalone ribbon symbol.

The wordmarks contain editable live text using DejaVu Sans, Arial, sans-serif.
A renderer without the preferred font may substitute another font. Preserve these
masters; any future outlined or production-sized variants should be separate files.
The symbol is path based and does not have a font dependency.

These are branding inputs for the future shell and report. SVG masters are
installed under /usr/share/zunoos/branding in the final images; the console
benchmark does not render them or activate a graphical runtime.
