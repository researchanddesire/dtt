"""The Trainer's surroundings under QEMU, kept in GDB.

Nothing in the firmware image changes. Breakpoints stand in for hardware that
QEMU does not model:

- Distance sensor (ADC1 channel 4, GPIO32): a toy in front of the sensor at a
  distance a scenario or a live client sets, holds, ramps or strokes. The
  model returns the 11-bit reading the firmware's own curve (input.cpp
  getDistance) turns back into that distance.
- Battery (ADC1 channel 6, GPIO34) and the 5 V probe (GPIO14): a cell voltage
  and "on USB power" or not.
- Button (GPIO35, high while pressed): driven by a scenario or by live input.
  The firmware's button task reads it every 50 ms; that read is also the
  world's clock: samples, scenario actions and limits run from it.
- Screen: the SSD1306 panel is modelled from what U8g2 sends. A full
  sendBuffer() replaces the panel; updateDisplayArea() replaces only its
  tiles, as on the device. Frames are stored upright (the panel is mounted
  upside down and the firmware draws rotated by 180 degrees).
- Wi-Fi setup page: no radio, so no phone can load it. `wifi_save` leaves
  what the page's save handler leaves, and a router answers each login that
  follows: it lets the station in or refuses the password. The portal's loop,
  its decisions (WifiJoin.h) and the driver's storage run as on the device.
- LED and vibrator: read from the firmware's own variables (`leds`,
  `vibratorInstance`), since RMT output is not emulated.
- State: staging images print `RAD_STATE <name>` when the state monitor sees
  a new state; the printf is read here and reported as milestone
  `state <name>`.

Everything observed goes to world.jsonl in the output directory, one JSON
object per line with `k` (kind) and `t` (FreeRTOS tick, ms):

  d  sensor        {cm: distance of the toy, raw: ADC reading}   on change, 20 Hz
  f  panel frame   {b: base64 of the 1024-byte page, upright}
  l  LED           {rgb: "rrggbb" of the first LED}              on change
  p  vibrator      {pct: 0..100}                                 on change
  r  free RAM      {free, low: bytes of internal 8-bit heaps}    4 Hz
  b  button        {v: 0 or 1}
  i  input         {kind, ...}    what a scenario or client did to the world
  q  state         {name}         the firmware's state machine, from RAD_STATE
  e  event         {msg, ...}     milestones, scenario labels, world events
  c  chapter       {name}         a named point for the viewer's chapter bar
  h  health tick   {}             the firmware printed a RAD_HEALTH line
  v  speed         {wall: s, speed: firmware ms per wall second}   1 per wall s
"""
import base64
import json
import struct
import time

import gdb

import model
from model import ADC_MAX, EMPTY_CM, PANEL_BYTES, cm_to_raw, upright, volts_to_raw
from stubs import EarlyReturn, find_returns

BUTTON_PIN = 35               # board.hpp BUTTON_IN
CHECK_5V_PIN = 14             # board.hpp CHECK_5V_INPUT
SENSOR_CHANNEL = 4            # GPIO32 on ADC1
BATTERY_CHANNEL = 6           # GPIO34 on ADC1
SENSOR_NOISE_RAW = 2
WL_CONNECTED = 3              # wl_status_t
NO_HANDSHAKE = 15             # wifi_err_reason_t: how the driver reports a refused password
LOGIN_MS = 2500               # what the router takes for its answer
TICK_MS = 50                  # the button task's poll period

REPLACED = {"adc1_get_raw", "__digitalRead"}


def addr_of(expr):
    return int(gdb.parse_and_eval(f"(long)&{expr}")) & 0xFFFFFFFF


def reg(name):
    return int(gdb.parse_and_eval(f"${name}")) & 0xFFFFFFFF


def field_offset(type_name, field, default):
    """Byte offset of a struct member, read from the ELF's debug info."""
    try:
        t = gdb.lookup_type(type_name).strip_typedefs()
        return t[field].bitpos // 8
    except (gdb.error, KeyError):
        return default


HOOKS = []


class Hook(gdb.Breakpoint):
    """Run fn at an address; fn may return an early-return value."""

    def __init__(self, addr, fn, ret_addr=None, name=None):
        self.fn = fn
        self.ret_addr = ret_addr
        self.name = name or getattr(fn, "__name__", "hook")
        self.hits = 0
        HOOKS.append(self)
        super().__init__(f"*{addr:#x}", internal=True)

    def stop(self):
        self.hits += 1
        try:
            result = self.fn()
        except Exception as e:  # keep the target running
            print(f"[world] hook error at {self.location}: {e!r}", flush=True)
            result = None
        if self.ret_addr is not None and result is not None:
            if result is not True:
                gdb.execute(f"set $a2 = {int(result)}")
            gdb.execute(f"set $pc = {self.ret_addr:#x}")
        return W.ended


class World:
    def __init__(self, out_dir, script, end_tick, wall_s=0, sink=None):
        self.inf = gdb.selected_inferior()
        self.tick_addr = addr_of("'tasks.c'::xTickCount")
        self.out = open(f"{out_dir}/world.jsonl", "w")
        self.script = script
        self.sink = sink              # live mode: every record also goes here
        self.end_tick = end_tick
        self.wall_start = time.time()
        self.wall_deadline = self.wall_start + wall_s if wall_s else None
        self.ended = False
        self.outcome = None           # why the run ended
        self.last_now = 0
        self.last_tick_run = -1e9
        self.restarts = 0
        self.joins = None             # while a saved network is tried: does the router let it in?
        self.login_at = None          # when the firmware last asked for a login
        self.join_addr = 0            # WiFiManager's WifiJoin: its step, then its outcome
        self.periodic = []            # fn(now), called from every world tick (the task recorder)
        # sensor: ("hold", cm) | ("ramp", t0, t1, cm0, cm1) | ("strokes", t0, period, tip, deep, count, in_ms, hold_ms, out_ms)
        self.motion = ("hold", EMPTY_CM)
        self.last_cm = None
        self.rng = 12345
        # power
        self.battery_v = 3.9
        self.usb = False
        # button
        self.button = 0
        # panel
        self.tile_buf = field_offset("u8g2_t", "tile_buf_ptr", None)
        if self.tile_buf is None:
            self.tile_buf = field_offset("struct u8g2_struct", "tile_buf_ptr", 0)
        self.panel = bytearray(PANEL_BYTES)
        self.last_frame = None
        # LED and vibrator
        self.leds_addr = self._maybe("leds")
        self.vib_addr = self._maybe("vibratorInstance.currentPercentagePower")
        self.last_led = None
        self.last_vib = None
        # memory
        self.heaps = []
        self.heaps_at = -1e9
        self.last_ram_t = -1e9
        # speed
        self.speed_wall = self.wall_start
        self.speed_tick = 0
        self.state = None

    @staticmethod
    def _maybe(expr):
        try:
            return addr_of(expr)
        except gdb.error:
            return None

    # -- plumbing ---------------------------------------------------------
    def tick(self):
        return struct.unpack("<I", bytes(self.inf.read_memory(self.tick_addr, 4)))[0]

    def rd(self, addr, n):
        return bytes(self.inf.read_memory(addr, n))

    def emit(self, kind, t, **kw):
        kw["k"] = kind
        kw["t"] = t
        self.out.write(json.dumps(kw, separators=(",", ":")) + "\n")
        if self.sink is not None:
            self.sink(kw)

    def event(self, msg, **kw):
        t = self.tick()
        print(f"[world] {t / 1000:8.3f}s {msg}", flush=True)
        self.emit("e", t, msg=msg, **kw)

    def chapter(self, name):
        self.emit("c", self.tick(), name=name)

    def end(self, outcome):
        if not self.ended:
            self.ended = True
            self.outcome = outcome

    def noise(self, span):
        self.rng = (self.rng * 1103515245 + 12345) & 0x7FFFFFFF
        return (self.rng >> 8) % (2 * span + 1) - span

    # -- inputs (a scenario or a live client calls these) --------------------
    def set_button(self, level):
        self.button = 1 if level else 0
        self.emit("b", self.tick(), v=self.button)

    def arm_button(self, on):
        """The button read is the world's clock here and always hooked."""

    def set_sensor(self, cm):
        now = self.tick()
        self.motion = ("hold", float(cm))
        self.emit("i", now, what="sensor", cm=round(float(cm), 2))

    def ramp_sensor(self, to_cm, ms):
        now = self.tick()
        self.motion = ("ramp", now, now + max(int(ms), 1), self.cm_at(now), float(to_cm))
        self.emit("i", now, what="sensor_ramp", to=round(float(to_cm), 2), ms=int(ms))

    def stroke_sensor(self, count, tip_cm, deep_cm, period_ms, in_ms=None, hold_ms=None, out_ms=None):
        now = self.tick()
        self.motion = model.strokes(now, count, tip_cm, deep_cm, period_ms, in_ms, hold_ms, out_ms)
        _, _, period, tip, deep, count, in_ms, hold_ms, out_ms = self.motion
        self.emit("i", now, what="strokes", count=count, tip_cm=round(tip, 2), deep_cm=round(deep, 2),
                  period_ms=period, in_ms=in_ms, hold_ms=hold_ms, out_ms=out_ms)

    def set_power(self, usb=None, battery_v=None):
        if usb is not None:
            self.usb = bool(usb)
        if battery_v is not None:
            self.battery_v = float(battery_v)
        self.emit("i", self.tick(), what="power", usb=self.usb, battery_v=round(self.battery_v, 2))

    def wifi_save(self, joins):
        """A phone saves a network on the setup page: what handleWifiSave() leaves behind."""
        password = b"right-password" if joins else b"wrong-password"
        for field, text in (("_ssid", b"Home"), ("_pass", password)):
            # short enough for the String's own buffer: 15 bytes, then length and flag
            self.inf.write_memory(addr_of(f"wm.{field}"), text.ljust(15, b"\0") + bytes([0x80 | len(text)]))
        # WifiJoin::ask(): everything is zero but the time and the step, Asked
        now = self.tick()
        self.inf.write_memory(addr_of("wm._join"), bytes(int(gdb.parse_and_eval("sizeof(wm._join)"))))
        self.inf.write_memory(addr_of("wm._join.sinceMs_"), struct.pack("<I", now))
        self.join_addr = addr_of("wm._join.step_")
        self.inf.write_memory(self.join_addr, b"\1")
        self.joins, self.login_at = bool(joins), None
        self.emit("i", now, what="wifi_save", joins=self.joins)

    def on_wifi_connect(self):
        if self.joins is None:
            return None               # a login the driver refuses by itself: it was never started
        self.login_at = self.tick()
        return 0

    def on_wifi_disconnect(self):
        if self.joins is None:
            return None
        self.login_at = None
        return 0

    def router(self, now):
        """The answer to a login on the setup page, and what the firmware makes of it."""
        if self.login_at is not None and now - self.login_at >= LOGIN_MS:
            self.login_at = None
            if self.joins:
                # WiFi.status() reads this event group, or the variable before the first event.
                group = struct.unpack("<I", self.rd(addr_of("_sta_status_group"), 4))[0]
                self.inf.write_memory(group or addr_of("_sta_status"), struct.pack("<I", WL_CONNECTED))
                self.joins = None
                self.script.milestone(self, "wifi joined")
            else:
                self.inf.write_memory(addr_of("wm._lostReason"), bytes([NO_HANDSHAKE]))
        elif self.joins is False:
            step, outcome = self.rd(self.join_addr, 2)
            if step == 0 and outcome != 0:
                self.joins = None
                self.script.milestone(self, "wifi refused")

    def menu_option(self):
        return self.state

    # -- sensor model --------------------------------------------------------
    def cm_at(self, now):
        cm, self.motion = model.position(self.motion, now)
        return cm

    def on_adc(self):
        channel = reg("a2")
        now = self.tick()
        self.maybe_tick(now)
        if channel == SENSOR_CHANNEL:
            return min(max(cm_to_raw(self.cm_at(now)) + self.noise(SENSOR_NOISE_RAW), 0), ADC_MAX)
        if channel == BATTERY_CHANNEL:
            return min(max(volts_to_raw(self.battery_v) + self.noise(1), 0), ADC_MAX)
        return 0

    def on_digital_read(self):
        pin = reg("a2")
        if pin == BUTTON_PIN:
            self.on_tick(self.tick())
            return self.button
        if pin == CHECK_5V_PIN:
            return 1 if self.usb else 0
        return None

    # -- the world's clock ---------------------------------------------------
    def maybe_tick(self, now):
        """ADC reads keep the clock going where the button task does not run yet."""
        if now - self.last_tick_run >= TICK_MS + 25:
            self.on_tick(now)

    def on_tick(self, now):
        if now + 1000 < self.last_now:
            # The tick went back: the firmware restarted without esp_restart (a reset).
            self.note_restart("the tick counter went back")
            return
        self.last_now = now
        self.last_tick_run = now
        self.sample(now)
        self.router(now)
        self.script.step(self, now)
        for fn in self.periodic:
            fn(now)
        if self.end_tick and now >= self.end_tick:
            self.end("firmware time limit")
        wall = time.time()
        if self.wall_deadline and wall > self.wall_deadline:
            self.end("wall time limit")
        if wall - self.speed_wall >= 1.0:
            self.emit("v", now, wall=round(wall - self.wall_start, 1),
                      speed=round((now - self.speed_tick) / (wall - self.speed_wall)))
            self.speed_wall, self.speed_tick = wall, now

    def note_restart(self, why):
        """The timeline cannot continue across a restart, so the run ends here."""
        self.restarts += 1
        self.emit("e", self.last_now, msg="firmware restarted", why=why)
        print(f"[world] firmware restarted at {self.last_now} ms ({why})", flush=True)
        self.script.milestone(self, "restart")
        self.end("firmware restarted")

    def on_restart(self):
        self.last_now = self.tick()
        self.note_restart("esp_restart")

    # -- recording -----------------------------------------------------------
    def sample(self, now):
        cm = round(self.cm_at(now), 2)
        if cm != self.last_cm:
            self.last_cm = cm
            self.emit("d", now, cm=cm, raw=cm_to_raw(cm))
        if self.leds_addr is not None:
            rgb = self.rd(self.leds_addr, 3).hex()
            if rgb != self.last_led:
                self.last_led = rgb
                self.emit("l", now, rgb=rgb)
        if self.vib_addr is not None:
            pct = round(struct.unpack("<d", self.rd(self.vib_addr, 8))[0], 1)
            if pct != self.last_vib:
                self.last_vib = pct
                self.emit("p", now, pct=pct)
        if now - self.last_ram_t >= 250:
            self.last_ram_t = now
            self.sample_ram(now)

    def sample_ram(self, now):
        if now - self.heaps_at > 5000:
            self.heaps_at = now
            heaps = []
            node = gdb.parse_and_eval("registered_heaps")["slh_first"]
            while int(node) != 0:
                h = node.dereference()
                caps = [int(h["caps"][i]) for i in range(3)]
                u = caps[0] | caps[1] | caps[2]
                if u & 0x800 and u & 0x4:
                    heaps.append(int(h["heap"]))
                node = h["next"]["sle_next"]
            self.heaps = heaps
        free = low = 0
        for handle in self.heaps:
            # struct multi_heap_info: lock, free_bytes, minimum_free_bytes, ...
            info = gdb.Value(handle).cast(gdb.lookup_type("struct multi_heap_info").pointer())
            free += int(info["free_bytes"])
            low += int(info["minimum_free_bytes"])
        # `low` is the heaps' own low-water mark (what heap_caps_get_minimum_free_size returns):
        # a dip between two samples is in it, which the 4 Hz `free` values can miss.
        self.emit("r", now, free=free, low=low)

    # -- panel ---------------------------------------------------------------
    def _buffer(self):
        u8g2 = reg("a2")
        ptr = struct.unpack("<I", self.rd(u8g2 + self.tile_buf, 4))[0]
        return self.rd(ptr, PANEL_BYTES)

    def _frame(self):
        frame = upright(self.panel)
        if frame != self.last_frame:
            self.last_frame = frame
            self.emit("f", self.tick(), b=base64.b64encode(frame).decode())

    def on_send_buffer(self):
        self.panel[:] = self._buffer()
        self._frame()
        return True

    def on_update_area(self):
        tx, ty, tw, th = (reg(f"a{i}") & 0xFF for i in (3, 4, 5, 6))
        buf = self._buffer()
        model.send_tiles(self.panel, buf, tx, ty, tw, th)
        self._frame()
        return True

    # -- state machine, from the staging image's RAD_STATE lines -----------------
    def on_printf(self):
        try:
            fmt = self.rd(reg("a2"), 12)
        except gdb.error:
            return None
        if not fmt.startswith(b"RAD_STATE %s"):
            return None
        try:
            name = self.rd(reg("a3"), 48).split(b"\0")[0].decode("ascii", "replace")
        except gdb.error:
            return None
        self.state = name
        self.emit("q", self.tick(), name=name)
        self.script.milestone(self, f"state {name}")
        return None


W = None


def install(out_dir, script, end_tick, stub_specs, wall_s=0, sink=None):
    """stub_specs: the plain early-return stubs, [(function, return value or None)].

    Returns the world, the stubs and the milestone labels that could not be
    placed (their function is not in this build).
    """
    global W
    W = World(out_dir, script, end_tick, wall_s, sink)
    # Code patches would be cheaper than breakpoints, but QEMU ignores debugger
    # writes to flash-mapped code, so constant stubs stay breakpoints.
    stubs = []
    for spec, value in stub_specs:
        if spec in REPLACED:
            continue
        try:
            stubs.append(EarlyReturn(spec, value))
        except gdb.error as e:
            print(f"[world] no stub for {spec}: {e}", flush=True)

    def returning(spec, fn):
        start, rets = find_returns(spec)
        return Hook(start + 3, fn, ret_addr=rets[-1])

    # Static constructors copy floats (the built-in Toy) before the scheduler
    # runs. The chip arrives there with its coprocessors enabled; QEMU's CPU
    # starts with them off, and the first float instruction would panic.
    def enable_fpu():
        gdb.execute("set $cpenable = 1")
    Hook(addr_of("start_cpu0") + 3, enable_fpu, name="enable_fpu")
    returning("adc1_get_raw", W.on_adc)
    returning("__digitalRead", W.on_digital_read)
    # The two calls that put a drawn page on the panel end here: the world has
    # the page, and sending it byte by byte over I2C would only reach the stub
    # below (about 65 debugger stops per page).
    returning("u8g2_UpdateDisplayArea", W.on_update_area)
    try:
        returning("u8g2_SendBuffer", W.on_send_buffer)
    except gdb.error:
        pass  # firmware that sends only changed tiles has no whole-screen send
    returning("esp_wifi_connect", W.on_wifi_connect)
    returning("esp_wifi_disconnect", W.on_wifi_disconnect)
    Hook(addr_of("esp_restart") + 3, W.on_restart, name="esp_restart")       # noreturn: it has no retw
    missing = []
    try:
        Hook(addr_of("printf") + 3, W.on_printf)
    except gdb.error:
        missing.append("state *")
    for spec, label in script.milestones:
        try:
            addr = addr_of(spec)
        except gdb.error:
            missing.append(label)
            continue
        Hook(addr + 3, (lambda lab: lambda: script.milestone(W, lab))(label), name=f"milestone {label}")
    return W, stubs, missing
