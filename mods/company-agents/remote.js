// Remote Control at the desk (PHQ-004): a phone and signal arcs while a session's terminal
// has agent.remote=1, or an antenna on the cubicle panel when the desk is too small.
// Pixel parts only: main.js decides where they go. Everything is native loops (no delay
// option exists, so the arcs light outward by easing: the middle arc brightens early,
// the outer one late).
import { div } from "gpui-kit";

export const SIGNAL = "#89b4fa";
const FRAME = "#11111b"; // dark, so it reads on the orange pets and the grey desk
const MAST = "#9399b2";

// Whether a terminal's labels say Remote Control is on.
export const remoteOn = (labels) => labels?.["agent.remote"] === "1";

// Desks at this scale or bigger hold a phone; smaller ones get the antenna.
export const PHONE_MIN_SCALE = 0.7;

const R = Math.round;
const px = (x, y, w, h, u, c) => div().absolute().left(R(x * u)).top(R(y * u)).w(Math.max(1, R(w * u))).h(Math.max(1, R(h * u))).bg(c);

// A quarter of three stepped rings around the bottom-left corner of an 8×8 grid of u px
// cells (bottom-right when flip), with the source dot in that corner.
const RINGS = [
  [[0, 5, 2, 1], [2, 6, 1, 2]],
  [[0, 3, 3, 1], [3, 4, 1, 1], [4, 5, 1, 3]],
  [[0, 1, 4, 1], [4, 2, 1, 1], [5, 3, 1, 1], [6, 4, 1, 4]],
];
const PULSE = [
  { from: 0.55, to: 1, period: 1500, easing: "linear" },
  { from: 0.15, to: 1, period: 1500, easing: "ease-out" },
  { from: 0.15, to: 1, period: 1500, easing: "ease-in" },
];
export function arcs(u, flip = false, id = null) {
  const at = (x, w) => (flip ? 8 - x - w : x);
  const box = div().absolute().w(8 * u).h(8 * u);
  return (id ? box.id(id) : box)
    .child(px(at(0, 1), 7, 1, 1, u, SIGNAL))
    .children(RINGS.map((ring, i) => div().absolute().left(0).top(0).w(8 * u).h(8 * u)
      .children(ring.map(([x, y, w, h]) => px(at(x, w), y, w, h, u, SIGNAL)))
      .loop("opacity", PULSE[i])));
}

// A phone held upright: a frame with a lit screen that flickers as it is tapped.
export function phoneHeld(u, id = null) {
  const box = div().absolute().w(4 * u).h(7 * u);
  return (id ? box.id(id) : box)
    .child(px(0, 0, 4, 7, u, FRAME))
    .child(px(1, 1, 2, 4, u, SIGNAL).loop("opacity", { from: 0.6, to: 1, period: 600, easing: "linear" }))
    .child(px(1, 6, 2, 0.5, u, "#585b70"));
}

// A phone lying on the desk, screen up and lit.
export function phoneDown(u, id = null) {
  const box = div().absolute().w(6 * u).h(2 * u);
  return (id ? box.id(id) : box)
    .child(px(0, 0, 6, 2, u, FRAME))
    .child(px(1, 0, 4, 1, u, SIGNAL).opacity(0.85));
}

// An antenna: a mast with a pulsing tip, small arcs beside it.
export function antenna(u, id = null) {
  const box = div().absolute().w(9 * u).h(14 * u);
  return (id ? box.id(id) : box)
    .child(px(1, 6, 1, 8, u, MAST))
    .child(px(0.5, 4.5, 2, 2, u, SIGNAL).loop("opacity", { from: 0.4, to: 1, period: 900, easing: "ease-in-out" }))
    .child(arcs(u).left(1 * u).top(-1 * u));
}
