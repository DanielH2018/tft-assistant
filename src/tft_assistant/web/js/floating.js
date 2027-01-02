// The floating window: the game view in a small window that the browser keeps above every other program.

import { tipOf } from "js/html.js";

// The window holds the page's own game view in a frame of this name, so all of it works there as it does
// anywhere else.
const FRAME = "tft-float";
export const isFloating = () => name === FRAME;

// Draws the button that floats a comp, or nothing where the browser has no such window.
export const floatHtml = () =>
  "documentPictureInPicture" in window && !isFloating()
    ? `<button data-float ${tipOf("Open this comp in a small window that stays on top of the game.", "It closes when this tab closes or reloads. It reads nothing from your game.")}>Float</button>`
    : "";

// A window that is open already takes the address and stays where the reader put it.
export async function openFloating(address) {
  const { document: page } = documentPictureInPicture.window || (await documentPictureInPicture.requestWindow({ width: 344, height: 600 }));
  const frame = Object.assign(page.createElement("iframe"), { name: FRAME, title: "Game view", src: new URL(address, location.href) });
  frame.style = "position: fixed; inset: 0; width: 100%; height: 100%; border: 0";
  page.title = document.title;
  page.body.replaceChildren(frame);
}
