"""Creates SIMULATED fuel and GPS readings for eight imaginary trucks.

Nothing here comes from a real vehicle. Each truck carries one story (see
SCENARIOS). We plant the problems ourselves, so we can check the detector.
"""
import numpy as np
import pandas as pd

STEP_MIN = 5            # one reading every 5 minutes
DAYS = 4
FULL_LITRES = 285       # level after a refuel
TANK_LITRES = 300
KM_PER_LITRE = 4.0      # assumed mileage
IDLE_LITRES_PER_HOUR = 2.8   # assumed burn when parked with the engine on
START = "2026-12-20"

SCENARIOS = {
    "TRUCK-01": "Quick theft: 35 L drained in 10 minutes at night.",
    "TRUCK-02": "Small theft of 12 L, plus a one-reading sensor glitch to ignore.",
    "TRUCK-03": "Slow theft: 20 L drained little by little over 4 hours.",
    "TRUCK-04": "Short refuel: the bill shows 25 L more than reached the tank.",
    "TRUCK-05": "Device offline for 40 minutes at night, and 30 L gone when it returns.",
    "TRUCK-06": "Not theft: engine left running all night, so fuel falls slowly.",
    "TRUCK-07": "Not theft: the fuel sensor cuts out and reads zero for an hour.",
    "TRUCK-08": "Normal truck: nothing should be flagged.",
}

# Approximate city positions. Trucks move in straight lines between them.
AMBALA, DELHI, JAIPUR = (30.38, 76.78), (28.61, 77.21), (26.91, 75.79)
LUDHIANA, AMRITSAR = (30.90, 75.86), (31.63, 74.87)
AGRA, LUCKNOW = (27.18, 78.01), (26.85, 80.95)
UDAIPUR, AHMEDABAD = (24.58, 73.71), (23.02, 72.57)
ROUTES = {
    "TRUCK-01": [AMBALA, DELHI, JAIPUR],
    "TRUCK-02": [LUDHIANA, AMBALA, DELHI],
    "TRUCK-03": [DELHI, AGRA, LUCKNOW],
    "TRUCK-04": [JAIPUR, UDAIPUR, AHMEDABAD],
    "TRUCK-05": [AMRITSAR, LUDHIANA, AMBALA],
    "TRUCK-06": [DELHI, JAIPUR, UDAIPUR],
    "TRUCK-07": [LUCKNOW, AGRA, DELHI],
    "TRUCK-08": [AMBALA, LUDHIANA, AMRITSAR],
}

# (truck, type, day, start time, minutes taken, litres)
LOSSES = [
    ("TRUCK-01", "Quick drop", 1, "02:00", 10, 35),
    ("TRUCK-02", "Quick drop", 2, "02:00", 10, 12),
    ("TRUCK-03", "Slow loss", 2, "00:30", 240, 20),
    ("TRUCK-05", "Drop while offline", 1, "01:15", 10, 30),
    ("TRUCK-06", "Idling loss", 1, "22:00", 420, 20),
]
SHORT_REFUEL = ("TRUCK-04", 25)                  # litres billed but not filled
GLITCH = ("TRUCK-02", 1, "02:30")                # one reading 40 L too low
OFFLINE = ("TRUCK-05", 1, "01:00", 40)           # minutes with no data
IDLING = ("TRUCK-06", 1, "22:00", 420)           # minutes parked, engine on
SENSOR_CUT = ("TRUCK-07", 2, "02:00", 60)        # minutes reading zero

# Daily plan: parked at night, at lunch and at a tea stop.
PARKED_HOURS = [(0, 5), (13, 14), (17.5, 18), (22, 24)]


def _index(day, clock):
    h, m = map(int, clock.split(":"))
    return (day * 1440 + h * 60 + m) // STEP_MIN


def _period(day, clock, minutes):
    i = _index(day, clock)
    return slice(i, i + minutes // STEP_MIN)


def _position(route, km):
    """Point reached after `km`, going up and down the route."""
    pts = np.array(route)
    legs = np.hypot(np.diff(pts[:, 0]) * 111, np.diff(pts[:, 1]) * 97)
    marks = np.concatenate([[0], np.cumsum(legs)])
    total = marks[-1]
    km = km % (2 * total)
    km = np.where(km > total, 2 * total - km, km)
    return np.interp(km, marks, pts[:, 0]), np.interp(km, marks, pts[:, 1])


def simulate(seed=7):
    """Returns (readings, bills, planted). The detector never sees `planted`."""
    rng = np.random.default_rng(seed)
    n = DAYS * 1440 // STEP_MIN
    times = pd.date_range(START, periods=n, freq=f"{STEP_MIN}min")
    hour = np.asarray(times.hour + times.minute / 60)
    parked = np.zeros(n, dtype=bool)
    for a, b in PARKED_HOURS:
        parked |= (hour >= a) & (hour < b)

    frames, bills, planted = [], [], []
    for truck, route in ROUTES.items():
        speed = np.where(parked, 0, rng.normal(42, 9, n).clip(10, 70))
        lat, lon = _position(route, np.cumsum(speed * STEP_MIN / 60))
        engine_on = ~parked
        if truck == IDLING[0]:
            engine_on[_period(*IDLING[1:])] = True

        # Fuel used in each 5 minutes: driving, idling, then planted losses
        used = speed * STEP_MIN / 60 / KM_PER_LITRE
        used[parked & engine_on] += IDLE_LITRES_PER_HOUR * STEP_MIN / 60
        for t, kind, day, clock, minutes, litres in LOSSES:
            if t == truck:
                p = _period(day, clock, minutes)
                used[p] += litres / (p.stop - p.start)
                planted.append({"truck": t, "type": kind, "time": times[p.start], "litres": litres})

        level = np.empty(n)
        fuel, refuels = rng.uniform(230, 280), 0
        for i in range(n):
            fuel -= used[i]
            # Low on fuel: fill up 15 minutes into a stop
            if i > 3 and parked[i - 3:i + 1].all() and not parked[i - 4] and fuel < 150:
                filled = FULL_LITRES - fuel
                refuels += 1
                extra = 0
                if truck == SHORT_REFUEL[0] and refuels == 2:
                    extra = SHORT_REFUEL[1]
                    filled -= extra
                    planted.append({"truck": truck, "type": "Short refuel",
                                    "time": times[i], "litres": extra})
                bills.append({"truck": truck, "time": times[i],
                              "litres_billed": round(filled + extra, 1)})
                fuel += filled
            level[i] = fuel

        # Sensor noise: fuel sloshes in the tank while the truck moves
        reading = level + rng.normal(0, np.where(parked, 1.8, 3.0))
        if truck == GLITCH[0]:
            reading[_index(*GLITCH[1:])] -= 40
        if truck == SENSOR_CUT[0]:
            p = _period(*SENSOR_CUT[1:])
            reading[p] = 0
            planted.append({"truck": truck, "type": "Sensor fault", "time": times[p.start], "litres": 0})

        df = pd.DataFrame({
            "truck": truck, "time": times, "lat": lat.round(5), "lon": lon.round(5),
            "speed_kmh": speed.round(1), "engine_on": engine_on,
            "fuel_litres": reading.clip(0, TANK_LITRES).round(1)})
        if truck == OFFLINE[0]:
            df = df.drop(df.index[_period(*OFFLINE[1:])])   # no data sent at all
        frames.append(df)

    return pd.concat(frames, ignore_index=True), pd.DataFrame(bills), pd.DataFrame(planted)


if __name__ == "__main__":
    readings, bills, planted = simulate()
    readings.to_csv("simulated_readings.csv", index=False)
    bills.to_csv("simulated_bills.csv", index=False)
    print(f"Saved {len(readings)} simulated readings and {len(bills)} simulated bills")
