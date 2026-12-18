"use strict";
// Controls: tie servos to controller buttons. The page writes the Python for it into the
// robot's tetrix_match.py, inside teleop(), between two marker lines, and sends it by USB.
// Uses link, queue, match, log, $ from index.html.

const CTRL_INPUTS = [   // [name used in robot code, label]
  ["a", "A"], ["b", "B"], ["x", "X"], ["y", "Y"],
  ["left_bumper", "Left bumper (LB)"], ["right_bumper", "Right bumper (RB)"],
  ["left_trigger", "Left trigger (LT)"], ["right_trigger", "Right trigger (RT)"],
  ["dpad_up", "D-pad up"], ["dpad_down", "D-pad down"], ["dpad_left", "D-pad left"], ["dpad_right", "D-pad right"],
  ["left_stick", "Left stick click"], ["right_stick", "Right stick click"],
];
const CTRL_AXES = [     // for "Stick sets speed" on a continuous servo
  ["left_y", "Left stick up/down"], ["left_x", "Left stick left/right"],
  ["right_y", "Right stick up/down"], ["right_x", "Right stick left/right"],
  ["left_trigger", "Left trigger (how far)"], ["right_trigger", "Right trigger (how far)"],
];
const CTRL_LABEL = Object.fromEntries(CTRL_INPUTS);
const AXIS_LABEL = Object.fromEntries(CTRL_AXES);
const CONT_KINDS = {     // a continuous servo: the setting is a speed, -100 to 100 %
  spin:  { label: "Spin while held",  v1: "speed %" },
  tspin: { label: "Toggle spin",      v1: "speed %" },
  stick: { label: "Stick sets speed", v1: "top speed %" },
};
const CTRL_KINDS = {
  goto:   { label: "Go to",          v1: "angle",        v2: null },
  toggle: { label: "Toggle between", v1: "angle",        v2: "and" },
  hold:   { label: "Hold",           v1: "while held",   v2: "let go" },
  nudge:  { label: "Nudge",          v1: "degrees/step", v2: null },
};
const SERVO_COLORS = ["", "var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)"];
const MOTOR_COLORS = { 3: "var(--m3)", 4: "var(--m4)" };
const MOTOR_KINDS = {     // Motor 3/4: the setting is a speed, -100 to 100 %
  spin:  { label: "Run while held",   v1: "speed %" },
  tspin: { label: "Toggle run",       v1: "speed %" },
  stick: { label: "Stick sets speed", v1: "top speed %" },
};
// Every part the controls can work, as {key, type, n, c (its settings), color, title}
function allParts() {
  return [1, 2, 3, 4].map(n => ({ key: "s" + n, type: "servo", n, c: ctrl.servos[n], color: SERVO_COLORS[n], title: `Servo ${n}` }))
    .concat([3, 4].map(n => ({ key: "m" + n, type: "motor", n, c: ctrl.motors[n], color: MOTOR_COLORS[n], title: `Motor ${n}` })));
}
const MARK_START = "# ==== CONTROLS: made by MPRobotics GameField. Sending controls again replaces everything down to END CONTROLS. ====";
const MARK_DATA = "# controls-data: ";
const MARK_END = "# ==== END CONTROLS";
const ROBOT_FILE = "/tetrix_match.py";
const PY_WORDS = new Set(("False None True and as assert async await break class continue def del elif else except finally for " +
  "from global if import in is lambda nonlocal not or pass raise return try while with yield bot pad print time servo").split(" "));

let ctrl = emptySetup();
let ctrlActive = "s1";       // the part a click on the controller picture adds to
let ctrlTab = "servo";       // which tab is showing: "servo" or "motor"

function emptySetup() {
  const s = { servos: {} };
  for (let n = 1; n <= 4; n++) s.servos[n] = { name: "", cont: false, stop: 90, start: "", min: 0, max: 180, binds: [] };
  s.motors = { 3: { name: "", binds: [] }, 4: { name: "", binds: [] } };
  return s;
}
function storeKey() { return "gamefield.controls." + (link.name || "any"); }
function saveLocal() { try { localStorage.setItem(storeKey(), JSON.stringify(ctrl)); } catch (e) {} }
function loadLocal() {
  try { const t = localStorage.getItem(storeKey()); if (t) ctrl = normalize(JSON.parse(t)); } catch (e) {}
}
function normalize(data) {          // from storage or the robot file: fill in anything missing
  const s = emptySetup();
  for (let n = 1; n <= 4; n++) {
    const c = (data && data.servos && data.servos[n]) || {};
    Object.assign(s.servos[n], {
      name: String(c.name || "").slice(0, 12), start: c.start === undefined || c.start === null ? "" : c.start,
      min: num(c.min, 0), max: num(c.max, 180), cont: !!c.cont, stop: clampAngle(c.stop === undefined ? 90 : c.stop),
      binds: (c.binds || []).filter(b => c.cont ? CONT_KINDS[b.kind] && (b.kind === "stick" ? AXIS_LABEL[b.input] : CTRL_LABEL[b.input])
                                                : CTRL_LABEL[b.input] && CTRL_KINDS[b.kind]).map(b => ({
        input: b.input, kind: b.kind, v1: num(b.v1, 90), v2: b.v2 === undefined || b.v2 === "" ? "" : num(b.v2, 0) })),
    });
  }
  for (const n of [3, 4]) {
    const c = (data && data.motors && data.motors[n]) || {};
    s.motors[n] = { name: String(c.name || "").slice(0, 12),
      binds: (c.binds || []).filter(b => MOTOR_KINDS[b.kind] && (b.kind === "stick" ? AXIS_LABEL[b.input] : CTRL_LABEL[b.input]))
                            .map(b => ({ input: b.input, kind: b.kind, v1: num(b.v1, 50), v2: "" })) };
  }
  return s;
}
function num(v, d) { const x = parseFloat(v); return isNaN(x) ? d : Math.round(x * 10) / 10; }
function clampAngle(v) { return Math.max(0, Math.min(180, num(v, 90))); }

// ------------------------------------------------------------------ the Python it makes
function varNames() {        // keys "s1".."s4", "m3", "m4" -> Python names
  const used = new Set(), names = {};
  for (const p of allParts()) {
    let v = p.c.name.toLowerCase().replace(/[^a-z0-9_]+/g, "_").replace(/^_+|_+$/g, "");
    if (!/^[a-z_]/.test(v) || PY_WORDS.has(v)) v = v ? p.type + "_" + v : p.type + p.n;
    if (used.has(v)) v = v + "_" + p.key;
    used.add(v); names[p.key] = v;
  }
  return names;
}
function usedMotors() { return [3, 4].filter(n => ctrl.motors[n].binds.length); }
function usedServos() { return [1, 2, 3, 4].filter(n => ctrl.servos[n].binds.length || ctrl.servos[n].cont || ctrl.servos[n].start !== ""); }
function speed(v) { return Math.max(-100, Math.min(100, Math.round(num(v, 50)))); }

function pyCondPressed(input) { return `pad.was_pressed("${input}")`; }
function pyCondHeld(input) { return input.endsWith("_trigger") ? `pad.${input} > 0.5` : `pad.${input}`; }

function makeBlock() {           // lines without indentation, markers included
  const names = varNames(), body = [];
  const data = { servos: {}, motors: {} };
  for (const n of usedServos()) {
    const c = ctrl.servos[n], v = names["s" + n];
    data.servos[n] = c;
    body.push(`${v} = bot.servo(${n})` + padTo(`${v} = bot.servo(${n})`) + `# Servo ${n}` + (c.name ? `: ${c.name}` : "") + (c.cont ? " (continuous)" : ""));
    if (c.cont) {
      const st = clampAngle(c.stop);
      body.push(`${v}.continuous(${st})` + padTo(`${v}.continuous(${st})`) + `# it spins; stands still at ${st}`);
      for (const b of c.binds) {
        const sp = speed(b.v1);
        if (b.kind === "spin") {
          const what = CTRL_LABEL[b.input];
          body.push(`if ${pyCondPressed(b.input)}:` + padTo(`if ${pyCondPressed(b.input)}:`) + `# ${what} held: spin at ${sp}%`, `    ${v}.spin(${sp})`,
                    `if pad.was_released("${b.input}"):` + padTo(`if pad.was_released("${b.input}"):`) + `# ${what} let go: stop`, `    ${v}.stop()`);
        } else if (b.kind === "tspin") {
          body.push(`if ${pyCondPressed(b.input)}:` + padTo(`if ${pyCondPressed(b.input)}:`) + `# ${CTRL_LABEL[b.input]}: start at ${sp}%, or stop`, `    ${v}.toggle_spin(${sp})`);
        } else if (b.kind === "stick") {
          const code = `${v}.spin_with(pad.${b.input}, ${sp})`;
          body.push(code + padTo(code) + `# ${AXIS_LABEL[b.input]}: speed, up to ${sp}%`);
        }
      }
      continue;
    }
    const lo = clampAngle(c.min), hi = clampAngle(c.max);
    if (lo !== 0 || hi !== 180) body.push(`${v}.limits(${lo}, ${hi})` + padTo(`${v}.limits(${lo}, ${hi})`) + `# never past ${lo} or ${hi} degrees`);
    if (c.start !== "") { const st = clampAngle(c.start);
      body.push(`${v}.start(${st})` + padTo(`${v}.start(${st})`) + `# ${st} degrees when driver control starts`); }
    for (const b of c.binds) {
      const what = CTRL_LABEL[b.input], a = clampAngle(b.v1);
      if (b.kind === "goto") {
        body.push(`if ${pyCondPressed(b.input)}:` + padTo(`if ${pyCondPressed(b.input)}:`) + `# ${what}: go to ${a}`, `    ${v}.angle(${a})`);
      } else if (b.kind === "toggle") {
        const z = clampAngle(b.v2 === "" ? 0 : b.v2);
        body.push(`if ${pyCondPressed(b.input)}:` + padTo(`if ${pyCondPressed(b.input)}:`) + `# ${what}: switch between ${a} and ${z}`, `    ${v}.toggle(${a}, ${z})`);
      } else if (b.kind === "hold") {
        body.push(`if ${pyCondPressed(b.input)}:` + padTo(`if ${pyCondPressed(b.input)}:`) + `# ${what} pressed: ${a}`, `    ${v}.angle(${a})`);
        if (b.v2 !== "") { const z = clampAngle(b.v2);
          body.push(`if pad.was_released("${b.input}"):` + padTo(`if pad.was_released("${b.input}"):`) + `# ${what} let go: back to ${z}`, `    ${v}.angle(${z})`); }
      } else if (b.kind === "nudge") {
        const step = Math.max(-30, Math.min(30, num(b.v1, 2)));
        body.push(`if ${pyCondHeld(b.input)}:` + padTo(`if ${pyCondHeld(b.input)}:`) + `# ${what} held: ${step > 0 ? "up" : "down"} ${Math.abs(step)} degrees each update`,
                  `    ${v}.nudge(${step})`);
      }
    }
  }
  for (const n of usedMotors()) {
    const c = ctrl.motors[n], v = names["m" + n];
    data.motors[n] = c;
    body.push(`${v} = bot.motor(${n})` + padTo(`${v} = bot.motor(${n})`) + `# Motor ${n}` + (c.name ? `: ${c.name}` : ""));
    for (const b of c.binds) {
      const sp = speed(b.v1);
      if (b.kind === "spin") {
        const what = CTRL_LABEL[b.input];
        body.push(`if ${pyCondPressed(b.input)}:` + padTo(`if ${pyCondPressed(b.input)}:`) + `# ${what} held: run at ${sp}%`, `    ${v}.run(${sp})`,
                  `if pad.was_released("${b.input}"):` + padTo(`if pad.was_released("${b.input}"):`) + `# ${what} let go: stop`, `    ${v}.stop()`);
      } else if (b.kind === "tspin") {
        body.push(`if ${pyCondPressed(b.input)}:` + padTo(`if ${pyCondPressed(b.input)}:`) + `# ${CTRL_LABEL[b.input]}: start at ${sp}%, or stop`, `    ${v}.toggle_run(${sp})`);
      } else if (b.kind === "stick") {
        const code = `${v}.run_with(pad.${b.input}, ${sp})`;
        body.push(code + padTo(code) + `# ${AXIS_LABEL[b.input]}: speed, up to ${sp}%`);
      }
    }
  }
  if (!body.length) body.push("pass" + padTo("pass") + "# no controls set up yet");
  const lines = [MARK_START, MARK_DATA + JSON.stringify(data), ...body];
  return [...lines, `${MARK_END} (check ${checksum(lines)}) ====`];
}
function padTo(code) { return " ".repeat(Math.max(2, 34 - code.length)); }
function checksum(lines) {       // FNV-1a over the lines (trailing spaces ignored), 6 hex digits
  let h = 0x811c9dc5;
  for (const ch of lines.map(l => l.replace(/\s+$/, "")).join("\n")) { h ^= ch.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; }
  return (h >>> 0).toString(16).padStart(8, "0").slice(-6);
}

// Put the block into the student's file. Returns {text, edited, added} or throws with a message.
function putBlock(fileText, block) {
  const nl = fileText.includes("\r\n") ? "\r\n" : "\n";
  const lines = fileText.split(/\r?\n/);
  const s = lines.findIndex(l => l.trim().startsWith("# ==== CONTROLS:"));
  const e = s < 0 ? -1 : lines.findIndex((l, i) => i > s && l.trim().startsWith(MARK_END));
  if (s >= 0 && e > s) {
    const indent = lines[s].match(/^\s*/)[0];
    const old = lines.slice(s, e).map(l => l.slice(indent.length));
    const stored = (lines[e].match(/check ([0-9a-f]{6})/) || [])[1];
    const edited = stored !== checksum(old);
    lines.splice(s, e - s + 1, ...block.map(l => indent + l));
    return { text: lines.join(nl), edited, added: false };
  }
  const d = lines.findIndex(l => /^def\s+teleop\s*\(/.test(l));
  if (d < 0) throw new Error("Couldn't find def teleop(bot, pad): in the robot's tetrix_match.py.");
  let end = lines.length;
  for (let i = d + 1; i < lines.length; i++) {
    if (lines[i].trim() && !/^\s/.test(lines[i]) && !lines[i].startsWith("#")) { end = i; break; }
  }
  while (end > d + 1 && (!lines[end - 1].trim() || lines[end - 1].startsWith("#"))) end--;
  const first = lines.slice(d + 1, end).find(l => l.trim() && /^\s/.test(l));
  const indent = first ? first.match(/^\s*/)[0] : "    ";
  lines.splice(end, 0, "", ...block.map(l => indent + l));
  return { text: lines.join(nl), edited: false, added: true };
}
// Other code in teleop() that moves a servo these controls also move: they would fight each other.
const EXAMPLE_LINES = ["# Example: servo on port 1. A = open, B = close. It stays where it was", "# put until the other button is pressed.",
                       "if pad.a:", "bot.servo(1).angle(90)", "if pad.b:", "bot.servo(1).angle(0)"];
function teleopRange(lines) {
  const d = lines.findIndex(l => /^def\s+teleop\s*\(/.test(l));
  if (d < 0) return null;
  let end = lines.length;
  for (let i = d + 1; i < lines.length; i++) if (lines[i].trim() && !/^\s/.test(lines[i]) && !lines[i].startsWith("#")) { end = i; break; }
  return [d + 1, end];
}
function servoConflicts(fileText) {
  const lines = fileText.split(/\r?\n/), r = teleopRange(lines);
  const used = new Set(usedServos().map(n => "servo" + n).concat(usedMotors().map(n => "motor" + n)));
  if (!r) return { example: -1, others: [] };
  let inBlock = false, example = -1;
  const others = [];
  for (let i = r[0]; i < r[1]; i++) {
    const t = lines[i].trim();
    if (t.startsWith("# ==== CONTROLS:")) inBlock = true;
    if (!inBlock && t === EXAMPLE_LINES[0] && EXAMPLE_LINES.every((x, k) => (lines[i + k] || "").trim() === x)) { example = i; i += 5; continue; }
    if (!inBlock && !t.startsWith("#")) {
      for (const m of t.matchAll(/bot\.(servo|motor)\(\s*(\d)\s*\)/g)) if (used.has(m[1] + m[2])) others.push(`line ${i + 1}: ${t}`);
    }
    if (t.startsWith(MARK_END)) inBlock = false;
  }
  return { example: used.has("servo1") ? example : -1, others };
}
function commentOutExample(fileText, at) {
  const nl = fileText.includes("\r\n") ? "\r\n" : "\n", lines = fileText.split(/\r?\n/);
  for (let k = 0; k < EXAMPLE_LINES.length; k++) {
    const l = lines[at + k], ind = l.match(/^\s*/)[0];
    lines[at + k] = ind + "# (off: servo 1 is in the CONTROLS below) " + l.trim().replace(/^# /, "");
  }
  return lines.join(nl);
}

function readBlockData(fileText) {
  const line = fileText.split(/\r?\n/).find(l => l.trim().startsWith(MARK_DATA));
  if (!line) return null;
  try { return normalize(JSON.parse(line.trim().slice(MARK_DATA.length))); } catch (e) { return null; }
}

// ------------------------------------------------------------------ USB (Chrome's Web Serial) + MicroPython raw REPL
class RobotUSB {
  async open() {
    if (!navigator.serial) throw new Error("This browser can't use USB serial. Use Chrome or Edge on a computer.");
    this.port = await navigator.serial.requestPort({ filters: [{ usbVendorId: 0x1B4F }, { usbVendorId: 0x2E8A }] });
    try { await this.port.open({ baudRate: 115200 }); }
    catch (e) { throw new Error("The robot's USB is busy. Close the XRP website and any other program using the robot, then try again."); }
    this.buf = ""; this.closed = false;
    this.writer = this.port.writable.getWriter();
    this.reader = this.port.readable.getReader();
    (async () => {
      try {
        while (!this.closed) {
          const { value, done } = await this.reader.read();
          if (done) break;
          for (const b of value) this.buf += String.fromCharCode(b);
        }
      } catch (e) { /* port closed */ }
    })();
  }
  async write(text) {
    const bytes = new Uint8Array([...text].map(c => c.charCodeAt(0) & 0xFF));
    for (let i = 0; i < bytes.length; i += 256) { await this.writer.write(bytes.slice(i, i + 256)); await sleep(5); }
  }
  async waitFor(marker, ms) {
    const end = performance.now() + ms;
    while (performance.now() < end) {
      const i = this.buf.indexOf(marker);
      if (i >= 0) { const got = this.buf.slice(0, i + marker.length); this.buf = this.buf.slice(i + marker.length); return got; }
      await sleep(20);
    }
    throw new Error("timeout");
  }
  async stopProgram() {            // Ctrl-C until the >>> prompt shows
    for (let tries = 0; tries < 8; tries++) {
      this.buf = "";
      for (let i = 0; i < 3; i++) { await this.write("\r\x03"); await sleep(150); }
      await this.write("\r\n"); await sleep(300);
      if (this.buf.includes(">>>")) return;
      await sleep(400);
    }
    throw new Error("The robot didn't stop its program. Unplug it, plug it back in, and try again.");
  }
  async enterRaw() {
    this.buf = "";
    await this.write("\r\x01");
    try { await this.waitFor("raw REPL; CTRL-B to exit\r\n>", 3000); }
    catch (e) { throw new Error("The robot didn't switch to its program-loading mode. Unplug it, plug it back in, and try again."); }
  }
  async run(code, ms = 8000) {      // in raw REPL: returns what it printed, throws on a robot-side error
    this.buf = "";
    await this.write(code + "\x04");
    let reply;
    try { reply = await this.waitFor("\x04>", ms); }
    catch (e) { throw new Error("The robot stopped answering."); }
    if (!reply.startsWith("OK")) throw new Error("The robot didn't accept the command.");
    const [out, err] = reply.slice(2).split("\x04");
    if (err && err.trim()) { const last = err.trim().split("\n").pop(); const x = new Error(last); x.robot = true; throw x; }
    return out;
  }
  async readFile(path) {
    const out = await this.run(`import ubinascii\nf=open(${JSON.stringify(path)},'rb')\nwhile True:\n b=f.read(600)\n if not b: break\n print(ubinascii.b2a_base64(b).decode().strip())\nf.close()`, 15000);
    const bytes = [];
    for (const line of out.split(/\r?\n/)) { if (!line.trim()) continue; for (const c of atob(line.trim())) bytes.push(c.charCodeAt(0)); }
    return new TextDecoder().decode(new Uint8Array(bytes));
  }
  async writeFile(path, text) {
    const bytes = new TextEncoder().encode(text);
    for (let i = 0, first = true; i < bytes.length || first; i += 600, first = false) {
      const part = btoa(String.fromCharCode(...bytes.slice(i, i + 600)));
      await this.run(`import ubinascii\nf=open(${JSON.stringify(path)},'${first ? "wb" : "ab"}')\nf.write(ubinascii.a2b_base64('${part}'))\nf.close()`);
    }
    const size = parseInt(await this.run(`import os\nprint(os.stat(${JSON.stringify(path)})[6])`), 10);
    if (size !== bytes.length) throw new Error(`Only ${size} of ${bytes.length} bytes reached the robot.`);
  }
  async restart() {
    try { await this.write("\r\x03\r\x01"); await sleep(200); await this.write("import machine\nmachine.reset()\x04"); await sleep(300); } catch (e) {}
  }
  async close() {
    this.closed = true;
    try { await this.reader.cancel(); } catch (e) {}
    try { this.reader.releaseLock(); } catch (e) {}
    try { this.writer.releaseLock(); } catch (e) {}
    try { await this.port.close(); } catch (e) {}
  }
}
function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

function usbStatus(text, kind) {
  const el = $("ctrlUsb");
  el.textContent = text;
  el.className = kind === "bad" ? "errbox" : kind === "ok" ? "okbox" : "mute";
  log("USB: " + text);
}

async function sendControls() {
  if (!usedServos().length && !usedMotors().length && !confirm("No controls are set up. Send an empty controls section anyway?")) return;
  const usb = new RobotUSB();
  try {
    usbStatus("Pick the robot's USB port in Chrome's list...");
    await usb.open();
    usbStatus("Stopping the robot's program...");
    await usb.stopProgram();
    await usb.enterRaw();
    const ver = await robotSoftware(usb);
    const need = usedMotors().length ? "0.10.0" : usedServos().length ? "0.9.0" : null;
    if (need && olderThan(ver, need)) {
      throw new Error(`This robot has older software (${ver || "before 0.9.0"}). ${usedMotors().length ? "Motor 3/4 controls" : "Servo controls"} ` +
                      `need ${need} or newer. Ask your teacher to update the robot, then send again. Nothing was changed.`);
    }
    usbStatus("Reading tetrix_match.py from the robot...");
    let text;
    try { text = await usb.readFile(ROBOT_FILE); }
    catch (e) { throw new Error("This robot has no tetrix_match.py. Set it up with the robot update tool first."); }
    const clash = servoConflicts(text);
    if (clash.example >= 0) {
      if (confirm("teleop() still has the example code that moves servo 1 with A and B. It would fight your controls for servo 1.\n\n" +
                  "Turn those example lines into comments? (Recommended)")) text = commentOutExample(text, clash.example);
    }
    if (clash.others.length && !confirm("Your own teleop() code also moves a servo these controls use:\n\n" + clash.others.slice(0, 6).join("\n") +
        "\n\nBoth will try to move it. Send anyway? (Cancel, then change that code in the XRP website.)")) {
      usbStatus("Nothing sent. The robot's file is unchanged.");
      await usb.restart(); return;
    }
    const result = putBlock(text, makeBlock());
    if (result.edited && !confirm("The CONTROLS part of the robot's teleop() was changed by hand since it was sent.\n\n" +
        "Sending replaces those changes. (To keep your own code, put it outside the CONTROLS lines.)\n\nReplace it?")) {
      usbStatus("Nothing sent. The robot's file is unchanged.");
      await usb.run("pass"); await usb.restart(); return;
    }
    usbStatus("Sending the new tetrix_match.py...");
    await usb.writeFile("/tetrix_match.new", result.text);
    // a syntax check on the robot before anything is replaced (skipped if this MicroPython has no compile())
    const check = await usb.run("try:\n compile(open('/tetrix_match.new').read(),'tetrix_match.py','exec')\n print('OK')\nexcept SyntaxError as e:\n print('BAD',e)\nexcept NameError:\n print('SKIP')");
    if (check.includes("BAD")) {
      await usb.run("import os\nos.remove('/tetrix_match.new')");
      throw new Error("The new file would have a Python error (" + check.replace("BAD", "").trim() + "). Nothing was changed: check teleop() in tetrix_match.py.");
    }
    await usb.run("import os\ntry:\n os.remove('/tetrix_match_backup.py')\nexcept OSError:\n pass\n" +
                  "os.rename('/tetrix_match.py','/tetrix_match_backup.py')\nos.rename('/tetrix_match.new','/tetrix_match.py')");
    usbStatus("Restarting the robot...");
    await usb.restart();
    rememberFile(result.text);
    usbStatus(`Sent. The controls are in teleop() in tetrix_match.py${result.added ? " (added at the end of teleop())" : ""}. ` +
              "The old file is saved on the robot as tetrix_match_backup.py. Keep the robot still while it restarts.", "ok");
  } catch (e) {
    if (e.name === "NotFoundError") usbStatus("No USB port chosen. Plug the robot in with its USB cable, then try again.");
    else usbStatus(e.message, "bad");
    try { await usb.restart(); } catch (_) {}
  } finally {
    await usb.close();
  }
}

async function robotSoftware(usb) {      // the version in the robot's tetrix_engine.py ("" if older than 0.9.0)
  const out = await usb.run("v=''\ntry:\n f=open('/tetrix_engine.py')\n for i in range(150):\n  l=f.readline()\n  if not l: break\n" +
                            "  if l.startswith('VERSION = '):\n   v=l.split('\"')[1]\n   break\n f.close()\nexcept OSError:\n pass\nprint('VER='+v)");
  const m = out.match(/VER=([0-9.]*)/);
  return m ? m[1] : "";
}

async function readControls() {
  const usb = new RobotUSB();
  try {
    usbStatus("Pick the robot's USB port in Chrome's list...");
    await usb.open();
    await usb.stopProgram();
    await usb.enterRaw();
    usbStatus("Reading tetrix_match.py from the robot...");
    const text = await usb.readFile(ROBOT_FILE);
    const data = readBlockData(text);
    await usb.restart();
    rememberFile(text);
    if (!data) { usbStatus("This robot's tetrix_match.py has no controls from this page yet.", "ok"); return; }
    ctrl = data; saveLocal(); buildControls();
    usbStatus("Read the controls from the robot.", "ok");
  } catch (e) {
    if (e.name === "NotFoundError") usbStatus("No USB port chosen.");
    else usbStatus(e.message, "bad");
    try { await usb.restart(); } catch (_) {}
  } finally {
    await usb.close();
  }
}

// ------------------------------------------------------------------ the screen
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else e.setAttribute(k, v);
  }
  for (const k of kids) e.append(k);
  return e;
}
function changed() { saveLocal(); showCode(); paintPicture(); }

function buildControls() {
  const tabs = $("ctrlTabs");
  tabs.textContent = "";
  for (const [t, label] of [["servo", "Servos"], ["motor", "Aux motors"]]) {
    const count = t === "servo" ? usedServos().length : usedMotors().length;
    tabs.append(el("button", { type: "button", class: "tab" + (ctrlTab === t ? " on" : ""), onclick: () => {
      if (ctrlTab === t) return;
      ctrlTab = t; ctrlActive = t === "servo" ? "s1" : "m3"; buildControls(); } }, label + (count ? ` · ${count} in use` : "")));
  }
  const box = $("servoCards");
  box.textContent = "";
  if (ctrlTab === "servo") for (let n = 1; n <= 4; n++) {
    const c = ctrl.servos[n];
    const card = el("div", { class: "scard" + ("s" + n === ctrlActive ? " active" : ""), style: `border-left-color:${SERVO_COLORS[n]}`,
                             "data-key": "s" + n, onclick: () => pickCard("s" + n) });
    const name = el("input", { type: "text", maxlength: "12", placeholder: "name, e.g. claw", value: c.name,
                               oninput: e => { c.name = e.target.value.replace(/[^\x20-\x7E]/g, ""); changed(); } });
    const contBox = el("input", { type: "checkbox", onchange: e => {
        if (c.binds.length && !confirm(`Change Servo ${n} to ${e.target.checked ? "continuous (spins)" : "position"}? Its buttons will be cleared.`)) {
          e.target.checked = c.cont; return; }
        c.cont = e.target.checked; c.binds = []; changed(); buildControls(); } });
    contBox.checked = c.cont;
    card.append(el("div", { class: "shead" }, el("span", { class: "sdot", style: `background:${SERVO_COLORS[n]}` }),
                   el("b", {}, `Servo ${n}`), name,
                   el("label", { class: "contlbl", title: "A continuous servo spins round and round: the settings are speeds" }, contBox, "Continuous")));
    const numIn = (val, onv, ph) => el("input", { type: "number", min: "0", max: "180", value: val, placeholder: ph || "",
                                                  oninput: e => { onv(e.target.value); changed(); } });
    // Try it: moves the servo now over Bluetooth (robot stopped, newer robot code)
    const tryOut = el("span", { class: "mute" }, "");
    const slider = el("input", { type: "range", min: "0", max: "180", value: c.start === "" ? 90 : c.start, class: "tryslider",
                                 oninput: e => { tryOut.textContent = e.target.value + "°"; tryServo(n, e.target.value); } });
    if (c.cont) {
      if (c.start === "" ) slider.value = c.stop;
      const stopIn = numIn(c.stop, v => c.stop = clampAngle(v));
      card.append(el("div", { class: "srow" },
        "Stop point", stopIn,
        el("button", { type: "button", class: "addbtn", style: "margin-top:0", title: "Use the Try it slider's setting as the stop point",
                       onclick: () => { c.stop = clampAngle(slider.value); stopIn.value = c.stop; changed(); } }, "Use Try it"),
        el("span", { style: "flex:1" }), "Try it", slider, tryOut));
      card.append(el("div", { class: "mute", style: "font-size:12px;margin-top:4px" },
        "Move Try it until the servo stands still, then click Use Try it. 90 is usually close."));
    } else {
      card.append(el("div", { class: "srow" },
        "Start", numIn(c.start, v => c.start = v === "" ? "" : clampAngle(v), "none"),
        "Limits", numIn(c.min, v => c.min = clampAngle(v)), "to", numIn(c.max, v => c.max = clampAngle(v)),
        el("span", { style: "flex:1" }), "Try it", slider, tryOut));
    }
    c.binds.forEach((b, i) => card.append(c.cont ? contRow(c, b, i, CONT_KINDS) : bindRow(c, b, i)));
    card.append(el("button", { type: "button", class: "addbtn", onclick: () => {
      const free = CTRL_INPUTS.find(([k]) => !inputUsers(k).length);
      c.binds.push(c.cont ? { input: free ? free[0] : "a", kind: "spin", v1: 50, v2: "" }
                          : { input: free ? free[0] : "a", kind: "goto", v1: 90, v2: "" }); changed(); buildControls(); } }, "+ Add a button"));
    box.append(card);
  }
  else for (const n of [3, 4]) box.append(motorCard(n));
  showCode(); paintPicture(); showFile();
}

function pickCard(key) {                 // highlight a card without rebuilding (keeps typing and dragging working)
  ctrlActive = key;
  document.querySelectorAll("#servoCards .scard").forEach(c => c.classList.toggle("active", c.dataset.key === key));
}

function motorCard(n) {
  const c = ctrl.motors[n], key = "m" + n;
  const card = el("div", { class: "scard" + (key === ctrlActive ? " active" : ""), style: `border-left-color:${MOTOR_COLORS[n]}`,
                           "data-key": key, onclick: () => pickCard(key) });
  const name = el("input", { type: "text", maxlength: "12", placeholder: "name, e.g. lift", value: c.name,
                             oninput: e => { c.name = e.target.value.replace(/[^\x20-\x7E]/g, ""); changed(); } });
  card.append(el("div", { class: "shead" }, el("span", { class: "sdot", style: `background:${MOTOR_COLORS[n]}` }),
                 el("b", {}, `Motor ${n}`), name));
  // Try it: hold a button to run the motor (Bluetooth, robot stopped)
  const tryBtn = (pct, text) => {
    const b = el("button", { type: "button", class: "addbtn", style: "margin-top:0" }, text);
    const go = e => { e.preventDefault(); tryMotor(n, pct); }, stop = () => tryMotor(n, 0);
    b.addEventListener("pointerdown", go); b.addEventListener("pointerup", stop); b.addEventListener("pointerleave", stop);
    return b;
  };
  card.append(el("div", { class: "srow" }, `The XRP's Motor ${n} port.`, el("span", { style: "flex:1" }),
                 "Try it (hold):", tryBtn(-40, "◀ back"), tryBtn(40, "forward ▶")));
  if (n === 3 && link.board === "V1")
    card.append(el("div", { class: "warnbox" }, "This robot has a V1 board: Motor 3's pins carry its drive encoders, so Motor 3 can't be used. Use Motor 4."));
  c.binds.forEach((b, i) => card.append(contRow(c, b, i, MOTOR_KINDS)));
  card.append(el("button", { type: "button", class: "addbtn", onclick: () => {
    const free = CTRL_INPUTS.find(([k]) => !inputUsers(k).length);
    c.binds.push({ input: free ? free[0] : "a", kind: "spin", v1: 60, v2: "" }); changed(); buildControls(); } }, "+ Add a button"));
  return card;
}

function bindRow(c, b, i) {
  const inSel = el("select", { onchange: e => { b.input = e.target.value; changed(); } },
    ...CTRL_INPUTS.map(([k, l]) => { const o = el("option", { value: k }, l); if (k === b.input) o.selected = true; return o; }));
  const kSel = el("select", { onchange: e => {
      b.kind = e.target.value;
      if (b.kind === "toggle" && b.v2 === "") b.v2 = 0;
      if (b.kind === "hold" && b.v2 === "") b.v2 = 90;
      if (b.kind === "nudge") b.v1 = 2;
      changed(); buildControls(); } },
    ...Object.entries(CTRL_KINDS).map(([k, v]) => { const o = el("option", { value: k }, v.label); if (k === b.kind) o.selected = true; return o; }));
  const kind = CTRL_KINDS[b.kind];
  const v1 = el("input", { type: "number", value: b.v1, min: b.kind === "nudge" ? "-30" : "0", max: b.kind === "nudge" ? "30" : "180",
                           title: kind.v1, oninput: e => { b.v1 = num(e.target.value, 0); changed(); } });
  const parts = [inSel, kSel, el("span", { class: "mute" }, kind.v1), v1];
  if (kind.v2) parts.push(el("span", { class: "mute" }, kind.v2),
    el("input", { type: "number", min: "0", max: "180", value: b.v2, oninput: e => { b.v2 = num(e.target.value, 0); changed(); } }));
  parts.push(el("button", { type: "button", class: "xbtn", title: "Remove", onclick: () => { c.binds.splice(i, 1); changed(); buildControls(); } }, "×"));
  return el("div", { class: "brow" }, ...parts);
}

function contRow(c, b, i, KINDS) {
  const list = b.kind === "stick" ? CTRL_AXES : CTRL_INPUTS;
  const inSel = el("select", { onchange: e => { b.input = e.target.value; changed(); } },
    ...list.map(([k, l]) => { const o = el("option", { value: k }, l); if (k === b.input) o.selected = true; return o; }));
  const kSel = el("select", { onchange: e => {
      const was = b.kind; b.kind = e.target.value;
      if (b.kind === "stick" && !AXIS_LABEL[b.input]) b.input = "right_y";
      if (was === "stick" && b.kind !== "stick" && !CTRL_LABEL[b.input]) b.input = "a";
      if (b.kind === "stick") b.v1 = 100;
      changed(); buildControls(); } },
    ...Object.entries(KINDS).map(([k, v]) => { const o = el("option", { value: k }, v.label); if (k === b.kind) o.selected = true; return o; }));
  const v1 = el("input", { type: "number", value: b.v1, min: "-100", max: "100", title: KINDS[b.kind].v1,
                           oninput: e => { b.v1 = speed(e.target.value); changed(); } });
  const parts = [inSel, kSel, el("span", { class: "mute" }, KINDS[b.kind].v1), v1];
  if (b.kind === "stick" && b.input.endsWith("_y")) parts.push(el("span", { class: "mute" }, "(this stick may also drive)"));
  if (b.kind !== "stick") parts.push(el("span", { class: "mute" }, "(-100 = other way)"));
  parts.push(el("button", { type: "button", class: "xbtn", title: "Remove", onclick: () => { c.binds.splice(i, 1); changed(); buildControls(); } }, "×"));
  return el("div", { class: "brow" }, ...parts);
}

let tryTimer = null, tryLast = {};
function tryServo(n, angle) {
  if (!link.connected) { $("ctrlUsb").textContent = "Connect to the robot (Bluetooth) to try angles."; $("ctrlUsb").className = "mute"; return; }
  if (match.on) return;
  tryLast[n] = angle;
  if (tryTimer) return;
  tryTimer = setTimeout(() => {           // at most 5 a second, the latest angle wins
    for (const [k, a] of Object.entries(tryLast)) queue(`T,${k},${Math.round(a)}`);
    tryLast = {}; tryTimer = null;
  }, 200);
}

let tryMotorTimer = null;
function tryMotor(n, pct) {             // repeated while held; the robot stops the motor if it stops coming
  clearInterval(tryMotorTimer); tryMotorTimer = null;
  if (!link.connected) { usbStatus("Connect to the robot (Bluetooth) to try a motor."); return; }
  if (match.on) return;
  queue(`M,${n},${pct}`);
  if (pct) tryMotorTimer = setInterval(() => { if (link.connected && !match.on) queue(`M,${n},${pct}`); }, 250);
}

function showCode() { $("ctrlCode").textContent = makeBlock().map(l => "    " + l).join("\n"); }

const PIC_PARTS = {   // input -> svg element id in the controls picture
  a: "cp_a", b: "cp_b", x: "cp_x", y: "cp_y", left_bumper: "cp_lb", right_bumper: "cp_rb", left_trigger: "cp_lt", right_trigger: "cp_rt",
  dpad_up: "cp_du", dpad_down: "cp_dd", dpad_left: "cp_dl", dpad_right: "cp_dr", left_stick: "cp_ls", right_stick: "cp_rs",
};
function inputUsers(input) {            // the parts (servos and motors) that use this button or stick
  return allParts().filter(p => p.c.binds.some(b => b.input === input ||
    (b.kind === "stick" && input === "left_stick" && b.input.startsWith("left_") && !b.input.endsWith("trigger")) ||
    (b.kind === "stick" && input === "right_stick" && b.input.startsWith("right_") && !b.input.endsWith("trigger"))));
}
function paintPicture() {
  for (const [input, id] of Object.entries(PIC_PARTS)) {
    const part = $(id); if (!part) continue;
    const users = inputUsers(input);
    part.style.fill = users.length ? users[0].color : "";
    part.style.stroke = users.length > 1 ? users[1].color : "";
    part.style.strokeWidth = users.length > 1 ? "3" : "";
    part.querySelector("title").textContent = CTRL_LABEL[input] +
      (users.length ? ": " + users.map(p => p.title + (p.c.name ? ` (${p.c.name})` : "")).join(", ") : " (not used)");
  }
}
function pictureClick(input) {           // add this button to the highlighted servo or motor
  const p = allParts().find(x => x.key === ctrlActive);
  const users = inputUsers(input).filter(x => x.key !== p.key);
  if (users.length && !confirm(`${CTRL_LABEL[input]} is already used by ${users.map(x => x.title).join(", ")}. Use it for ${p.title} too?`)) return;
  p.c.binds.push(p.type === "motor" ? { input, kind: "spin", v1: 60, v2: "" } : p.c.cont ? { input, kind: "spin", v1: 50, v2: "" } : { input, kind: "goto", v1: 90, v2: "" });
  changed(); buildControls();
}
function pictureLive() {                  // pressed buttons get an outline while the controller is used
  const p = link.pad || {};
  for (const [input, id] of Object.entries(PIC_PARTS)) {
    const part = $(id); if (!part) continue;
    let on = input.endsWith("_trigger") ? p[input] > 0.1 : !!p[input];
    if (input === "left_stick" || input === "right_stick") {   // the stick tops move with the sticks
      const side = input.split("_")[0], x = p[side + "_x"] || 0, y = p[side + "_y"] || 0;
      const [cx, cy] = side === "left" ? [38, 44] : [96, 66];
      part.setAttribute("cx", cx + x * 5); part.setAttribute("cy", cy - y * 5);
      on = on || !!(x || y);
    }
    part.classList.toggle("pressed", on);
  }
}

function initControls() {
  loadLocal();
  for (const [input, id] of Object.entries(PIC_PARTS)) {
    const part = $(id);
    part.append(document.createElementNS("http://www.w3.org/2000/svg", "title"));
    part.addEventListener("click", () => pictureClick(input));
  }
  $("btnSendCtrl").onclick = sendControls;
  $("btnReadCtrl").onclick = readControls;
  $("btnCopyCtrl").onclick = () => { navigator.clipboard.writeText($("ctrlCode").textContent).then(() => usbStatus("Code copied.", "ok")); };
  $("btnReadCode").onclick = readControls;
  $("codeMerge").onchange = showFile;
  $("btnClearCtrl").onclick = () => { if (confirm("Clear all servo and motor controls on this page? (The robot keeps its code until you send.)")) { ctrl = emptySetup(); changed(); buildControls(); } };
  if (!navigator.serial) { $("btnSendCtrl").disabled = $("btnReadCtrl").disabled = $("btnReadCode").disabled = true;
    usbStatus("Sending needs Chrome or Edge on a computer (USB serial).", "bad"); }
  buildControls();
  setInterval(pictureLive, 100);
  let lastName = link.name;                // each robot has its own controls on this computer
  setInterval(() => { if (link.name !== lastName) { lastName = link.name; ctrl = emptySetup(); loadLocal(); buildControls(); } }, 1000);
}
// ------------------------------------------------------------------ code view: the whole student file, read-only
let robotFile = null;                    // {text, robot, at} from the last USB read or send
function rememberFile(text) { robotFile = { text, robot: link.name || "the robot", at: new Date() }; showFile(); }
const PY_KEYWORDS = new Set("False None True and as assert break class continue def del elif else except finally for from global if import in is lambda not or pass raise return try while with yield".split(" "));
function pyLine(line) {                  // one line of Python -> colored spans (comments, strings, keywords)
  const out = []; let i = 0, plain = "";
  const flush = () => { if (plain) { out.push(document.createTextNode(plain)); plain = ""; } };
  while (i < line.length) {
    const ch = line[i];
    if (ch === "#") { flush(); out.push(el("span", { class: "py-c" }, line.slice(i))); break; }
    if (ch === '"' || ch === "'") {
      let j = i + 1; while (j < line.length && line[j] !== ch) { if (line[j] === "\\") j++; j++; }
      flush(); out.push(el("span", { class: "py-s" }, line.slice(i, j + 1))); i = j + 1; continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      let j = i; while (j < line.length && /\w/.test(line[j])) j++;
      const w = line.slice(i, j);
      if (PY_KEYWORDS.has(w)) { flush(); out.push(el("span", { class: "py-k" }, w)); } else plain += w;
      i = j; continue;
    }
    plain += ch; i++;
  }
  flush();
  return out;
}
function showFile() {
  const view = $("codeView"), info = $("codeInfo");
  if (!view) return;
  view.textContent = "";
  if (!robotFile) { info.textContent = "Plug the robot in with its USB cable and click Read from robot."; return; }
  let text = robotFile.text, note = `${robotFile.robot}, read ${robotFile.at.toLocaleTimeString()}`;
  if ($("codeMerge").checked) {
    try { text = putBlock(robotFile.text, makeBlock()).text; note += ", with this page's controls (not sent yet)"; }
    catch (e) { note += ". " + e.message; }
  }
  info.textContent = note;
  let inBlock = false;
  text.split(/\r?\n/).forEach((line, i) => {
    const t = line.trim();
    if (t.startsWith("# ==== CONTROLS:")) inBlock = true;
    view.append(el("div", { class: "cl" + (inBlock ? " ctl" : "") }, el("span", { class: "ln" }, String(i + 1)), el("span", {}, ...pyLine(line))));
    if (t.startsWith(MARK_END)) inBlock = false;
  });
}

window.gamefieldControls = { rememberFile, allParts,  makeBlock, putBlock, readBlockData, checksum, servoConflicts, commentOutExample, get setup() { return ctrl; }, set setup(v) { ctrl = normalize(v); buildControls(); } };
initControls();
