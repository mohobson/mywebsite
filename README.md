# mohobson.com

My portfolio: plain HTML and CSS, plus a little JavaScript for the name draw on the GiftBird page. There is no build step.

To preview it, run this and open <http://localhost:8000>:

    python3 -m http.server

- `css/site.css` styles every page.
- `tools/road.py` draws the road on the home page. Edit the script and run `python3 tools/road.py` to redraw it.
- `_redirects` forwards the old project page addresses (Netlify).
- The contact form is handled by Netlify Forms, so it only works on the live site.

The font is [Overpass](https://github.com/RedHatOfficial/Overpass), under the SIL Open Font License (`fonts/OFL.txt`).
