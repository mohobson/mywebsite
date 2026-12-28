// The name draw on the GiftBird page. Couples are 0-1, 2-3 and 4-5, so a
// person's partner is always their own number with the last bit flipped.
const names = ['Shawn', 'Galileo Humpkins', 'Longbranch Pennywhistle', 'Mrs. Whittlebury', 'Lavender Gooms', 'Ghee Buttersnaps'];
const spots = [[144.2, 70.2], [275.8, 70.2], [359.6, 215.5], [293.9, 329.4], [126.1, 329.4], [60.4, 215.5]];
const partner = (person) => person ^ 1;

const apart = document.getElementById('apart');
const arrows = document.getElementById('arrows');
const oops = document.getElementById('oops');
const result = document.getElementById('draw-result');

function shuffled() {
  const list = names.map((_, i) => i);
  for (let i = list.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [list[i], list[j]] = [list[j], list[i]];
  }
  return list;
}

// draw[giver] is the person they buy for.
function pick(keepApart) {
  for (;;) {
    const draw = shuffled();
    if (draw.every((to, from) => to !== from && !(keepApart && to === partner(from)))) return draw;
  }
}

function arrow(from, to) {
  const [x1, y1] = spots[from];
  const [x2, y2] = spots[to];
  const length = Math.hypot(x2 - x1, y2 - y1);
  const ux = (x2 - x1) / length;
  const uy = (y2 - y1) / length;
  // Shifted sideways so two people who draw each other get two arrows.
  const point = (x, y) => `${(x - uy * 7).toFixed(1)} ${(y + ux * 7).toFixed(1)}`;
  const tipX = x2 - ux * 53;
  const tipY = y2 - uy * 53;
  const barb = (side) => point(tipX - ux * 11 + side * uy * 8, tipY - uy * 11 - side * ux * 8);
  const tip = point(tipX, tipY);
  return `M${point(x1 + ux * 50, y1 + uy * 50)}L${tip}M${barb(1)}L${tip}L${barb(-1)}`;
}

function show(draw) {
  const givers = names.map((_, i) => i);
  const matched = givers.filter((i) => draw[i] === partner(i));
  const lines = (list) => list.map((i) => arrow(i, draw[i])).join('');
  arrows.setAttribute('d', lines(givers.filter((i) => !matched.includes(i))));
  oops.setAttribute('d', lines(matched));
  result.textContent = matched.length
    ? `${names[matched[0]]} drew ${names[draw[matched[0]]]}, their own partner. Back in the hat.`
    : 'A good draw: everyone gives one gift, gets one gift, and no couple is matched.';
}

document.getElementById('draw').addEventListener('click', () => show(pick(apart.checked)));
apart.addEventListener('change', () => show(pick(apart.checked)));

// A page restored by the browser can come back with the box unticked.
apart.checked = true;
show([3, 5, 0, 4, 1, 2]);
document.getElementById('draw-controls').hidden = false;
